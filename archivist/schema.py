"""The one record the model fills in for every document. Code does everything else."""
from __future__ import annotations

DOC_TYPES = ["invoice", "receipt", "credit_note", "statement", "bank_statement", "expense_claim",
             "contract", "corporate", "board_paper", "payroll", "other"]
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
        "currency": {"anyOf": [{"type": "string", "enum": CURRENCIES}, {"type": "null"}]},  # anyOf: Claude rejects null in an enum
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
contribution statement), bank_statement, expense_claim (a person claiming back what they spent for the \
company), contract, corporate (board or shareholder resolutions and minutes), board_paper (a board pack or \
report prepared for a board meeting), payroll, or other \
(anything nobody needs to keep for the books or the company record, such as a newsletter).
- party: the other business or person on the document, as a short name without "Ltd", "Inc." or "LLP". If the \
goods were sold through a reseller or merchant of record, the party is the business whose product it is, not \
the reseller. For {org}'s own internal papers (resolutions, board packs), the party is {org}. For an \
expense claim, the party is the person claiming, as written (e.g. "L. Varga").
- document_date: YYYY-MM-DD. Invoices, receipts, credit notes and statements: the issue date printed on the \
document. Contracts: the date the last party signed, or for an unsigned draft the date on the draft. Resolutions: the \
date passed. Board packs: the meeting date. Expense claims: the date submitted. Bank \
statements: the last day of the statement period. Read numeric dates in the issuer's convention: US \
businesses write month/day/year, UK and European ones day/month/year.
- reference: the invoice, receipt, order, credit note, statement, claim or scheme number exactly as printed, \
or null.
- currency: GBP, USD or EUR, or null when there is no money amount.
- subtotal, tax, adjustments, total_amount: plain numbers. total_amount is the amount actually payable, paid or \
credited, after any credits or discounts (put those, as a negative number, in adjustments). Use null when the \
document has no such figure (contracts, board papers, bank statements).
- signed: true if the document is executed (signatures with dates), false if it is a draft, null if it is not \
something that gets signed.
- summary: one plain sentence on what the document is.

The document may be a PDF, a photo, or the text of a Word, Excel or PowerPoint file. For a spreadsheet, \
read the figures from the cells; the total is the amount the sheet says is payable or claimed.

If a value is not on the document, use null. Never guess a number."""

USER_PROMPT = "Read the attached document and fill in the record."
