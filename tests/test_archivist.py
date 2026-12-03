"""Unit tests. Standard library only, no network, no model:  python3 -m unittest discover tests"""
from __future__ import annotations

import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from archivist.checks import canonical, check  # noqa: E402
from archivist.index import Index  # noqa: E402
from archivist.mcp_server import handle, serve  # noqa: E402
from archivist.pipeline import Archivist, agree, read_document  # noqa: E402
from archivist.providers import Reading  # noqa: E402
from archivist.rules import Rules  # noqa: E402
from archivist.sources import LocalInbox  # noqa: E402
from archivist.storage import LocalFolder, OneDrive, StorageError  # noqa: E402

TODAY = date(2026, 12, 3)
KNOWN = ["Northbank", "Codeharbor", "Harbour Offices", "Fernhill Analytics"]
TEXT = """Harbour Offices Ltd
Invoice INV-HO-18461   Date: 1 October 2026
Desk licence, October      GBP 1,975.00
VAT 20%                    GBP 395.00
Total                      GBP 2,370.00"""


def record(**over):
    r = {"doc_type": "invoice", "party": "Harbour Offices Ltd", "document_date": "2026-10-01",
         "currency": "GBP", "total_amount": 2370.00, "subtotal": 1975.00, "tax": 395.00, "adjustments": None,
         "reference": "INV-HO-18461", "summary": "Desk licence for October", "signed": None}
    r.update(over)
    return r


class FakeProvider:
    """Hands back a set reading per model, and counts the calls."""

    def __init__(self, by_model: dict):
        self.by_model, self.calls = by_model, []

    def read(self, pdf, model):
        self.calls.append(model)
        rec = self.by_model.get(model)
        return Reading(rec, model, 1000, 100, {"a": 0.001, "b": 0.01, "c": 0.05}.get(model, 0))


class Checks(unittest.TestCase):
    def test_good_record_passes(self):
        self.assertEqual(check(record(), TEXT, KNOWN, TODAY), [])

    def test_total_must_be_printed(self):
        fails = check(record(total_amount=2730.00, subtotal=2275.00, tax=455.00), TEXT, KNOWN, TODAY)
        self.assertTrue(any("not printed" in f for f in fails))

    def test_parts_must_add_up(self):
        fails = check(record(subtotal=1900.00), TEXT, KNOWN, TODAY)
        self.assertTrue(any("subtotal + tax" in f for f in fails))

    def test_reference_must_be_printed(self):
        self.assertTrue(check(record(reference="INV-HO-18416"), TEXT, KNOWN, TODAY))

    def test_invoice_needs_total_and_reference(self):
        fails = check(record(total_amount=None, subtotal=None, tax=None, reference=""), TEXT, KNOWN, TODAY)
        self.assertIn("an invoice needs a total", fails)
        self.assertIn("an invoice needs a reference", fails)

    def test_future_date_fails(self):
        self.assertTrue(check(record(document_date="2027-10-01"), TEXT, KNOWN, TODAY))

    def test_reseller_taken_for_vendor(self):
        text = "Tollgate Commerce Ltd, reseller for Codeharbor\nOrder 1188-2093\nTotal USD 19.00"
        rec = record(party="Tollgate Commerce", currency="USD", total_amount=19.0, subtotal=None, tax=None,
                     reference="1188-2093")
        self.assertTrue(any("known vendor" in f for f in check(rec, text, KNOWN, TODAY)))
        self.assertEqual(check({**rec, "party": "Codeharbor"}, text, KNOWN, TODAY), [])

    def test_own_company_is_not_a_reseller_signal(self):
        text = TEXT + "\nBill to: Fernhill Analytics Ltd"
        rec = record(party="Quillstone Print", reference="INV-HO-18461")
        fails = check(rec, text + "\nQuillstone Print", KNOWN, TODAY, org="Fernhill Analytics")
        self.assertFalse(any("Fernhill" in f for f in fails))

    def test_scan_skips_grounding(self):
        self.assertEqual(check(record(total_amount=99.0, subtotal=None, tax=None), "", KNOWN, TODAY), [])

    def test_canonical(self):
        self.assertEqual(canonical("Harbour Offices Ltd", KNOWN), "Harbour Offices")
        self.assertIsNone(canonical("Quillstone Print", KNOWN))


