"""Score the archivist against the answer key, for each way of reading.

    python3 eval.py                     replay recorded readings (free, offline; what CI runs)
    python3 eval.py --provider anthropic   read live through the API (spends tokens)

For each setup (Haiku only, Sonnet only, Opus only, and the ladder Haiku -> Sonnet -> Opus)
it files every file in the mock inbox (PDFs, photos, Word, Excel, PowerPoint) into a fresh temporary store and checks:

  - every outcome: filed to the right folder under the right name, duplicate caught,
    new vendor parked, newsletter skipped
  - wrong filings: anything filed somewhere it should not be (the number that must be 0)
  - field accuracy: what each model read, before any checks, against the key
  - cost per document and seconds per document

Fails (exit 1) unless the ladder gets every outcome right with zero wrong filings.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from archivist.checks import NEEDS_REF, canonical  # noqa: E402
from archivist.index import Index  # noqa: E402
from archivist.pipeline import Archivist  # noqa: E402
from archivist.formats import kind_of  # noqa: E402
from archivist.providers import Reading, make_provider, sha256  # noqa: E402
from archivist.rules import Rules  # noqa: E402
from archivist.sources import LocalInbox  # noqa: E402
from archivist.storage import LocalFolder  # noqa: E402

CONFIG = json.loads((HERE / "archivist.json").read_text())
TODAY = date(2026, 12, 3)  # fixed, so the date checks give the same answer every day
FIELDS = ["doc_type", "party", "document_date", "total_amount", "currency", "reference"]
KNOWN = None  # set in main()
SHORT = {"claude-haiku-5-5": "Haiku 5.5", "claude-sonnet-5-5": "Sonnet 5.5", "claude-opus-5-5": "Opus 5.5"}


def load_key():
    with open(HERE / "mock" / "answer_key.csv", newline="", encoding="utf-8") as f:
        return {r["file"]: r for r in csv.DictReader(f)}


def same(field, got, want, known, doc_type=""):
    if field == "total_amount":
        if want == "":
            return got is None
        return got is not None and abs(abs(float(got)) - float(want)) < 0.005
    if field == "party":
        return (canonical(got or "", known) or (got or "").strip()) == want
    if field == "reference":
        if want == "" and doc_type not in NEEDS_REF:  # contracts, board papers: a reference isn't needed
            return True
        return (got or "").replace(" ", "").lower() == want.replace(" ", "").lower()
    if field == "currency":
        return (got or "") == want
    return (got or "") == want


def field_accuracy(provider, model, key, known):
    """How often the model's raw reading matches the key, field by field (no checks applied)."""
    right = {f: 0 for f in FIELDS}
    n, cost, secs, misses = 0, 0.0, 0.0, []
    seen = set()
    for pdf in sorted(p for p in (HERE / "mock" / "inbox").iterdir() if kind_of(p)):
        h = sha256(pdf.read_bytes())
        if h in seen:
            continue
        seen.add(h)
        r = provider.read(pdf, model)
        n += 1
        cost += r.cost_usd
        secs += r.seconds
        want = key[pdf.name]
        for f in FIELDS:
            ok = r.record is not None and same(f, r.record.get(f), want[f], known, want["doc_type"])
            right[f] += ok
            if not ok:
                misses.append((pdf.name, f, None if r.record is None else r.record.get(f), want[f]))
    return {"n": n, "right": right, "cost": cost, "secs": secs, "misses": misses}


