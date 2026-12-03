"""One filing run: intake -> dedupe -> read (up the ladder) -> check -> rule -> file -> verify -> index.

The model appears in exactly one step (read). Everything else is code you can test.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .checks import canonical, check, tidy
from .index import Index
from .formats import extract_text, kind_of
from .providers import Provider, Reading, sha256
from .rules import Rules
from .storage import StorageError


@dataclass
class Attempt:
    model: str
    failures: list[str]
    cost_usd: float
    input_tokens: int
    output_tokens: int
    note: str = ""


@dataclass
class ReadResult:
    record: dict | None
    model: str | None
    tier: int | None  # 1 = first rung of the ladder
    attempts: list[Attempt] = field(default_factory=list)

    @property
    def cost(self) -> float:
        return sum(a.cost_usd for a in self.attempts)


KEY_FIELDS = ("doc_type", "document_date", "total_amount", "currency", "reference")


def agree(a: dict, b: dict) -> bool:
    """Two readings agree on everything the books depend on."""
    for k in KEY_FIELDS:
        x, y = a.get(k), b.get(k)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            if abs(x - y) > 0.005:
                return False
        elif (str(x or "").replace(" ", "").lower()) != (str(y or "").replace(" ", "").lower()):
            return False
    return True


def read_document(pdf: Path, provider: Provider, ladder: list[str], known: list[str], text: str,
                  today: date | None = None, org: str = "") -> ReadResult:
    """Go up the ladder until a reading can be trusted.

    A document with a text layer: the first reading that passes every check wins, because
    code has confirmed its figures against the text. A scan or photo has no text to check
    against, so it takes two models that pass the checks and agree with each other.
    """
    scanned = not text.strip()
    attempts: list[Attempt] = []
    passed: list[dict] = []
    for tier, model in enumerate(ladder, 1):
        r: Reading = provider.read(pdf, model)
        r.record = tidy(r.record)
        fails = [r.error] if r.error else check(r.record, text, known, today, org)
        a = Attempt(model, fails, r.cost_usd, r.input_tokens, r.output_tokens)
        attempts.append(a)
        if fails:
            continue
        if not scanned or any(agree(p, r.record) for p in passed):
            return ReadResult(r.record, model, tier, attempts)
        a.note = "scan: needs a second model to agree" if not passed else "scan: disagrees with the earlier reading"
        passed.append(r.record)
    return ReadResult(None, None, None, attempts)


@dataclass
class Outcome:
    doc_id: str
    source_name: str
    status: str  # filed | duplicate | parked | skipped | failed
    location: str = ""
    why: str = ""
    record: dict | None = None
    read: ReadResult | None = None


class Archivist:
    def __init__(self, provider: Provider, ladder: list[str], rules: Rules, storage, index: Index,
                 today: date | None = None, org: str = ""):
        self.provider, self.ladder, self.rules, self.org = provider, ladder, rules, org
        self.storage, self.index, self.today = storage, index, today

    def process(self, name: str, pdf: Path) -> Outcome:
        data = pdf.read_bytes()
        sha = sha256(data)
        doc_id = self.index.next_id()
        base = {"doc_id": doc_id, "sha256": sha, "source_name": name}

        same = self.index.by_sha(sha)
        if same:  # identical bytes: no need to pay for a read
            why = f"identical to {same['source_name']} ({same['doc_id']})"
            self.index.add({**base, "sha256": None, "status": "duplicate", "duplicate_of": same["doc_id"],
                            "location": same.get("location"), "reasons": why})
            return Outcome(doc_id, name, "duplicate", same.get("location") or "", why)

        if kind_of(pdf) is None:  # never dropped: a person sees it
            why = (f"can't read {pdf.suffix.lower() or 'files without an extension'} yet; "
                   "open it, save it as PDF into the inbox, and it will be filed")
            self.index.add({**base, "status": "parked", "reasons": why})
            return Outcome(doc_id, name, "parked", why=why)

        text = extract_text(pdf)
        rr = read_document(pdf, self.provider, self.ladder, self.rules.known_parties, text, self.today, self.org)
        cost = round(rr.cost, 6)
        if rr.record is None:
            why = "no model produced a record that passes the checks: " + "; ".join(
                f"{a.model}: {', '.join(a.failures) or a.note}" for a in rr.attempts)
            self.index.add({**base, "status": "parked", "reasons": why, "cost_usd": cost})
            return Outcome(doc_id, name, "parked", why=why, read=rr)

        rec = dict(rr.record)
        rec["party"] = canonical(rec["party"], self.rules.known_parties) or rec["party"].strip()
        row = {**base, **{k: rec.get(k) for k in ("doc_type", "party", "document_date", "currency", "total_amount",
                                                  "reference", "summary")},
               "signed": None if rec.get("signed") is None else int(bool(rec["signed"])),
               "model": rr.model, "tier": rr.tier, "cost_usd": cost}

        dup = self.index.same_bill(rec)
        if dup:
            why = f"same {rec['doc_type']} as {dup['source_name']} ({dup['doc_id']}): {rec['reference']}"
            self.index.add({**row, "status": "duplicate", "duplicate_of": dup["doc_id"], "reasons": why})
            return Outcome(doc_id, name, "duplicate", dup["location"], why, rec, rr)

        folder, why = self.rules.folder_for(rec)
        if folder == "SKIP":
            self.index.add({**row, "status": "skipped", "reasons": why})
            return Outcome(doc_id, name, "skipped", why=why, record=rec, read=rr)
        if folder is None:
            self.index.add({**row, "status": "parked", "reasons": why})
            return Outcome(doc_id, name, "parked", why=why, record=rec, read=rr)

        fname = self.rules.filename(rec, pdf.suffix)
        try:
            location = self.storage.put(folder, fname, data)
        except StorageError as e:
            self.index.add({**row, "status": "parked", "reasons": f"storage: {e}"})
            return Outcome(doc_id, name, "parked", why=f"storage: {e}", record=rec, read=rr)
        self.index.add({**row, "status": "filed", "location": location, "reasons": why})
        return Outcome(doc_id, name, "filed", location, why, rec, rr)

    def run(self, source) -> list[Outcome]:
        out = []
        for name, path in source.new_documents(self.index):
            out.append(self.process(name, path))
        return out

    # --- a person corrects a filing ------------------------------------------------
    def correct(self, doc_id: str, folder: str | None = None, category: str | None = None) -> Outcome:
        """Teach a rule from a correction, then (re)file the document by that rule.

        category: the bills category for this document's party (adds a vendors.csv row).
        folder:   a folder template for this party and document type (adds a rules.csv row),
                  e.g. "Finance/Print/{yyyy}/".
        """
        row = self.index.get(doc_id)
        if row is None or not row.get("doc_type"):
            raise ValueError(f"{doc_id} has no readable record to file")
        if category:
            self.rules.add_vendor(row["party"], category)
        if folder:
            self.rules.add_rule(row["doc_type"], row["party"], folder if folder.endswith("/") else folder + "/")
        rec = {k: row[k] for k in ("doc_type", "party", "document_date", "reference", "total_amount")}
        rec["signed"] = row["signed"]
        new_folder, why = self.rules.folder_for(rec)
        if new_folder in (None, "SKIP"):
            raise ValueError(f"still no rule for {doc_id}: {why}")
        fname = self.rules.filename(rec, Path(row["location"] or row["source_name"]).suffix)
        if row["status"] == "filed":
            location = self.storage.move(row["location"], new_folder, fname)
        else:
            raise ValueError(f"{doc_id} is {row['status']}; re-run the inbox to file it with the new rule")
        self.index.update(doc_id, location=location, reasons=f"corrected: {why}")
        return Outcome(doc_id, row["source_name"], "filed", location, f"corrected: {why}")

    def refile_parked(self, source) -> list[Outcome]:
        """After a new rule, retry parked documents that already have a good record."""
        out = []
        files = dict(source.all_documents())
        for row in self.index.all("parked"):
            if not row.get("doc_type") or row["source_name"] not in files:
                continue
            rec = {k: row[k] for k in ("doc_type", "party", "document_date", "reference", "total_amount")}
            rec["signed"] = row["signed"]
            folder, why = self.rules.folder_for(rec)
            if folder in (None, "SKIP"):
                continue
            src = files[row["source_name"]]
            location = self.storage.put(folder, self.rules.filename(rec, src.suffix), src.read_bytes())
            self.index.update(row["doc_id"], status="filed", location=location, reasons=why)
            out.append(Outcome(row["doc_id"], row["source_name"], "filed", location, why))
        return out


def summary_line(outcomes: list[Outcome]) -> str:
    n = lambda s: sum(o.status == s for o in outcomes)  # noqa: E731
    cost = sum(o.read.cost for o in outcomes if o.read)
    return (f"{n('filed')} filed, {n('duplicate')} duplicates skipped, {n('parked')} parked for you, "
            f"{n('skipped')} out of scope. Reading cost ${cost:.4f}.")


def write_report(outcomes: list[Outcome], path: Path) -> None:
    lines = ["# Filing run", "", summary_line(outcomes), "",
             "| Doc | From the inbox | Result | Where / why | Read by |", "|---|---|---|---|---|"]
    for o in outcomes:
        by = ""
        if o.read and o.read.attempts:
            by = " → ".join(a.model.replace("claude-", "").replace("-5-5", "")
                            + (" ✗" if a.failures else " (needs a second reading)" if a.note else "")
                            for a in o.read.attempts)
        where = o.location or o.why
        lines.append(f"| {o.doc_id} | {o.source_name} | {o.status} | {where} | {by} |")
    parked = [o for o in outcomes if o.status == "parked"]
    if parked:
        lines += ["", "## Needs you", ""]
        for o in parked:
            lines.append(f"- **{o.doc_id}** {o.source_name}: {o.why}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
