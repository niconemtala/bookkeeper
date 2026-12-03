"""Where a document goes and what it is called. Plain tables, read by code.

rules.csv     doc_type, party, folder   (party "*" = any party; specific rows win)
vendors.csv   party, category, source   (the category for bills from that party)

When a person corrects a filing, a row is added here. That is the whole learning loop:
the correction is a rule the next run applies, not a note the model has to re-read.
"""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

LABEL = {"invoice": "Invoice", "receipt": "Receipt", "credit_note": "Credit note", "statement": "Statement",
         "bank_statement": "Bank statement", "expense_claim": "Expense claim", "contract": "Contract",
         "corporate": "Resolution", "board_paper": "Board pack", "payroll": "Payroll report", "other": "Document"}
BILLS = {"invoice", "receipt", "credit_note"}
SIGNABLE = {"contract", "corporate"}


class Rules:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.rules = self._read("rules.csv")
        self.vendors = self._read("vendors.csv")

    def _read(self, name):
        path = self.folder / name
        with open(path, newline="", encoding="utf-8") as f:
            return [r for r in csv.DictReader(f)]

    @property
    def known_parties(self) -> list[str]:
        names = {v["party"] for v in self.vendors} | {r["party"] for r in self.rules if r["party"] != "*"}
        return sorted(names, key=len, reverse=True)

    def category(self, party: str) -> str | None:
        return next((v["category"] for v in self.vendors if v["party"] == party), None)

    def folder_for(self, rec: dict) -> tuple[str | None, str]:
        """Return (folder, why). folder is None when no rule covers the document."""
        t, party = rec["doc_type"], rec["party"]
        rows = [r for r in self.rules if r["doc_type"] == t]
        row = next((r for r in rows if r["party"] == party), None) or next((r for r in rows if r["party"] == "*"), None)
        if row is None:
            return None, f"no rule for {t} documents"
        if row["folder"] == "SKIP":
            return "SKIP", "out of scope"
        cat = self.category(party)
        if "{category}" in row["folder"] and cat is None:
            return None, f"no category for {party}: a new vendor"
        folder = row["folder"].format(yyyy=rec["document_date"][:4], category=cat or "", party=party)
        why = "rule " + (f"for {party}" if row["party"] != "*" else f"for any {t}")
        return folder, why

    @staticmethod
    def filename(rec: dict, ext: str = ".pdf") -> str:
        """Same name whatever the format; the original extension is kept."""
        parts = [LABEL[rec["doc_type"]]]
        if rec.get("reference") and rec["doc_type"] not in SIGNABLE:
            parts.append(rec["reference"])
        name = f"{rec['document_date']} {rec['party']} - {' '.join(parts)}"
        if rec["doc_type"] in SIGNABLE:
            name += " (signed)" if rec.get("signed") else " (draft)"
        return _safe(name) + ext.lower()

    # --- corrections -----------------------------------------------------------
    def add_rule(self, doc_type: str, party: str, folder: str) -> None:
        self._append("rules.csv", {"doc_type": doc_type, "party": party, "folder": folder,
                                   "source": f"correction {date.today()}"})
        self.rules = self._read("rules.csv")

    def add_vendor(self, party: str, category: str, source: str | None = None) -> None:
        self._append("vendors.csv", {"party": party, "category": category,
                                     "source": source or f"correction {date.today()}"})
        self.vendors = self._read("vendors.csv")

    def _append(self, name, row):
        path = self.folder / name
        with open(path, newline="", encoding="utf-8") as f:
            fields = next(csv.reader(f))
        with open(path, "a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=fields).writerow({k: row.get(k, "") for k in fields})


def _safe(name: str) -> str:
    return "".join("-" if c in '/\\:*?"<>|' else c for c in name).strip()
