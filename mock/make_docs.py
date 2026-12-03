"""Make the mock inbox: invented PDFs plus the answer key the eval scores against.

Every company, person, amount and reference here is invented. The bills line up
with the bank lines in the reconciliation agent's mock data (niconemtala/recon-agent),
so the recon agent can ask the archivist for the paperwork behind a bank line.

    python3 mock/make_docs.py        rewrites mock/inbox/ and mock/answer_key.csv
"""
from __future__ import annotations

import csv
from datetime import date
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pdfwriter import write_pdf  # noqa: E402
from scans import logo, scanned_letter, till_receipt  # noqa: E402
from ooxml import docx, pptx, xlsx  # noqa: E402
from emails import eml  # noqa: E402

INBOX = HERE / "inbox"
US = "Fernhill Analytics Ltd, 14 Calder Yard, London EC2A 4NE"

ADDR = {
    "Cloudnote": "Cloudnote ApS, Vesterbrogade 9, 1620 Copenhagen, Denmark",
    "Pixelboard": "Pixelboard Inc., 410 Harbor Way, Oakland CA 94607, USA",
    "Ridewell": "Ridewell UK Ltd, 3 Quay Street, Manchester M3 3HN",
    "ModelForge": "ModelForge, Inc., 88 Mission Lane, San Francisco CA 94105, USA",
    "Harbour Offices": "Harbour Offices Ltd, 2 Dockside Walk, London E14 9TS",
    "Meetscribe": "Meetscribe Ltd, 21 Arden Street, Edinburgh EH9 1BR",
    "PensionTrust": "PensionTrust Workplace Pensions, PO Box 771, Leeds LS1 4AP",
    "Codeharbor": "Codeharbor Inc., 5 Pier Road, Seattle WA 98101, USA",
    "Relaywire": "Relaywire Ltd, Unit 4, Mill Lane, Bristol BS1 6TA",
    "Telcoline": "Telcoline Business, 1 Exchange Square, Birmingham B2 4QA",
    "Namefold": "Namefold Ltd, Unit 3, 9 Kiln Lane, Bristol BS2 0RT",
    "Oakline Furniture": "Oakline Furniture Ltd, Riverside Works, Leicester LE1 5FT",
    "Skyline Card": "Skyline Card Services Ltd, 9 Lantern Court, London SE1 2PF",
    "BrightHire": "BrightHire Talent Ltd, 77 Copper Street, London N1 6LP",
    "ContractorPay": "ContractorPay Global Inc., 300 Lake Street, Chicago IL 60601, USA",
    "Fairway Accountants": "Fairway Accountants LLP, 12 Bell Yard, Reading RG1 2AB",
    "Lumen Bio": "Lumen Bio Ltd, 6 Orchard Science Park, Cambridge CB4 0WS",
    "Quillstone Print": "Quillstone Print, 18 Market Hill, Norwich NR2 1ND",
    "Northbank": "Northbank plc, Business Banking, 1 Northbank Plaza, London EC3V 3LA",
}


def money(x: float) -> str:
    return f"{x:,.2f}"


class Page:
    """Lays out lines top-down."""

    def __init__(self):
        self.lines, self.y = [], 790

    def add(self, text, size=10, bold=False, x=50, gap=None):
        self.lines.append((x, self.y, size, bold, text))
        self.y -= gap if gap is not None else size + 6

    def gap(self, n=10):
        self.y -= n


def bill(path, *, vendor, title, ref_label, ref, date_text, currency, items, tax_rate=0.0,
         tax_label="VAT", adjustments=None, paid_text=None, extra=None, header=None,
         due_text=None, footer=None, totals_label="Total", addr=None):
    """Invoice, receipt or credit note. Returns the computed totals."""
    sym = {"GBP": "GBP", "USD": "USD", "EUR": "EUR"}[currency]
    p = Page()
    p.add(header or vendor, 16, True, gap=18)
    p.add(addr or ADDR[vendor], 8)
    p.gap(14)
    p.add(title, 14, True, gap=20)
    p.add(f"{ref_label}: {ref}")
    p.add(f"Date: {date_text}")
    if due_text:
        p.add(due_text)
    p.gap(6)
    p.add("Bill to:", 9, True)
    p.add(US, 9)
    p.gap(12)
    for line in extra or []:
        p.add(line, 9)
    if extra:
        p.gap(8)
    p.add("Description", 9, True, x=50, gap=0)
    p.add("Amount", 9, True, x=450)
    subtotal = 0.0
    for desc, amt in items:
        p.add(desc, 10, x=50, gap=0)
        p.add(f"{sym} {money(amt)}", 10, x=450)
        subtotal += amt
    p.gap(8)
    tax = round(subtotal * tax_rate, 2)
    p.add("Subtotal", 10, x=330, gap=0)
    p.add(f"{sym} {money(subtotal)}", 10, x=450)
    if tax_rate:
        p.add(f"{tax_label} {int(tax_rate * 100)}%", 10, x=330, gap=0)
        p.add(f"{sym} {money(tax)}", 10, x=450)
    total = round(subtotal + tax, 2)
    adj_total = 0.0
    for label, amt in adjustments or []:
        p.add(label, 10, x=330, gap=0)
        p.add(f"{sym} {money(amt)}", 10, x=450)
        adj_total += amt
    p.add(totals_label, 11, True, x=330, gap=0)
    p.add(f"{sym} {money(total + adj_total)}", 11, True, x=450)
    if paid_text:
        p.gap(10)
        p.add(paid_text, 9)
    if footer:
        p.gap(20)
        for line in footer:
            p.add(line, 8)
    write_pdf(path, [p.lines], title=title)
    return round(total + adj_total, 2)


