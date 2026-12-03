"""The one record the model fills in for every document. Code does everything else."""
from __future__ import annotations

DOC_TYPES = ["invoice", "receipt", "credit_note", "statement", "bank_statement",
             "contract", "corporate", "payroll", "other"]
CURRENCIES = ["GBP", "USD", "EUR"]

_num = {"type": ["number", "null"]}
_str = {"type": ["string", "null"]}

RECORD_SCHEMA = {
    "type": "object",
    "properties": {
        "doc_type": {"type": "string", "enum": DOC_TYPES},
        "party": {"type": "string"},
        "document_date": {"type": "string", "description": "YYYY-MM-DD"},
        "reference": _str,
        "currency": {"type": ["string", "null"], "enum": CURRENCIES + [None]},
        "subtotal": _num,
        "tax": _num,
        "adjustments": _num,
        "total_amount": _num,
        "signed": {"type": ["boolean", "null"]},
        "summary": {"type": "string"},
    },
    "required": ["doc_type", "party", "document_date", "reference", "currency", "subtotal", "tax",
                 "adjustments", "total_amount", "signed", "summary"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You read one business document for {org}'s bookkeeping and fill in a record. \
You only read: code decides where the document is filed, so report what the document says and nothing more.

Fields:
- doc_type: invoice, receipt (proof of a payment already made), credit_note, statement (account, card or \
contribution statement), bank_statement, contract, corporate (board or shareholder papers), payroll, or other \
(anything nobody needs to keep for the books or the company record, such as a newsletter).
- party: the other business or person on the document, as a short name without "Ltd", "Inc." or "LLP". If the \
goods were sold through a reseller or merchant of record, the party is the business whose product it is, not \
the reseller. For {org}'s own internal papers (board resolutions), the party is {org}.
- document_date: YYYY-MM-DD. Invoices, receipts, credit notes and statements: the issue date printed on the \
document. Contracts: the date the last party signed. Board papers: the date the resolution was passed. Bank \
statements: the last day of the statement period. Read numeric dates in the issuer's convention: US \
businesses write month/day/year, UK and European ones day/month/year.
- reference: the invoice, receipt, order, credit note, statement or scheme number exactly as printed, or null.
- currency: GBP, USD or EUR, or null when there is no money amount.
- subtotal, tax, adjustments, total_amount: plain numbers. total_amount is the amount actually payable, paid or \
credited, after any credits or discounts (put those, as a negative number, in adjustments). Use null when the \
document has no such figure (contracts, board papers, bank statements).
- signed: true if the document is executed (signatures with dates), false if it is a draft, null if it is not \
something that gets signed.
- summary: one plain sentence on what the document is.

If a value is not on the document, use null. Never guess a number."""

USER_PROMPT = "Read the attached PDF and fill in the record."
