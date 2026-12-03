"""Checks on what the model read. A record that fails any check goes up the ladder.

These are the reason a cheap model can go first: it does not have to be trusted,
only checked. None of them need a model.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from .schema import CURRENCIES, DOC_TYPES

MONEY_TYPES = {"invoice", "receipt", "credit_note", "statement", "expense_claim"}
NEEDS_REF = {"invoice", "receipt", "credit_note", "statement", "bank_statement", "expense_claim"}
BILLS = {"invoice", "receipt", "credit_note"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _a(t: str) -> str:
    return ("an " if t[:1] in "aeiou" else "a ") + t.replace("_", " ")


TOTAL_WORDS = re.compile(r"total|due|balance|payable|to pay|paid|charged|amount|credit|refund|reimburse|"
                         r"contribution|you owe|grand", re.I)


def _labelled(text: str, total: float) -> bool:
    """The total sits on a line that names it as a total, not on a VAT or line-item row."""
    forms = amount_forms(total)
    return any(TOTAL_WORDS.search(line) for line in text.splitlines() if any(f in line for f in forms))


_REF_LABEL = re.compile(r"^(invoice|statement|receipt|order|credit note|account|claim|bill|ref(erence)?|"
                        r"document)\s*(no\.?|number|#|ref\.?)?\s*[:#.]?\s*(?=\S*\d)", re.I)


def clean_reference(ref):
    """'Statement no. 0034' -> '0034'. The label is not part of the number."""
    if not ref:
        return ref
    out = _REF_LABEL.sub("", ref.strip()).strip()
    return out or ref.strip()


NO_AMOUNT = {"contract", "corporate", "board_paper", "other"}


def tidy(record: dict | None) -> dict | None:
    """Papers that aren't bills carry no amount for the books, whatever figures they mention.

    A draft contract's fee table or a board pack's revenue line is not something to pay or
    match against a bank line, so code clears the money fields rather than trusting the model to.
    """
    if record is None:
        return record
    record = {**record, "reference": clean_reference(record.get("reference"))}
    if record.get("doc_type") not in NO_AMOUNT:
        return record
    return {**record, "subtotal": None, "tax": None, "adjustments": None, "total_amount": None, "currency": None}


def amount_forms(x: float) -> list[str]:
    return [f"{x:,.2f}", f"{x:.2f}"]


def check(record: dict | None, text: str, known_parties: list[str], today: date | None = None,
          org: str = "") -> list[str]:
    """Return the reasons this record can't be trusted. An empty list means it passed."""
    if record is None:
        return ["no record"]
    today = today or date.today()
    fails: list[str] = []
    t = record.get("doc_type")
    if t not in DOC_TYPES:
        fails.append(f"unknown doc_type {t!r}")
    if t == "other":  # out of scope: it won't be filed, so there is nothing to get wrong
        return fails
    try:
        d = date.fromisoformat(record.get("document_date") or "")
        if not date(2015, 1, 1) <= d <= today + timedelta(days=60):
            fails.append(f"implausible date {d}")
    except ValueError:
        fails.append(f"date is not YYYY-MM-DD: {record.get('document_date')!r}")
    if not (record.get("party") or "").strip():
        fails.append("no party")
    cur = record.get("currency")
    if cur is not None and cur not in CURRENCIES:
        fails.append(f"unknown currency {cur!r}")

    total = record.get("total_amount")
    if t in MONEY_TYPES:
        if total is None:
            fails.append(f"{_a(t)} needs a total")
        if cur is None:
            fails.append(f"{_a(t)} needs a currency")
    if t in NEEDS_REF and not record.get("reference"):
        fails.append(f"{_a(t)} needs a reference")

    # Arithmetic: the parts must add up to the total.
    sub = record.get("subtotal")
    if sub is not None and total is not None:
        parts = sub + (record.get("tax") or 0) + (record.get("adjustments") or 0)
        if abs(parts - total) > 0.011:
            fails.append(f"subtotal + tax + adjustments = {parts:.2f}, not the total {total:.2f}")

    # Grounding: the figures the books depend on must be printed on the document.
    if text.strip():
        flat = _norm(text)
        squashed = flat.replace(" ", "")
        if total is not None and not any(f in flat for f in amount_forms(abs(total))):
            fails.append(f"total {total:.2f} is not printed on the document")
        elif total is not None and t in MONEY_TYPES and not _labelled(text, abs(total)):
            fails.append(f"{total:.2f} is printed, but not on a line that says total, due, paid or similar")
        ref = record.get("reference")
        if ref and _norm(ref).replace(" ", "") not in squashed:
            fails.append(f"reference {ref!r} is not printed on the document")
        party = _norm(record.get("party") or "")
        words = [w for w in re.findall(r"[a-z0-9]+", party) if len(w) > 2]
        if words and not any(w in flat for w in words):
            fails.append(f"party {record.get('party')!r} does not appear on the document")
        # Resellers: if the document names a business we already know and the record names
        # one we don't, the model probably took the reseller for the vendor.
        if t in BILLS and canonical(record.get("party") or "", known_parties) is None:
            named = [k for k in known_parties if _norm(k) in flat and _norm(k) != _norm(org)]
            if named:
                fails.append(f"record says {record.get('party')!r} but the document names {named[0]!r}, a known vendor")
    return fails


_SUFFIX = re.compile(r"\b(ltd|limited|inc|llp|plc|aps|llc|gmbh|co)\.?$", re.I)


def canonical(party: str, known: list[str]) -> str | None:
    """Match a party name to a known one ('Harbour Offices Ltd' -> 'Harbour Offices')."""
    p = _SUFFIX.sub("", party.strip()).strip(" ,.").lower()
    if not p:
        return None
    for k in known:
        kl = k.lower()
        if p == kl or p.startswith(kl + " ") or kl.startswith(p + " ") and len(p) > 4:
            return k
    return None
