"""The document index: one row per document the archivist has seen, filed or not.

SQLite, so it is a single file that can live next to the documents. The MCP server
and the reconciliation agent query it; nobody has to open a PDF to find one.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

COLUMNS = ["doc_id", "sha256", "source_name", "status", "doc_type", "party", "document_date", "currency",
           "total_amount", "reference", "summary", "signed", "location", "model", "tier", "cost_usd",
           "reasons", "duplicate_of", "seen_at", "payment", "paid_by", "payment_note"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  doc_id TEXT PRIMARY KEY, sha256 TEXT UNIQUE, source_name TEXT, status TEXT,
  doc_type TEXT, party TEXT, document_date TEXT, currency TEXT, total_amount REAL,
  reference TEXT, summary TEXT, signed INTEGER, location TEXT, model TEXT, tier INTEGER,
  cost_usd REAL, reasons TEXT, duplicate_of TEXT, seen_at TEXT
);
CREATE INDEX IF NOT EXISTS by_amount ON documents(total_amount);
CREATE INDEX IF NOT EXISTS by_ref ON documents(party, reference);
"""


class Index:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        have = {r[1] for r in self.db.execute("PRAGMA table_info(documents)")}
        for col in ("payment", "paid_by", "payment_note"):  # added when the archivist learned to ask recon
            if col not in have:
                self.db.execute(f"ALTER TABLE documents ADD COLUMN {col} TEXT")

    def next_id(self) -> str:
        n = self.db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        return f"D{n + 1:04d}"

    def add(self, row: dict) -> None:
        row = {c: row.get(c) for c in COLUMNS}
        row["seen_at"] = row["seen_at"] or datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.db.execute(f"INSERT INTO documents ({','.join(COLUMNS)}) VALUES ({','.join('?' * len(COLUMNS))})",
                        [row[c] for c in COLUMNS])
        self.db.commit()

    def update(self, doc_id: str, **fields) -> None:
        sets = ", ".join(f"{k} = ?" for k in fields)
        self.db.execute(f"UPDATE documents SET {sets} WHERE doc_id = ?", [*fields.values(), doc_id])
        self.db.commit()

    def get(self, doc_id: str) -> dict | None:
        r = self.db.execute("SELECT * FROM documents WHERE doc_id = ?", [doc_id]).fetchone()
        return dict(r) if r else None

    def by_sha(self, sha: str) -> dict | None:
        r = self.db.execute("SELECT * FROM documents WHERE sha256 = ?", [sha]).fetchone()
        return dict(r) if r else None

    def same_bill(self, rec: dict) -> dict | None:
        """A filed document with the same party, type, reference and amount: the same bill sent twice."""
        if not rec.get("reference"):
            return None
        r = self.db.execute(
            "SELECT * FROM documents WHERE status = 'filed' AND party = ? AND doc_type = ? AND reference = ? "
            "AND (total_amount IS ? OR ABS(total_amount - ?) < 0.005)",
            [rec["party"], rec["doc_type"], rec["reference"], rec.get("total_amount"),
             rec.get("total_amount") or 0]).fetchone()
        return dict(r) if r else None

    def all(self, status: str | None = None) -> list[dict]:
        q, args = "SELECT * FROM documents", []
        if status:
            q, args = q + " WHERE status = ?", [status]
        return [dict(r) for r in self.db.execute(q + " ORDER BY doc_id", args)]

    def find(self, amount: float | None = None, currency: str | None = None, date_from: str | None = None,
             date_to: str | None = None, party: str | None = None, reference: str | None = None,
             text: str | None = None, around: str | None = None, days: int = 21, limit: int = 10) -> list[dict]:
        """Search filed documents. Amounts match to the penny, ignoring sign.

        around + days is a convenience for bank lines: documents dated within `days`
        before or after the bank date (bills are often dated before they are paid).
        """
        q, args = ["status = 'filed'"], []
        if amount is not None:
            q.append("ABS(ABS(total_amount) - ?) < 0.005")
            args.append(abs(float(amount)))
        if currency:
            q.append("currency = ?")
            args.append(currency.upper())
        if around:
            d = date.fromisoformat(around)
            date_from = date_from or str(d - timedelta(days=days))
            date_to = date_to or str(d + timedelta(days=days))
        if date_from:
            q.append("document_date >= ?")
            args.append(date_from)
        if date_to:
            q.append("document_date <= ?")
            args.append(date_to)
        if party:
            q.append("LOWER(party) LIKE ?")
            args.append(f"%{party.lower()}%")
        if reference:
            q.append("REPLACE(LOWER(reference), ' ', '') = ?")
            args.append(reference.lower().replace(" ", ""))
        if text:
            q.append("(LOWER(summary) LIKE ? OR LOWER(party) LIKE ? OR LOWER(reference) LIKE ?)")
            args += [f"%{text.lower()}%"] * 3
        sql = f"SELECT * FROM documents WHERE {' AND '.join(q)} ORDER BY document_date LIMIT ?"
        return [dict(r) for r in self.db.execute(sql, [*args, limit])]