# Planted mistakes: what a cheap model might get wrong. Each one replaces Haiku's reading of
# one document; the ladder runs as normal. "caught" means the checks sent it up the ladder and
# the document still ended up filed correctly. False marks a known gap (see README).
FAULTS = [
    ("total that is not on the document", "NF-0412.pdf", {"total_amount": 162.00, "subtotal": 135.00, "tax": 27.00}, True),
    ("total before the credit was applied", "modelforge-api-invoice-INV-77031.pdf", {"total_amount": 71.37}, True),
    ("invoice number off by two digits", "BrightHire invoice BH-3310.pdf", {"reference": "BH-3301"}, True),
    ("the reseller taken for the vendor", "Tollgate invoice 1188-2093.pdf", {"party": "Tollgate Commerce"}, True),
    ("no total at all", "Telcoline bill October 2026.pdf", {"total_amount": None}, True),
    ("wrong amount read off a photo", "IMG_4471.pdf", {"total_amount": 9.57}, True),
    ("Excel: digits swapped in the claim total", "Expense claim - L Varga - Nov 2026.xlsx", {"total_amount": 19.08}, True),
    ("Word: VAT read as the total", "Harbour Offices invoice INV-HO-19004.docx",
     {"total_amount": 30.00, "subtotal": None, "tax": None}, True),
    ("day and month swapped", "receipt_pixelboard_oct.pdf", {"document_date": "2026-02-10"}, False),
    ("currency taken from the guide price", "Cloudnote invoice CN-INV-2026-0931.pdf",
     {"currency": "GBP", "total_amount": 186.12, "subtotal": None}, True),
    ("receipt called an invoice", "Cloudnote-receipt-2026-10-01.pdf", {"doc_type": "invoice"}, False),
]


class Faulty:
    """Replay, but with one planted mistake in the first model's reading of one document."""

    def __init__(self, inner, model, doc, patch):
        self.inner, self.model, self.doc, self.patch = inner, model, doc, patch

    def read(self, pdf, model):
        r = self.inner.read(pdf, model)
        if model == self.model and pdf.name == self.doc and r.record:
            r = Reading({**r.record, **self.patch}, r.model, r.input_tokens, r.output_tokens, r.cost_usd)
        return r


def fault_injection(provider, models, key):
    rows = []
    for label, doc, patch, expect_caught in FAULTS:
        res = run_setup(Faulty(provider, models[0], doc, patch), models, key, only=doc)
        rows.append((label, doc, expect_caught, res["outcomes"] == 1, res["problems"]))
    return rows