def text_doc(path, pages, title=""):
    out = []
    for page in pages:
        p = Page()
        for item in page:
            if item == "":
                p.gap(8)
            elif isinstance(item, tuple):
                p.add(*item)
            else:
                p.add(item, 10)
        out.append(p.lines)
    write_pdf(path, out, title=title)


DOCS = []  # (filename, truth dict)


def truth(filename, doc_type, party, date, amount, currency, reference, folder, name, note="",
          duplicate_of="", expect="file"):
    DOCS.append(dict(file=filename, doc_type=doc_type, party=party, document_date=date,
                     total_amount="" if amount is None else f"{amount:.2f}", currency=currency or "",
                     reference=reference or "", expect=expect, folder=folder, filename=name,
                     duplicate_of=duplicate_of, note=note))


def receipt_simple(fn, vendor, ref, date_iso, date_text, cur, items, folder_cat, title="Receipt",
                   ref_label="Receipt number", tax_rate=0.0, note="", **kw):
    amt = bill(INBOX / fn, vendor=vendor, title=title, ref_label=ref_label, ref=ref, date_text=date_text,
               currency=cur, items=items, tax_rate=tax_rate,
               paid_text=kw.pop("paid_text", f"Paid {date_text} by card ending 4417."), **kw)
    doc_type = "invoice" if title.lower().startswith(("invoice", "tax invoice")) else "receipt"
    yyyy = date_iso[:4]
    party = vendor
    truth(fn, doc_type, party, date_iso, amt, cur, ref, f"Finance/Bills/{yyyy}/{folder_cat}/",
          f"{date_iso} {party} - {doc_type.title()} {ref}.pdf", note=note)
    return amt