class Ladder(unittest.TestCase):
    pdf = Path("x.pdf")

    def test_cheap_model_wins_when_it_passes(self):
        p = FakeProvider({"a": record(), "b": record(), "c": record()})
        rr = read_document(self.pdf, p, ["a", "b", "c"], KNOWN, TEXT, TODAY)
        self.assertEqual((rr.model, p.calls), ("a", ["a"]))

    def test_failed_check_goes_up_the_ladder(self):
        p = FakeProvider({"a": record(total_amount=2730.0, subtotal=None, tax=None), "b": record()})
        rr = read_document(self.pdf, p, ["a", "b", "c"], KNOWN, TEXT, TODAY)
        self.assertEqual((rr.model, rr.tier, p.calls), ("b", 2, ["a", "b"]))
        self.assertTrue(rr.attempts[0].failures)
        self.assertAlmostEqual(rr.cost, 0.011)

    def test_nobody_passes_so_it_parks(self):
        p = FakeProvider({})
        rr = read_document(self.pdf, p, ["a", "b", "c"], KNOWN, TEXT, TODAY)
        self.assertIsNone(rr.record)
        self.assertEqual(len(rr.attempts), 3)

    def test_scan_needs_two_models_to_agree(self):
        p = FakeProvider({"a": record(), "b": record(total_amount=2730.0, subtotal=None, tax=None), "c": record()})
        rr = read_document(self.pdf, p, ["a", "b", "c"], KNOWN, "", TODAY)
        self.assertEqual(rr.model, "c")  # a and c agree; b disagrees
        p = FakeProvider({"a": record()})
        self.assertIsNone(read_document(self.pdf, p, ["a"], KNOWN, "", TODAY).record)

    def test_agree(self):
        self.assertTrue(agree(record(), record(summary="different words", reference="inv-ho-18461")))
        self.assertFalse(agree(record(), record(document_date="2026-01-10")))


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copy(HERE / "rules.csv", self.tmp / "rules.csv")
        shutil.copy(HERE / "vendors.csv", self.tmp / "vendors.csv")
        self.rules = Rules(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_known_vendor_files_by_category(self):
        folder, _ = self.rules.folder_for(record(party="Harbour Offices"))
        self.assertEqual(folder, "Finance/Bills/2026/Rent/")
        self.assertEqual(self.rules.filename(record(party="Harbour Offices")),
                         "2026-10-01 Harbour Offices - Invoice INV-HO-18461.pdf")

    def test_unknown_vendor_parks(self):
        folder, why = self.rules.folder_for(record(party="Quillstone Print"))
        self.assertIsNone(folder)
        self.assertIn("Quillstone", why)

    def test_other_is_skipped(self):
        self.assertEqual(self.rules.folder_for(record(doc_type="other"))[0], "SKIP")

    def test_new_vendor_rule_is_learned(self):
        self.rules.add_vendor("Quillstone Print", "Print & stationery")
        folder, _ = Rules(self.tmp).folder_for(record(party="Quillstone Print"))
        self.assertEqual(folder, "Finance/Bills/2026/Print & stationery/")


class Dedupe(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copy(HERE / "rules.csv", self.tmp / "rules.csv")
        shutil.copy(HERE / "vendors.csv", self.tmp / "vendors.csv")
        (self.tmp / "inbox").mkdir()
        self.text = TEXT

    def tearDown(self):
        import archivist.pipeline as pl
        pl.extract_text = self.real_extract
        shutil.rmtree(self.tmp)

    def arch(self, provider):
        import archivist.pipeline as pl
        self.real_extract = getattr(self, "real_extract", pl.extract_text)
        pl.extract_text = lambda pdf: self.text  # the fake PDFs carry no real text layer
        return Archivist(provider, ["a", "b"], Rules(self.tmp), LocalFolder(self.tmp / "filed"),
                         Index(self.tmp / "index.sqlite"), today=TODAY, org="Fernhill Analytics")

    def test_identical_bytes_are_not_read_twice(self):
        (self.tmp / "inbox" / "1.pdf").write_bytes(b"%PDF same")
        (self.tmp / "inbox" / "2 copy.pdf").write_bytes(b"%PDF same")
        p = FakeProvider({"a": record(party="Harbour Offices")})
        out = self.arch(p).run(LocalInbox(self.tmp / "inbox"))
        self.assertEqual([o.status for o in out], ["filed", "duplicate"])
        self.assertEqual(p.calls, ["a"])

    def test_same_bill_different_bytes(self):
        (self.tmp / "inbox" / "1.pdf").write_bytes(b"%PDF original")
        (self.tmp / "inbox" / "2 reminder.pdf").write_bytes(b"%PDF reminder")
        a = self.arch(FakeProvider({"a": record(party="Harbour Offices")}))
        out = a.run(LocalInbox(self.tmp / "inbox"))
        self.assertEqual([o.status for o in out], ["filed", "duplicate"])
        self.assertEqual(len(list((self.tmp / "filed").rglob("*.pdf"))), 1)

    def test_unreadable_format_parks_without_a_read(self):
        (self.tmp / "inbox" / "IMG_1.HEIC").write_bytes(b"heic")
        (self.tmp / "inbox" / "invite.ics").write_text("BEGIN:VCALENDAR")
        p = FakeProvider({})
        out = self.arch(p).run(LocalInbox(self.tmp / "inbox"))
        self.assertEqual([(o.source_name, o.status) for o in out], [("IMG_1.HEIC", "parked")])
        self.assertIn(".heic", out[0].why)
        self.assertEqual(p.calls, [])

    def test_original_format_is_kept(self):
        (self.tmp / "inbox" / "photo.jpeg").write_bytes(b"jpeg bytes")
        a = self.arch(FakeProvider({"a": record(party="Harbour Offices"), "b": record(party="Harbour Offices")}))
        self.text = ""  # a photo: no text layer, so two models must agree
        out = a.run(LocalInbox(self.tmp / "inbox"))
        self.assertEqual(out[0].status, "filed")
        self.assertTrue(out[0].location.endswith("INV-HO-18461.jpeg"))

    def test_a_contract_carries_no_amount(self):
        (self.tmp / "inbox" / "sow.docx").write_bytes(b"docx bytes")
        self.text = "Statement of work. Harbour Offices. Fees total GBP 2,370.00"
        rec = record(party="Harbour Offices", doc_type="contract", signed=False, reference=None)
        out = self.arch(FakeProvider({"a": rec})).run(LocalInbox(self.tmp / "inbox"))
        self.assertEqual(out[0].status, "filed")
        self.assertIsNone(out[0].record["total_amount"])
        self.assertIsNone(out[0].record["currency"])

    def test_second_run_only_reads_new_files(self):
        (self.tmp / "inbox" / "1.pdf").write_bytes(b"%PDF one")
        a = self.arch(FakeProvider({"a": record(party="Harbour Offices")}))
        a.run(LocalInbox(self.tmp / "inbox"))
        self.assertEqual(a.run(LocalInbox(self.tmp / "inbox")), [])

    def test_correction_teaches_a_rule_and_refiles(self):
        (self.tmp / "inbox" / "q.pdf").write_bytes(b"%PDF quill")
        self.text = TEXT.replace("Harbour Offices Ltd", "Quillstone Print")
        a = self.arch(FakeProvider({"a": record(party="Quillstone Print")}))
        out = a.run(LocalInbox(self.tmp / "inbox"))
        self.assertEqual(out[0].status, "parked")
        a.rules.add_vendor("Quillstone Print", "Print & stationery")
        done = a.refile_parked(LocalInbox(self.tmp / "inbox"))
        self.assertEqual(done[0].location,
                         "Finance/Bills/2026/Print & stationery/2026-10-01 Quillstone Print - Invoice INV-HO-18461.pdf")
        moved = a.correct(done[0].doc_id, folder="Finance/Print/{yyyy}/")
        self.assertTrue(moved.location.startswith("Finance/Print/2026/"))
        self.assertTrue((self.tmp / "filed" / moved.location).exists())
        self.assertEqual(a.index.get(done[0].doc_id)["location"], moved.location)


class Formats(unittest.TestCase):
    """Word, Excel and PowerPoint text, from files built by the mock writers."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(HERE / "mock"))
        from ooxml import docx, pptx, xlsx
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        docx(d / "a.docx", [("b", "INVOICE"), "Invoice no.: W-1", ("table", [["Item", "Amount"], ["Total", "GBP 1,234.50"]])])
        xlsx(d / "a.xlsx", [("Claim", [["Ref", "C-9"], ["Date", ("date", 46336)], ["Total", ("sum", 19.8, "SUM(B1:B2)")],
                                       ["Qty", 3]])])
        pptx(d / "a.pptx", [("Board meeting", ["Cash GBP 10"]), ("Second", ["Line two"])])
        (d / "a.heic").write_bytes(b"x")
        (d / "broken.docx").write_bytes(b"not a zip")
        cls.d = d

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_word_paragraphs_and_tables(self):
        from archivist.formats import extract_text
        text = extract_text(self.d / "a.docx")
        self.assertIn("Invoice no.: W-1", text)
        self.assertIn("Total | GBP 1,234.50", text)

    def test_excel_dates_and_money(self):
        from archivist.formats import extract_text
        text = extract_text(self.d / "a.xlsx")
        self.assertIn("2026-11-10", text)       # a date cell, shown as a date
        self.assertIn("Total\t19.80", text)     # a formula's cached value, shown as money
        self.assertIn("[Sheet: Claim]", text)

    def test_powerpoint_slides_in_order(self):
        from archivist.formats import extract_text
        text = extract_text(self.d / "a.pptx")
        self.assertLess(text.index("Board meeting"), text.index("Second"))

    def test_email_body_keeps_label_and_amount_together(self):
        from archivist.formats import extract_text
        from email.message import EmailMessage
        m = EmailMessage()
        m["From"], m["Subject"] = "Ridewell <r@example.com>", "Your trip"
        m.set_content("plain")
        m.add_alternative("<style>x{}</style><table><tr><td>VAT</td><td>&pound;2.90</td></tr>"
                          "<tr><td>Total charged</td><td>&pound;17.40</td></tr></table>", subtype="html")
        (self.d / "r.eml").write_bytes(bytes(m))
        text = extract_text(self.d / "r.eml")
        self.assertIn("Subject: Your trip", text)
        self.assertIn("Total charged £17.40", text)
        self.assertNotIn("x{}", text)
        rec = record(party="Ridewell", reference=None, doc_type="receipt", total_amount=2.90, subtotal=None, tax=None)
        self.assertTrue(any("not on a line" in f for f in check(rec, text, KNOWN, TODAY)))

    def test_unknown_and_broken_files(self):
        from archivist.formats import extract_text, kind_of
        self.assertIsNone(kind_of(self.d / "a.heic"))
        self.assertEqual(kind_of(Path("X.JPEG")), "image")
        self.assertEqual(extract_text(self.d / "broken.docx"), "")

    def test_grounding_works_on_office_text(self):
        from archivist.formats import extract_text
        text = extract_text(self.d / "a.docx")
        rec = record(party="W", reference="W-1", total_amount=1234.50, subtotal=None, tax=None)
        self.assertEqual(check({**rec, "party": "Invoice"}, text, KNOWN, TODAY), [])
        self.assertTrue(check({**rec, "total_amount": 1243.50}, text, KNOWN, TODAY))


class Storage(unittest.TestCase):
    def test_local_never_overwrites_or_escapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = LocalFolder(tmp)
            self.assertEqual(s.put("A/", "x.pdf", b"one"), "A/x.pdf")
            with self.assertRaises(StorageError):
                s.put("A/", "x.pdf", b"two")
            with self.assertRaises(StorageError):
                s.put("../", "evil.pdf", b"x")
            self.assertEqual(s.get("A/x.pdf"), b"one")

    def test_local_read_back_is_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = LocalFolder(tmp)
            real_read = Path.read_bytes
            Path.read_bytes = lambda self: b"corrupted"
            try:
                with self.assertRaises(StorageError):
                    s.put("A/", "x.pdf", b"one")
            finally:
                Path.read_bytes = real_read


class FakeGraph:
    """Just enough of Microsoft Graph for the adapter: a dict of path -> bytes."""

    def __init__(self, corrupt=False):
        self.files, self.calls, self.corrupt = {}, [], corrupt

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url))
        if "login.microsoftonline.com" in url:
            return 200, json.dumps({"access_token": "t"}).encode()
        assert headers.get("Authorization") == "Bearer t"
        path = url.split("root:/", 1)[-1].split(":", 1)[0]
        from urllib.parse import unquote
        path = unquote(path)
        if method == "GET" and url.endswith("/content"):
            data = self.files.get(path)
            return (200, b"bad" if self.corrupt else data) if data is not None else (404, b"")
        if method == "GET":
            return (200, json.dumps({"id": "folder-id"}).encode()) if path in self.files or path.endswith("/") or \
                not path.endswith(".pdf") else (404, b"")
        if method == "PUT":
            self.files[path] = body
            return 201, b"{}"
        if method == "PATCH":
            return 200, b"{}"
        return 400, b""


class OneDriveTest(unittest.TestCase):
    def setUp(self):
        import os
        os.environ.update(MS_TENANT_ID="t", MS_CLIENT_ID="c", MS_CLIENT_SECRET="s")

    def test_put_uploads_and_verifies(self):
        g = FakeGraph()
        loc = OneDrive("drive1", http=g).put("Finance/Bills/2026/Rent/", "a b.pdf", b"%PDF")
        self.assertEqual(loc, "Finance/Bills/2026/Rent/a b.pdf")
        self.assertEqual(g.files["Finance/Bills/2026/Rent/a b.pdf"], b"%PDF")
        self.assertTrue(any(m == "PUT" and "conflictBehavior=fail" in u for m, u in g.calls))

    def test_put_refuses_to_overwrite(self):
        g = FakeGraph()
        g.files["F/a.pdf"] = b"old"
        with self.assertRaises(StorageError):
            OneDrive("drive1", http=g).put("F/", "a.pdf", b"new")
        self.assertEqual(g.files["F/a.pdf"], b"old")

    def test_bad_read_back_raises(self):
        with self.assertRaises(StorageError):
            OneDrive("drive1", http=FakeGraph(corrupt=True)).put("F/", "a.pdf", b"%PDF")


class AskRecon(unittest.TestCase):
    """The archivist asking the reconciliation agent, against a fake recon server."""

    def setUp(self):
        from archivist.mcp_client import McpClient
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        shutil.copy(HERE / "rules.csv", d / "rules.csv")
        (d / "vendors.csv").write_text("party,category,source\nHarbour Offices,Rent,setup\n")
        self.rules, self.index = Rules(d), Index(d / "i.sqlite")
        self.recon = McpClient([sys.executable, str(HERE / "tests" / "fake_recon.py")])
        base = {"status": "filed", "currency": "GBP", "summary": "", "location": "x"}
        for i, (t, party, day, amt, ref) in enumerate([
                ("invoice", "Relaywire", "2026-10-01", 480.0, "INV-2207"),
                ("credit_note", "Relaywire", "2026-11-09", 480.0, "CN-0118"),
                ("invoice", "Namefold", "2026-10-14", 126.0, "NF-0412"),
                ("invoice", "Fairway Accountants", "2026-09-30", 800.0, "FW-2026-097"),
                ("receipt", "Ridewell", "2026-11-25", 17.4, "RW-1")], 1):
            self.index.add({**base, "doc_id": f"D{i:04d}", "sha256": str(i), "doc_type": t, "party": party,
                            "document_date": day, "total_amount": amt, "reference": ref})

    def tearDown(self):
        self.recon.close()
        self.tmp.cleanup()

    def test_payments(self):
        from archivist.recon_link import check_payments
        got = {c.doc_id: (c.status, c.paid_by) for c in check_payments(self.index, self.recon, TODAY)}
        self.assertEqual(got["D0001"], ("paid twice", "B026, B027"))
        self.assertEqual(got["D0002"], ("refunded", "C007"))   # money in, for a credit note
        self.assertEqual(got["D0003"], ("paid", "B030"))
        self.assertEqual(got["D0004"][0], "unpaid")
        self.assertEqual(got["D0005"][0], "too new to check")  # dated after the bank feed ends
        self.assertEqual(self.index.get("D0001")["payment"], "paid twice")

    def test_learns_vendors_but_never_overwrites(self):
        from archivist.recon_link import learn_vendors
        msgs = learn_vendors(self.rules, self.recon)
        self.assertEqual(self.rules.category("Namefold"), "Software & apps")
        self.assertEqual(self.rules.category("Harbour Offices"), "Rent")  # kept, and flagged
        self.assertTrue(any("kept Harbour Offices" in m for m in msgs))
        self.assertIn("recon DR-1.2", (Path(self.tmp.name) / "vendors.csv").read_text())


class Mcp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.index = Index(Path(self.tmp.name) / "i.sqlite")
        self.index.add({"doc_id": "D0001", "sha256": "x", "source_name": "NF-0412.pdf", "status": "filed",
                        "doc_type": "invoice", "party": "Namefold", "document_date": "2026-10-14",
                        "currency": "GBP", "total_amount": 126.0, "reference": "NF-0412",
                        "summary": "Domains, quarterly", "location": "Finance/Bills/2026/Software & apps/x.pdf"})

    def tearDown(self):
        self.tmp.cleanup()

    def test_roundtrip_over_stdio(self):
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
                "name": "find_document", "arguments": {"amount": -126, "currency": "GBP", "around": "2026-10-16"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {
                "name": "find_document", "arguments": {"amount": 126, "around": "2026-06-01"}}},
        ]
        out = io.StringIO()
        serve(self.index, io.StringIO("\n".join(json.dumps(m) for m in msgs) + "\nnot json\n"), out)
        replies = [json.loads(l) for l in out.getvalue().splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, 2, 3, 4, None])  # no reply to the notification
        self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "archivist")
        self.assertIn("find_document", [t["name"] for t in replies[1]["result"]["tools"]])
        self.assertEqual(replies[2]["result"]["structuredContent"]["matches"][0]["reference"], "NF-0412")
        self.assertEqual(replies[3]["result"]["structuredContent"]["count"], 0)
        self.assertEqual(replies[4]["error"]["code"], -32700)

    def test_unknown_tool_and_method(self):
        r = handle(self.index, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "nope"}})
        self.assertTrue(r["result"]["isError"])
        r = handle(self.index, {"jsonrpc": "2.0", "id": 2, "method": "resources/list"})
        self.assertEqual(r["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