def run_setup(provider, ladder, key, only=None):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copy(HERE / "rules.csv", tmp / "rules.csv")
        shutil.copy(HERE / "vendors.csv", tmp / "vendors.csv")
        arch = Archivist(provider, ladder, Rules(tmp), LocalFolder(tmp / "filed"), Index(tmp / "index.sqlite"),
                         today=TODAY, org=CONFIG["org_name"])
        outcomes = arch.run(LocalInbox(HERE / "mock" / "inbox"))
        if only:
            outcomes = [o for o in outcomes if o.source_name == only]
    res = {"outcomes": 0, "wrong_filings": 0, "wrong_records": 0, "problems": [], "cost": 0.0, "escalated": 0, "n": len(outcomes),
           "by_tier": {}}
    for o in outcomes:
        want = key[o.source_name]
        exp = want["expect"]
        if o.read:
            res["cost"] += o.read.cost
            if len(o.read.attempts) > 1:
                res["escalated"] += 1
            if o.read.model:
                res["by_tier"][o.read.model] = res["by_tier"].get(o.read.model, 0) + 1
        if exp == "file":
            ok = o.status == "filed" and o.location == want["folder"] + want["filename"]
            if ok and o.record:
                bad = [f for f in FIELDS if not same(f, o.record.get(f), want[f], KNOWN, want["doc_type"])]
                if bad:  # right place, but the index would hold a wrong figure
                    ok = False
                    res["wrong_records"] += 1
                    res["problems"].append(f"{o.source_name}: filed in the right place, but the index holds a "
                                           f"wrong {', '.join(bad)}")
                    res["outcomes"] += 0
                    continue
        else:
            ok = o.status == {"duplicate": "duplicate", "park": "parked", "skip": "skipped"}[exp]
        if o.status == "filed" and not ok:
            res["wrong_filings"] += 1
        res["outcomes"] += ok
        if not ok:
            res["problems"].append(f"{o.source_name}: expected {exp}"
                                   f"{' to ' + want['folder'] + want['filename'] if exp == 'file' else ''}, "
                                   f"got {o.status} {o.location or o.why}")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="replay")
    ap.add_argument("--write", action="store_true", help="write eval/results.md")
    a = ap.parse_args()
    provider = make_provider(a.provider, CONFIG["org_name"], HERE / "eval" / "recordings")
    models = CONFIG["ladder"][a.provider]
    key = load_key()
    known = Rules(HERE).known_parties
    global KNOWN
    KNOWN = known

    reads = {m: field_accuracy(provider, m, key, known) for m in models}
    setups = [(SHORT.get(m, m) + " only", [m]) for m in models]
    setups.append(("Ladder: " + " → ".join(SHORT.get(m, m).split()[0] for m in models), models))
    results = [(name, run_setup(provider, ladder, key)) for name, ladder in setups]

    out = ["# Eval results", "",
           f"Provider: `{a.provider}`. {results[-1][1]['n']} mock documents, {reads[models[0]]['n']} unique "
           "(one is a byte-identical copy). The answer key is `mock/answer_key.csv`.", "",
           "## What each model read, before any checks", "",
           "| Model | Type | Party | Date | Amount | Currency | Reference | Cost / doc | Seconds / doc |",
           "|---|---|---|---|---|---|---|---|---|"]
    for m, r in reads.items():
        cells = [f"{r['right'][f]}/{r['n']}" for f in FIELDS]
        out.append(f"| {SHORT.get(m, m)} | {' | '.join(cells)} | ${r['cost'] / r['n']:.4f} | {r['secs'] / r['n']:.1f} |")
    out += ["", "## Filing the inbox end to end", "",
            "| Setup | Right outcome | Wrong filings | Wrong figures indexed | Escalated | Reading cost | Cost / doc |",
            "|---|---|---|---|---|---|---|"]
    for name, r in results:
        out.append(f"| {name} | {r['outcomes']}/{r['n']} | {r['wrong_filings']} | {r['wrong_records']} | {r['escalated']} | "
                   f"${r['cost']:.4f} | ${r['cost'] / r['n']:.4f} |")
    faults = fault_injection(provider, models, key)
    out += ["", "## Planted mistakes", "",
            f"Each row plants one mistake in {SHORT.get(models[0], models[0])}'s reading of one document, then files the "
            "inbox with the ladder. Caught means the checks rejected the reading and a stronger model filed the "
            "document correctly.", "",
            "| Mistake | Document | Result |", "|---|---|---|"]
    for label, doc, expect_caught, caught, _ in faults:
        result = "caught" if caught else "**slips through** (known gap)" if not expect_caught else "**slips through**"
        out.append(f"| {label} | {doc} | {result} |")
    misses = [(m, x) for m, r in reads.items() for x in r["misses"]]
    if misses:
        out += ["", "## Where the readings were wrong", "", "| Model | Document | Field | Read | Answer key |",
                "|---|---|---|---|---|"]
        for m, (doc, f, got, want) in misses:
            out.append(f"| {SHORT.get(m, m)} | {doc} | {f} | {got} | {want} |")
    for name, r in results:
        if r["problems"]:
            out += ["", f"### {name}: outcomes that differ from the key", ""] + [f"- {p}" for p in r["problems"]]
    text = "\n".join(out) + "\n"
    print(text)
    if a.write:
        (HERE / "eval" / "results.md").write_text(text, encoding="utf-8")

    ladder = results[-1][1]
    failed = False
    if ladder["wrong_filings"] or ladder["wrong_records"] or ladder["outcomes"] != ladder["n"]:
        print("FAIL: the ladder must file every document correctly, with zero wrong filings.")
        failed = True
    lost = [label for label, _, expect, caught, _ in faults if expect and not caught]
    if lost:
        print(f"FAIL: the checks no longer catch: {', '.join(lost)}")
        failed = True
    fixed = [label for label, _, expect, caught, _ in faults if not expect and caught]
    if fixed:
        print(f"Note: now caught, update FAULTS and the README: {', '.join(fixed)}")
    if failed:
        sys.exit(1)
    print("PASS: the ladder filed every document correctly with zero wrong filings, "
          "and the checks caught every planted mistake they should.")


if __name__ == "__main__":
    main()