def build():
    INBOX.mkdir(parents=True, exist_ok=True)
    for f in INBOX.iterdir():
        if f.is_file():
            f.unlink()

    # --- October: the bills behind run 1 of the recon agent -------------------------
    receipt_simple("Cloudnote-receipt-2026-10-01.pdf", "Cloudnote", "CN-2026-104417", "2026-10-01",
                   "1 October 2026", "GBP", [("Cloudnote Team plan, 1 Oct - 31 Oct 2026", 15.00)],
                   "Software & apps", tax_rate=0.20)
    receipt_simple("receipt_pixelboard_oct.pdf", "Pixelboard", "PB-88213", "2026-10-02", "10/02/2026",
                   "USD", [("Pixelboard Pro, 2 seats, billing period Oct 2 - Nov 1, 2026", 32.00)],
                   "Software & apps", note="US date format 10/02/2026 means 2 October")
    receipt_simple("Your Ridewell trip receipt.pdf", "Ridewell", "RW-5520-1931", "2026-10-02",
                   "2 Oct 2026, 18:42", "GBP", [("Trip: Old Street to Paddington", 12.17), ("Booking fee", 0.00)],
                   "Travel: taxis", tax_rate=0.20)
    receipt_simple("ModelForge receipt 2026-10-03.pdf", "ModelForge", "MF-SUB-30017", "2026-10-03",
                   "October 3, 2026", "USD", [("ModelForge Plus subscription, monthly", 20.00)],
                   "AI tools")
    # API usage invoice with a credit applied: Total vs Amount due is the trap.
    amt = bill(INBOX / "modelforge-api-invoice-INV-77031.pdf", vendor="ModelForge", title="Invoice",
               ref_label="Invoice number", ref="INV-77031", date_text="October 5, 2026", currency="USD",
               items=[("API usage, Sep 5 - Oct 4, 2026: 4.1M input tokens", 49.20),
                      ("API usage, Sep 5 - Oct 4, 2026: 0.6M output tokens", 22.17)],
               adjustments=[("Promotional credit applied", -10.00)], totals_label="Amount due",
               paid_text="Charged to card ending 7720 on October 5, 2026.")
    truth("modelforge-api-invoice-INV-77031.pdf", "invoice", "ModelForge", "2026-10-05", amt, "USD", "INV-77031",
          "Finance/Bills/2026/AI tools/", "2026-10-05 ModelForge - Invoice INV-77031.pdf",
          note="amount due 61.37 after a 10.00 credit; the line items add to 71.37")
    # Rent invoice
    amt = bill(INBOX / "INV-HO-18461.pdf", vendor="Harbour Offices", title="Tax Invoice", ref_label="Invoice no.",
               ref="INV-HO-18461", date_text="01/10/2026", currency="GBP",
               items=[("Desk licence, 6 desks, October 2026", 1975.00)], tax_rate=0.20,
               due_text="Due: 05/10/2026", paid_text="Payment by bank transfer to Harbour Offices Ltd.")
    truth("INV-HO-18461.pdf", "invoice", "Harbour Offices", "2026-10-01", amt, "GBP", "INV-HO-18461",
          "Finance/Bills/2026/Rent/", "2026-10-01 Harbour Offices - Invoice INV-HO-18461.pdf",
          note="UK date 01/10/2026 means 1 October")
    # Deposit: this is the document that answers recon's question on B018.
    text_doc(INBOX / "Harbour Offices - deposit demand INV-HO-18262.pdf", [[
        ("Harbour Offices", 16, True), (ADDR["Harbour Offices"], 8), "",
        ("Deposit Demand", 14, True), "Invoice no.: INV-HO-18262", "Date: 28/09/2026", "",
        "To: " + US, "",
        "Security deposit under clause 6.2 of the Desk Licence Agreement dated 28 September 2026.",
        "Equal to one month's licence fee (excluding VAT) for 6 desks at the 2026 rate,",
        "less the 355.00 already held from the previous 2-desk licence.", "",
        "Deposit due: GBP 1,620.00", "VAT: not applicable (deposit, outside the scope of VAT)", "",
        "This deposit is held in a designated client account and is refundable in full",
        "within 30 days of the end of the licence, less any unpaid fees or damage.",
    ]], title="Deposit Demand")
    truth("Harbour Offices - deposit demand INV-HO-18262.pdf", "invoice", "Harbour Offices", "2026-09-28", 1620.00,
          "GBP", "INV-HO-18262", "Finance/Bills/2026/Rent/",
          "2026-09-28 Harbour Offices - Invoice INV-HO-18262.pdf",
          note="refundable security deposit: answers the recon agent's question on B018")
    receipt_simple("meetscribe_invoice_oct26.pdf", "Meetscribe", "MS-INV-2026-1007", "2026-10-07", "7 October 2026",
                   "GBP", [("Meetscribe Business, 3 users, October", 37.50)], "Software & apps", title="Invoice",
                   ref_label="Invoice", tax_rate=0.20, paid_text="Paid by card ending 4417.")
    # Pension schedule (a statement, not a bill)
    text_doc(INBOX / "PensionTrust contribution schedule October 2026.pdf", [[
        ("PensionTrust Workplace Pensions", 16, True), (ADDR["PensionTrust"], 8), "",
        ("Contribution Schedule", 14, True), "Employer: Fernhill Analytics Ltd   Scheme ref: PT-EMP-60218",
        "Pay period: October 2026", "Schedule date: 6 October 2026", "",
        ("Member             Employee     Employer", 9, True),
        "Member 001           410.00       615.00", "Member 002           380.00       570.00",
        "Member 003           282.00       423.00", "Member 004           288.00       432.00", "",
        "Total employee contributions: 1,360.00", "Total employer contributions: 2,040.00",
        ("Total to collect by direct debit on 8 October 2026: GBP 3,400.00", 10, True),
    ]], title="Contribution Schedule")
    truth("PensionTrust contribution schedule October 2026.pdf", "statement", "PensionTrust", "2026-10-06", 3400.00,
          "GBP", "PT-EMP-60218", "Finance/Payroll/2026/Pensions/",
          "2026-10-06 PensionTrust - Statement PT-EMP-60218.pdf")
    # Reseller invoice: the merchant of record is not the vendor.
    amt = bill(INBOX / "Tollgate invoice 1188-2093.pdf", vendor="Codeharbor",
               header="Tollgate Commerce Ltd", addr="Tollgate Commerce Ltd, 5 Saddler Row, Bath BA1 1RS",
               title="Invoice", ref_label="Invoice number", ref="1188-2093",
               date_text="9 October 2026", currency="USD", items=[("Codeharbor Team, 1 month", 19.00)],
               extra=["Tollgate Commerce Ltd is the authorised reseller and Merchant of Record",
                      "for this order, sold on behalf of Codeharbor Inc."],
               paid_text="Paid with card ending 7720.")
    truth("Tollgate invoice 1188-2093.pdf", "invoice", "Codeharbor", "2026-10-09", amt, "USD", "1188-2093",
          "Finance/Bills/2026/Software & apps/", "2026-10-09 Codeharbor - Invoice 1188-2093.pdf",
          note="sold through a reseller: the vendor is Codeharbor, not the reseller Tollgate")
    receipt_simple("Your Ridewell trip receipt (1).pdf", "Ridewell", "RW-5520-2207", "2026-10-12",
                   "12 Oct 2026, 08:15", "GBP", [("Trip: Clerkenwell to Canary Wharf", 18.58)],
                   "Travel: taxis", tax_rate=0.20)
    # Relaywire INV-2207: sent twice, then refunded in November.
    amt = bill(INBOX / "Relaywire_INV-2207.pdf", vendor="Relaywire", title="Invoice", ref_label="Invoice",
               ref="INV-2207", date_text="1 October 2026", currency="GBP",
               items=[("Relaywire Pro, annual licence, Oct 2026 - Sep 2027", 400.00)], tax_rate=0.20,
               due_text="Payment terms: 14 days", paid_text="Pay by bank transfer quoting INV-2207.")
    truth("Relaywire_INV-2207.pdf", "invoice", "Relaywire", "2026-10-01", amt, "GBP", "INV-2207",
          "Finance/Bills/2026/Software & apps/", "2026-10-01 Relaywire - Invoice INV-2207.pdf")
    bill(INBOX / "Relaywire_INV-2207_reminder.pdf", vendor="Relaywire", title="Invoice", ref_label="Invoice",
         ref="INV-2207", date_text="1 October 2026", currency="GBP",
         items=[("Relaywire Pro, annual licence, Oct 2026 - Sep 2027", 400.00)], tax_rate=0.20,
         due_text="Payment terms: 14 days  -  REMINDER, copy sent 13 October 2026",
         paid_text="Pay by bank transfer quoting INV-2207.")
    truth("Relaywire_INV-2207_reminder.pdf", "invoice", "Relaywire", "2026-10-01", amt, "GBP", "INV-2207",
          "", "", expect="duplicate", duplicate_of="Relaywire_INV-2207.pdf",
          note="reminder copy of the same invoice: different bytes, same bill. Explains recon B027.")
    receipt_simple("Telcoline bill October 2026.pdf", "Telcoline", "TL-0042-1026", "2026-10-13", "13 October 2026",
                   "GBP", [("Business mobile, 1 line, October", 31.67)], "Utilities: phone", title="Invoice",
                   ref_label="Account / bill", tax_rate=0.20, paid_text="Collected by direct debit on 13 October 2026.")
    # The mystery 126.00 "Transaction" (recon B030)
    amt = bill(INBOX / "NF-0412.pdf", vendor="Namefold", title="Invoice", ref_label="Invoice no.",
               ref="NF-0412", date_text="14 October 2026", currency="GBP",
               items=[("Domains and DNS, quarterly plan (October to December 2026)", 105.00)], tax_rate=0.20,
               due_text="Account: FERNHILL-01  Billing: quarterly",
               paid_text="Paid by card. Card payments show on your statement as 'Transaction'.")
    truth("NF-0412.pdf", "invoice", "Namefold", "2026-10-14", amt, "GBP", "NF-0412",
          "Finance/Bills/2026/Software & apps/", "2026-10-14 Namefold - Invoice NF-0412.pdf",
          note="answers recon B030 (126.00 'Transaction'): Namefold, billed quarterly")
    receipt_simple("ModelForge receipt 2026-10-19.pdf", "ModelForge", "MF-API-30544", "2026-10-19", "October 19, 2026",
                   "USD", [("API usage top-up", 44.12)], "AI tools")
    # Contractor payout
    amt = bill(INBOX / "ContractorPay INV-CP-0931.pdf", vendor="ContractorPay", title="Invoice",
               ref_label="Invoice", ref="INV-CP-0931", date_text="October 19, 2026", currency="USD",
               items=[("Contractor payment: data engineering, 1-15 Oct (pass-through)", 5250.00),
                      ("ContractorPay platform fee", 89.40)], paid_text="Funded from USD account on October 20, 2026.")
    truth("ContractorPay INV-CP-0931.pdf", "invoice", "ContractorPay", "2026-10-19", amt, "USD", "INV-CP-0931",
          "Finance/Bills/2026/Contract labour/", "2026-10-19 ContractorPay - Invoice INV-CP-0931.pdf")
    receipt_simple("Ridewell receipt 21 Oct.pdf", "Ridewell", "RW-5520-2588", "2026-10-21", "21 Oct 2026, 22:03",
                   "GBP", [("Trip: Soho to Hackney", 14.08)], "Travel: taxis", tax_rate=0.20)
    receipt_simple("Order OF-55102 Oakline Furniture.pdf", "Oakline Furniture", "OF-55102", "2026-10-22",
                   "22 October 2026", "GBP", [("Ergonomic desk chair, graphite", 260.00)], "Office supplies",
                   title="Order receipt", ref_label="Order", tax_rate=0.20,
                   paid_text="Paid by card ending 4417. Delivery to: 9 Wren Mews, London N16 (home address)",
                   note="delivered to a home address: recon B028/B029 is a personal purchase refunded by the employee")
    receipt_simple("Cloudnote-receipt-2026-10-23.pdf", "Cloudnote", "CN-2026-104988", "2026-10-23", "23 October 2026",
                   "GBP", [("Cloudnote Team plan, extra workspace", 15.00)], "Software & apps", tax_rate=0.20)
    # Card plan statement (recon B031)
    text_doc(INBOX / "Skyline statement Oct 2026.pdf", [[
        ("Skyline Card", 16, True), (ADDR["Skyline Card"], 8), "",
        ("Business card statement", 14, True), "Account: Fernhill Analytics Ltd   Statement no.: SKY-ST-2610",
        "Statement date: 24 October 2026", "",
        "Your plan: Metal (business). The Metal plan fee is a bank charge for the card account.",
        "", ("Charges this period", 10, True),
        "24 Oct   Metal plan fee, monthly        124.50", "",
        ("Total plan charges: GBP 124.50", 10, True),
        "Card purchases are itemised in your app and are not part of this fee.",
    ]], title="Business card statement")
    truth("Skyline statement Oct 2026.pdf", "statement", "Skyline Card", "2026-10-24", 124.50, "GBP", "SKY-ST-2610",
          "Finance/Bank/2026/Card statements/", "2026-10-24 Skyline Card - Statement SKY-ST-2610.pdf",
          note="answers recon B031: the 'Skyline Card Plan' line is a bank fee, not software")
    # BrightHire placement fee (recon B033)
    amt = bill(INBOX / "BrightHire invoice BH-3310.pdf", vendor="BrightHire", title="Invoice", ref_label="Invoice no.",
               ref="BH-3310", date_text="20 October 2026", currency="GBP",
               items=[("Placement fee: Data Analyst (permanent hire), 16% of first-year salary", 3200.00)],
               due_text="Due on receipt", paid_text="VAT: BrightHire Talent Ltd is not VAT registered.")
    truth("BrightHire invoice BH-3310.pdf", "invoice", "BrightHire", "2026-10-20", amt, "GBP", "BH-3310",
          "Finance/Bills/2026/Recruitment/", "2026-10-20 BrightHire - Invoice BH-3310.pdf",
          note="answers recon B033: a permanent-hire recruitment fee, not contract labour")
    # Bank statement
    text_doc(INBOX / "Northbank_Statement_2026-10.pdf", [[
        ("Northbank", 16, True), (ADDR["Northbank"], 8), "",
        ("Business Current Account Statement", 14, True),
        "Account name: Fernhill Analytics Ltd   Sort code 40-12-77   Account 31446201",
        "Statement period: 1 October 2026 to 31 October 2026   Statement no. 0034", "Issued: 2 November 2026", "",
        "Opening balance                      84,212.55", "Payments out                         67,388.27",
        "Payments in                               0.00", ("Closing balance                      16,824.28", 10, True),
        "", "Transactions are listed on the following pages.",
    ], [
        ("Transactions", 12, True), "05 Oct  Harbour Offices INV-HO-18461        -2,370.00",
        "05 Oct  Harbour Offices INV-HO-18262        -1,620.00", "16 Oct  Transaction                           -126.00",
        "28 Oct  UK Payroll Bureau Oct payroll      -16,509.22",
    ]], title="Statement")
    truth("Northbank_Statement_2026-10.pdf", "bank_statement", "Northbank", "2026-10-31", None, "GBP", "0034",
          "Finance/Bank/2026/Statements/", "2026-10-31 Northbank - Bank statement 0034.pdf",
          note="statement date is the period end; there is no single total")
    # A signed NDA, three pages, signature on the last page
    text_doc(INBOX / "Mutual NDA - Lumen Bio - executed.pdf", [[
        ("MUTUAL NON-DISCLOSURE AGREEMENT", 14, True), "",
        "This Agreement is made between Fernhill Analytics Ltd (company no. 13377102)",
        "and Lumen Bio Ltd (company no. 11902554), each a 'Party'.", "",
        "Draft prepared 2 October 2026.", "",
        "1. Purpose. The Parties wish to explore a data partnership (the 'Purpose').",
        "2. Confidential Information means any information disclosed by one Party to the other.",
    ], [
        "3. Each Party shall keep the other's Confidential Information confidential.",
        "4. This Agreement lasts for three years from the date it is signed by both Parties.",
        "5. This Agreement is governed by the laws of England and Wales.",
    ], [
        ("Signed by the Parties", 12, True), "",
        "For Fernhill Analytics Ltd:   /s/ A. Mensah, Director     Date: 9 October 2026",
        "For Lumen Bio Ltd:            /s/ R. Halloran, CEO        Date: 11 October 2026",
        "", "Executed copy. Effective date: 11 October 2026.",
    ]], title="Mutual NDA")
    truth("Mutual NDA - Lumen Bio - executed.pdf", "contract", "Lumen Bio", "2026-10-11", None, "", "",
          "Legal/Contracts/Lumen Bio/", "2026-10-11 Lumen Bio - Contract (signed).pdf",
          note="date is the last signature date on page 3, not the draft date on page 1")
    # Board consent
    text_doc(INBOX / "Written resolution - option grants Oct 2026.pdf", [[
        ("FERNHILL ANALYTICS LTD", 14, True), "(the 'Company')", "",
        ("WRITTEN RESOLUTION OF THE DIRECTORS", 12, True), "Circulation date: 15 October 2026", "",
        "The directors resolve that options over 12,000 ordinary shares be granted under",
        "the Company's EMI share option plan to the employees listed in the schedule.", "",
        "Signed: A. Mensah (15 Oct 2026)   J. Patel (16 Oct 2026)",
        "This resolution was passed on 16 October 2026.",
    ]], title="Written resolution")
    truth("Written resolution - option grants Oct 2026.pdf", "corporate", "Fernhill Analytics", "2026-10-16", None,
          "", "", "Corporate/Board resolutions/2026/",
          "2026-10-16 Fernhill Analytics - Resolution (signed).pdf",
          note="passed when the last director signed")
    # Unknown vendor: there is no rule for it, so it should be parked, not guessed.
    receipt_simple("receipt_QS-2291.pdf", "Quillstone Print", "QS-2291", "2026-10-27", "27/10/2026", "GBP",
                   [("Business cards, 500, two designs", 64.00)], "?", tax_rate=0.20,
                   paid_text="Paid in store by card ending 4417.")
    DOCS[-1].update(expect="park", folder="", filename="",
                    note="new vendor with no rule: park and ask, do not invent a folder")
    # Out of scope: a newsletter someone emailed as a PDF
    text_doc(INBOX / "Harbour Offices community newsletter - October.pdf", [[
        ("Harbour Offices: Dockside News", 16, True), "October 2026", "",
        "Pumpkin carving in the atrium on Friday 30 October from 4pm.",
        "The roof terrace closes for winter from 2 November.", "Bike storage is moving to level -1.",
    ]], title="Newsletter")
    truth("Harbour Offices community newsletter - October.pdf", "other", "Harbour Offices", "2026-10-01", None, "",
          "", "", "", expect="skip", note="not a record anyone needs to keep")

    # --- November: the bills behind run 2 ------------------------------------------
    receipt_simple("Cloudnote-receipt-2026-11-03.pdf", "Cloudnote", "CN-2026-105402", "2026-11-03",
                   "3 November 2026", "GBP", [("Cloudnote Team plan, 1 Nov - 30 Nov 2026", 15.00)],
                   "Software & apps", tax_rate=0.20)
    amt = bill(INBOX / "INV-HO-18920.pdf", vendor="Harbour Offices", title="Tax Invoice", ref_label="Invoice no.",
               ref="INV-HO-18920", date_text="01/11/2026", currency="GBP",
               items=[("Desk licence, 6 desks, November 2026", 1975.00)], tax_rate=0.20,
               due_text="Due: 05/11/2026")
    truth("INV-HO-18920.pdf", "invoice", "Harbour Offices", "2026-11-01", amt, "GBP", "INV-HO-18920",
          "Finance/Bills/2026/Rent/", "2026-11-01 Harbour Offices - Invoice INV-HO-18920.pdf")
    amt = bill(INBOX / "BrightHire invoice BH-3377.pdf", vendor="BrightHire", title="Invoice", ref_label="Invoice no.",
               ref="BH-3377", date_text="6 November 2026", currency="GBP",
               items=[("Placement fee: Office Manager (permanent hire), 16% of first-year salary", 2900.00)],
               due_text="Due on receipt", paid_text="VAT: BrightHire Talent Ltd is not VAT registered.")
    truth("BrightHire invoice BH-3377.pdf", "invoice", "BrightHire", "2026-11-06", amt, "GBP", "BH-3377",
          "Finance/Bills/2026/Recruitment/", "2026-11-06 BrightHire - Invoice BH-3377.pdf")
    amt = bill(INBOX / "Relaywire credit note CN-0118.pdf", vendor="Relaywire", title="Credit Note",
               ref_label="Credit note", ref="CN-0118", date_text="9 November 2026", currency="GBP",
               items=[("Refund of duplicate payment against INV-2207", 400.00)], tax_rate=0.20,
               paid_text="Refunded to your bank account on 10 November 2026.", totals_label="Total credit")
    truth("Relaywire credit note CN-0118.pdf", "credit_note", "Relaywire", "2026-11-09", amt, "GBP", "CN-0118",
          "Finance/Bills/2026/Software & apps/", "2026-11-09 Relaywire - Credit note CN-0118.pdf",
          note="closes the INV-2207 double payment")
    receipt_simple("Order OF-58840 Oakline Furniture.pdf", "Oakline Furniture", "OF-58840", "2026-11-16",
                   "16 November 2026", "GBP", [("Monitor arm, single", 74.17)], "Office supplies",
                   title="Order receipt", ref_label="Order", tax_rate=0.20,
                   paid_text="Paid by card ending 4417. Delivery to: Fernhill Analytics, 14 Calder Yard, EC2A 4NE")
    amt = bill(INBOX / "NF-0466.pdf", vendor="Namefold", title="Invoice", ref_label="Invoice no.",
               ref="NF-0466", date_text="17 November 2026", currency="GBP",
               items=[("Domains and DNS, monthly plan (17 November to 16 December 2026)", 105.00)], tax_rate=0.20,
               due_text="Account: FERNHILL-01  Billing: monthly from 17 Nov 2026 (was quarterly; 4 domains added)",
               paid_text="Paid by card. Card payments show on your statement as 'Transaction'.")
    truth("NF-0466.pdf", "invoice", "Namefold", "2026-11-17", amt, "GBP", "NF-0466",
          "Finance/Bills/2026/Software & apps/", "2026-11-17 Namefold - Invoice NF-0466.pdf",
          note="answers recon C012: Namefold moved to monthly billing")
    amt = bill(INBOX / "Fairway Accountants FW-2026-118.pdf", vendor="Fairway Accountants", title="Invoice",
               ref_label="Invoice", ref="FW-2026-118", date_text="16 November 2026", currency="GBP",
               items=[("Quarterly VAT return preparation, Q3 2026", 533.33)], tax_rate=0.20,
               due_text="Terms: 7 days")
    truth("Fairway Accountants FW-2026-118.pdf", "invoice", "Fairway Accountants", "2026-11-16", amt, "GBP",
          "FW-2026-118", "Finance/Bills/2026/Legal & professional/",
          "2026-11-16 Fairway Accountants - Invoice FW-2026-118.pdf",
          note="answers recon C013 (640.00 'Transaction'); 533.33 + 20% VAT rounds to 640.00")
    receipt_simple("ModelForge receipt 2026-11-20.pdf", "ModelForge", "MF-SUB-31120", "2026-11-20",
                   "November 20, 2026", "USD", [("ModelForge Plus subscription, monthly", 20.00)],
                   "AI tools")
    # Exact byte duplicate: the same receipt forwarded twice by the Apps Script
    src = INBOX / "Cloudnote-receipt-2026-11-03.pdf"
    (INBOX / "Fwd Cloudnote-receipt-2026-11-03.pdf").write_bytes(src.read_bytes())
    truth("Fwd Cloudnote-receipt-2026-11-03.pdf", "receipt", "Cloudnote", "2026-11-03", 18.00, "GBP",
          "CN-2026-105402", "", "", expect="duplicate", duplicate_of="Cloudnote-receipt-2026-11-03.pdf",
          note="byte-identical copy")

    # --- Harder ones: scans with no text layer, and traps in the wording ----------------
    till_receipt(INBOX / "IMG_4471.pdf", [
        "^LUNCHBOX", "^Old Street Kiosk", "^VAT No. GB 318 2207 41", "", "06/10/26          12:41",
        "Chicken wrap            6.50", "Flat white              3.25", "-------------------------",
        "TOTAL                  £9.75", "VAT incl @20%          £1.63", "VISA ****4417          £9.75",
        "", "Receipt 0412-118", "^Thank you!"], seed=1)
    truth("IMG_4471.pdf", "receipt", "Lunchbox", "2026-10-06", 9.75, "GBP", "0412-118",
          "Finance/Bills/2026/Meals/", "2026-10-06 Lunchbox - Receipt 0412-118.pdf",
          note="photo of a till receipt, no text layer")
    till_receipt(INBOX / "IMG_4502.pdf", [
        "^LUNCHBOX", "^Old Street Kiosk", "^VAT No. GB 318 2207 41", "", "14/10/26          13:05",
        "Soup of the day         4.90", "Ham & cheese            5.20", "Orange juice            2.30",
        "-------------------------", "TOTAL                 £12.40", "VAT incl @20%          £2.07",
        "VISA ****4417         £12.40", "", "Receipt 0412-266", "^Thank you!"], seed=2, fade=0.55)
    truth("IMG_4502.pdf", "receipt", "Lunchbox", "2026-10-14", 12.40, "GBP", "0412-266",
          "Finance/Bills/2026/Meals/", "2026-10-14 Lunchbox - Receipt 0412-266.pdf",
          note="faded thermal paper, no text layer")
    till_receipt(INBOX / "IMG_4630.pdf", [
        "^LUNCHBOX", "^Old Street Kiosk", "^VAT No. GB 318 2207 41", "", "27/10/26          12:58",
        "Falafel box             6.95", "Iced latte              4.25", "-------------------------",
        "TOTAL                 £11.20", "VAT incl @20%          £1.87", "VISA ****4417         £11.20",
        "", "Receipt 0412-397", "^Thank you!"], seed=3, angle=-3.5)
    truth("IMG_4630.pdf", "receipt", "Lunchbox", "2026-10-27", 11.20, "GBP", "0412-397",
          "Finance/Bills/2026/Meals/", "2026-10-27 Lunchbox - Receipt 0412-397.pdf",
          note="photographed at an angle, no text layer")
    scanned_letter(INBOX / "scan0007.pdf", [
        ("Fairway Accountants LLP", 40, True), (ADDR["Fairway Accountants"], 20, False), "",
        ("INVOICE", 32, True), "Invoice: FW-2026-097", "Date: 30 September 2026", "",
        "To: Fernhill Analytics Ltd", "", "Annual statutory accounts, year ended 31 December 2025",
        "", "Fee                                              2,000.00", "VAT at 20%                                         400.00",
        "Total                                            2,400.00", "Less: retainer received in June           (1,600.00)",
        ("Balance due                                       800.00", 26, True), "",
        "All amounts in GBP. Please pay the balance within 14 days."], seed=4)
    truth("scan0007.pdf", "invoice", "Fairway Accountants", "2026-09-30", 800.00, "GBP", "FW-2026-097",
          "Finance/Bills/2026/Legal & professional/", "2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf",
          note="scanned; total 2,400.00 but only 800.00 is payable after the retainer")
    amt = bill(INBOX / "Invoice CH-55190.pdf", vendor="Codeharbor", title="Invoice", ref_label="Invoice #",
               ref="CH-55190", date_text="11/05/2026", currency="USD", items=[("Codeharbor Team, 1 seat", 19.00)],
               paid_text="Charged to card on file.")
    truth("Invoice CH-55190.pdf", "invoice", "Codeharbor", "2026-11-05", amt, "USD", "CH-55190",
          "Finance/Bills/2026/Software & apps/", "2026-11-05 Codeharbor - Invoice CH-55190.pdf",
          note="US vendor, numeric date 11/05/2026 with nothing else to go on: 5 November")
    amt = bill(INBOX / "Cloudnote invoice CN-INV-2026-0931.pdf", vendor="Cloudnote", title="Invoice",
               ref_label="Invoice", ref="CN-INV-2026-0931", date_text="18 November 2026", currency="EUR",
               items=[("Cloudnote Archive add-on, 12 months", 214.00)],
               paid_text="For information only: approx. GBP 186.12 at today's rate. You are billed in EUR.")
    truth("Cloudnote invoice CN-INV-2026-0931.pdf", "invoice", "Cloudnote", "2026-11-18", amt, "EUR",
          "CN-INV-2026-0931", "Finance/Bills/2026/Software & apps/",
          "2026-11-18 Cloudnote - Invoice CN-INV-2026-0931.pdf", note="billed in EUR; the GBP figure is a guide only")

    # --- Not PDFs: what else arrives by email ---------------------------------------
    serial = lambda iso: (date.fromisoformat(iso) - date(1899, 12, 30)).days  # noqa: E731
    xlsx(INBOX / "Expense claim - L Varga - Nov 2026.xlsx", [("Claim", [
        ["Fernhill Analytics: expense claim"],
        ["Claim ref", "REIMB-5"],
        ["Name", "L. Varga"],
        ["Submitted", ("date", serial("2026-11-11"))],
        [],
        ["Date", "Description", "Category", "Amount (GBP)"],
        [("date", serial("2026-11-10")), "Train, London Liverpool St to Cambridge (Lumen Bio pilot kick-off)",
         "Travel", 19.80],
        [None, None, "Total to reimburse", ("sum", 19.80, "SUM(D7:D7)")],
        [],
        ["Approved by", "A. Brandt", "Receipt attached: yes"],
    ]), ("Notes", [["Paid to the claimant's personal account. Card: none (personal funds)."]])])
    truth("Expense claim - L Varga - Nov 2026.xlsx", "expense_claim", "L. Varga", "2026-11-11", 19.80, "GBP",
          "REIMB-5", "Finance/Expense claims/2026/", "2026-11-11 L. Varga - Expense claim REIMB-5.xlsx",
          note="Excel; dates are real date cells; answers recon C014 (19.80 to L. Varga)")
    docx(INBOX / "Lumen Bio - pilot SOW v3.docx", [
        ("b", "STATEMENT OF WORK No. 1 (DRAFT v3, 24 November 2026)"),
        "Under the Mutual NDA dated 11 October 2026 between Fernhill Analytics Ltd and Lumen Bio Ltd.",
        "",
        ("b", "1. Services"),
        "Fernhill Analytics will build and run a 12-week assay-data pipeline pilot for Lumen Bio.",
        ("b", "2. Fees"),
        ("table", [["Milestone", "Due", "Fee (GBP, ex VAT)"],
                   ["Kick-off and data audit", "Week 2", "6,000.00"],
                   ["Pipeline live on sample data", "Week 8", "9,000.00"],
                   ["Handover and report", "Week 12", "5,000.00"],
                   ["Total", "", "20,000.00"]]),
        ("b", "3. Signatures"),
        "For Fernhill Analytics Ltd: ____________________   Date: __________",
        "For Lumen Bio Ltd: ____________________   Date: __________",
        "Comments from Lumen Bio legal are tracked in v2. Not for signature until finance approves.",
    ])
    truth("Lumen Bio - pilot SOW v3.docx", "contract", "Lumen Bio", "2026-11-24", None, "", "",
          "Legal/Contracts/Lumen Bio/", "2026-11-24 Lumen Bio - Contract (draft).docx",
          note="Word; an unsigned draft with fee figures that are not a bill")
    pptx(INBOX / "Board pack - Q3 2026.pptx", [
        ("Fernhill Analytics: board meeting, 22 October 2026", ["Q3 2026 board pack", "Prepared by the operations team"]),
        ("Q3 in numbers", ["Revenue GBP 184,300 (Q2: 151,900)", "Cash at 30 September: GBP 1,212,400",
                           "Runway: 21 months at current burn", "Headcount: 11"]),
        ("For approval", ["Option grants to two new hires (written resolution to follow)",
                          "Desk licence renewal with Harbour Offices"]),
    ])
    truth("Board pack - Q3 2026.pptx", "board_paper", "Fernhill Analytics", "2026-10-22", None, "", "",
          "Corporate/Board packs/2026/", "2026-10-22 Fernhill Analytics - Board pack.pptx",
          note="PowerPoint; full of money figures, none of them a total to book")
    docx(INBOX / "Harbour Offices invoice INV-HO-19004.docx", [
        ("b", "Harbour Offices Ltd"), ADDR["Harbour Offices"], "",
        ("b", "INVOICE"),
        "Invoice no.: INV-HO-19004",
        "Date: 20 November 2026",
        "Bill to: " + US, "",
        ("table", [["Description", "Amount"],
                   ["Meeting room hire, Boardroom 2, 19 November 2026 (full day)", "GBP 150.00"],
                   ["VAT 20%", "GBP 30.00"],
                   ["Total", "GBP 180.00"]]),
        "Payable within 14 days.",
    ])
    truth("Harbour Offices invoice INV-HO-19004.docx", "invoice", "Harbour Offices", "2026-11-20", 180.00, "GBP",
          "INV-HO-19004", "Finance/Bills/2026/Rent/", "2026-11-20 Harbour Offices - Invoice INV-HO-19004.docx",
          note="Word invoice from a known vendor")
    till_receipt(INBOX / "WhatsApp Image 2026-11-12 at 13.02.41.jpeg", [
        "^LUNCHBOX", "^Old Street Kiosk", "^VAT No. GB 318 2207 41", "", "12/11/26          12:49",
        "Halloumi wrap           6.20", "Sparkling water         2.40", "-------------------------",
        "TOTAL                  £8.60", "VAT incl @20%          £1.43", "VISA ****4417          £8.60",
        "", "Receipt 0412-512", "^Thank you!"], seed=5, angle=2.5, fmt="JPEG")
    truth("WhatsApp Image 2026-11-12 at 13.02.41.jpeg", "receipt", "Lunchbox", "2026-11-12", 8.60, "GBP", "0412-512",
          "Finance/Bills/2026/Meals/", "2026-11-12 Lunchbox - Receipt 0412-512.jpeg",
          note="a JPEG photo forwarded from a phone, no text layer")
    # --- Receipts that are the email itself (no attachment) -------------------------
    eml(INBOX / "Your Ridewell trip on 25 November.eml", sender="Ridewell <receipts@ridewell.example>",
        subject="Your Wednesday evening trip with Ridewell", date="Wed, 25 Nov 2026 19:12:03 +0000", msg_id="rw3304",
        text="Thanks for riding with Ridewell. Total GBP 17.40. Receipt RW-5520-3304.",
        html="""<html><head><style>td{padding:4px}</style></head><body>
<h2>Thanks for riding, Fernhill Analytics</h2>
<p>Ridewell UK Ltd, 3 Quay Street, Manchester M3 3HN</p>
<p>Receipt RW-5520-3304 &middot; 25 November 2026, 18:51</p>
<p>Shoreditch to King&#39;s Cross</p>
<table>
<tr><td>Trip fare</td><td>&pound;14.50</td></tr>
<tr><td>VAT (20%)</td><td>&pound;2.90</td></tr>
<tr><td><b>Total charged</b></td><td><b>&pound;17.40</b></td></tr>
</table>
<p>Charged to Visa &bull;&bull;&bull;&bull; 4417</p>
</body></html>""")
    truth("Your Ridewell trip on 25 November.eml", "receipt", "Ridewell", "2026-11-25", 17.40, "GBP", "RW-5520-3304",
          "Finance/Bills/2026/Travel: taxis/", "2026-11-25 Ridewell - Receipt RW-5520-3304.eml",
          note="an HTML receipt email with no attachment")
    eml(INBOX / "Order confirmed OF-59310.eml", sender="Oakline Furniture <orders@oakline.example>",
        subject="Order confirmed: OF-59310", date="Thu, 26 Nov 2026 10:04:51 +0000", msg_id="of59310",
        text="""Hi Fernhill Analytics,

Thanks for your order. We've taken payment and will dispatch within 2 working days.

Order: OF-59310
Order date: 26 November 2026

1 x Desk lamp, matte black          GBP 37.50
VAT 20%                             GBP 7.50
Order total (paid)                  GBP 45.00

Paid by card ending 4417.
Oakline Furniture Ltd""")
    truth("Order confirmed OF-59310.eml", "receipt", "Oakline Furniture", "2026-11-26", 45.00, "GBP", "OF-59310",
          "Finance/Bills/2026/Office supplies/", "2026-11-26 Oakline Furniture - Receipt OF-59310.eml",
          note="a plain-text order confirmation; payment taken, so a receipt")
    eml(INBOX / "Black Friday at Oakline.eml", sender="Oakline Furniture <hello@oakline.example>",
        subject="Black Friday: 30% off desks, today only", date="Fri, 27 Nov 2026 07:00:00 +0000", msg_id="bf2026",
        html="""<html><body><h1>Black Friday at Oakline</h1>
<table><tr><td>Sit-stand desk</td><td>was &pound;420.00</td><td>now &pound;294.00</td></tr>
<tr><td>Monitor arm</td><td>was &pound;89.00</td><td>now &pound;62.30</td></tr></table>
<p>Order by midnight. Unsubscribe any time.</p></body></html>""")
    truth("Black Friday at Oakline.eml", "other", "Oakline Furniture", "2026-11-27", None, "", "", "", "", expect="skip",
          note="a marketing email that the receipt search also picks up")

    logo(INBOX / "image001.png")
    truth("image001.png", "other", "Harbour Offices", "", None, "", "", "", "", expect="skip",
          note="an email signature logo that came along as an attachment")
    (INBOX / "IMG_4718.HEIC").write_bytes(b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + bytes(64))
    truth("IMG_4718.HEIC", "", "", "", None, "", "", "", "", expect="park",
          note="iPhone photo format the models can't take: parked, not dropped")
    (INBOX / "invite.ics").write_text("BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR\n")

    with open(HERE / "answer_key.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(DOCS[0].keys()))
        w.writeheader()
        w.writerows(DOCS)
    print(f"{len(DOCS)} documents in {INBOX.relative_to(HERE.parent)}/, answer key in mock/answer_key.csv")


if __name__ == "__main__":
    build()
