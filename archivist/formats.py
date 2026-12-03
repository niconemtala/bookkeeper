"""Which files the archivist can read, and how their text is pulled out for the checks.

    pdf          the PDF's text layer (empty for scans)
    image        JPG, PNG, WebP, GIF: no text layer, read like a scan
    word         .docx: paragraphs and tables
    excel        .xlsx: every sheet, row by row, dates shown as dates
    powerpoint   .pptx: every slide, then the speaker notes
    email        .eml: a receipt that lives in the email body (the Apps Script saves these
                 when a receipt email has no attachment): headers, then the body as text

Office files are zip archives of XML, so the standard library reads them. Anything else
(.doc, .xls, .heic, .zip, ...) is not dropped: the pipeline parks it for a person.
"""
from __future__ import annotations

import email
import email.policy
import html
import re
import zipfile
from html.parser import HTMLParser
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

from .pdftext import extract_text as pdf_text

KINDS = {
    ".pdf": "pdf",
    ".jpg": "image", ".jpeg": "image", ".png": "image", ".webp": "image", ".gif": "image",
    ".docx": "word", ".xlsx": "excel", ".pptx": "powerpoint", ".eml": "email",
}
MEDIA_TYPES = {
    ".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".gif": "image/gif",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".eml": "message/rfc822",
}
# Files that are never business documents: email signature logos, calendar invites and the like.
IGNORE = {".ics", ".vcf", ".p7s", ".asc", ".sig"}

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def kind_of(path: Path) -> str | None:
    return KINDS.get(Path(path).suffix.lower())


def media_type(path: Path) -> str:
    return MEDIA_TYPES.get(Path(path).suffix.lower(), "application/octet-stream")


def extract_text(path: Path) -> str:
    """The document's text, for the grounding checks. "" means nothing to check against."""
    kind = kind_of(path)
    if kind == "pdf":
        return pdf_text(path)
    try:
        if kind == "word":
            return docx_text(path)
        if kind == "excel":
            return xlsx_text(path)
        if kind == "powerpoint":
            return pptx_text(path)
        if kind == "email":
            return eml_text(path)
    except (zipfile.BadZipFile, KeyError, ET.ParseError, UnicodeDecodeError):
        return ""
    return ""


# --- Word -------------------------------------------------------------------------
def _para(p) -> str:
    parts = []
    for el in p.iter():
        if el.tag == W + "t" and el.text:
            parts.append(el.text)
        elif el.tag in (W + "tab",):
            parts.append("\t")
        elif el.tag in (W + "br", W + "cr"):
            parts.append("\n")
    return "".join(parts)


def _word_body(root) -> list[str]:
    lines = []
    body = root.find(W + "body")
    for el in body if body is not None else root:
        if el.tag == W + "p":
            lines.append(_para(el))
        elif el.tag == W + "tbl":
            for tr in el.iter(W + "tr"):
                cells = [" ".join(_para(p) for p in tc.iter(W + "p")).strip() for tc in tr.findall(W + "tc")]
                lines.append(" | ".join(cells))
    return lines


def docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        lines = []
        for name in sorted(n for n in z.namelist() if re.fullmatch(r"word/header\d*\.xml", n)):
            lines += [_para(p) for p in ET.fromstring(z.read(name)).iter(W + "p")]
        lines += _word_body(ET.fromstring(z.read("word/document.xml")))
        for name in sorted(n for n in z.namelist() if re.fullmatch(r"word/footer\d*\.xml", n)):
            lines += [_para(p) for p in ET.fromstring(z.read(name)).iter(W + "p")]
    return "\n".join(lines)


# --- Excel ------------------------------------------------------------------------
_DATE_IDS = set(range(14, 23)) | {45, 46, 47}


def _rels(z: zipfile.ZipFile, name: str) -> dict[str, str]:
    if name not in z.namelist():
        return {}
    return {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read(name)).iter(PKG + "Relationship")}


def _date_styles(z: zipfile.ZipFile) -> set[int]:
    """Indexes of cell styles that show a number as a date."""
    if "xl/styles.xml" not in z.namelist():
        return set()
    root = ET.fromstring(z.read("xl/styles.xml"))
    custom = {int(f.get("numFmtId")) for f in root.iter(S + "numFmt")
              if re.search(r"[dy]", re.sub(r'"[^"]*"|\[[^]]*]', "", f.get("formatCode", "")), re.I)}
    xfs = root.find(S + "cellXfs")
    return {i for i, xf in enumerate(xfs if xfs is not None else [])
            if int(xf.get("numFmtId", 0)) in _DATE_IDS | custom}


def _number(v: str, is_date: bool) -> str:
    x = float(v)
    if is_date:
        return str(date(1899, 12, 30) + timedelta(days=int(x)))
    if abs(x * 100 - round(x * 100)) < 1e-6:  # money-like: show it the way it prints
        return f"{x:,.2f}"
    return repr(x)


def xlsx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(S + "si"):
                shared.append("".join(t.text or "" for t in si.iter(S + "t")))
        dates = _date_styles(z)
        rels = _rels(z, "xl/_rels/workbook.xml.rels")
        out = []
        for sheet in ET.fromstring(z.read("xl/workbook.xml")).iter(S + "sheet"):
            target = rels[sheet.get(R + "id")].lstrip("/")
            target = target if target.startswith("xl/") else "xl/" + target
            out.append(f"[Sheet: {sheet.get('name')}]")
            for row in ET.fromstring(z.read(target)).iter(S + "row"):
                cells = []
                for c in row.findall(S + "c"):
                    t, v = c.get("t"), c.find(S + "v")
                    if t == "s" and v is not None:
                        cells.append(shared[int(v.text)])
                    elif t == "inlineStr":
                        cells.append("".join(x.text or "" for x in c.iter(S + "t")))
                    elif t in ("str", "e") and v is not None:
                        cells.append(v.text or "")
                    elif t == "b" and v is not None:
                        cells.append("TRUE" if v.text == "1" else "FALSE")
                    elif v is not None and v.text:
                        cells.append(_number(v.text, int(c.get("s", 0)) in dates))
                if any(cells):
                    out.append("\t".join(cells))
    return "\n".join(out)


# --- PowerPoint -------------------------------------------------------------------
def pptx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        num = lambda n: int(re.search(r"(\d+)\.xml$", n).group(1))  # noqa: E731
        slides = sorted((n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)), key=num)
        notes = {num(n): n for n in names if re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", n)}
        out = []
        for name in slides:
            out.append(f"[Slide {num(name)}]")
            for p in ET.fromstring(z.read(name)).iter(A + "p"):
                text = "".join(t.text or "" for t in p.iter(A + "t"))
                if text.strip():
                    out.append(text)
            if num(name) in notes:
                note = [("".join(t.text or "" for t in p.iter(A + "t")))
                        for p in ET.fromstring(z.read(notes[num(name)])).iter(A + "p")]
                note = [n for n in note if n.strip()]
                if note:
                    out.append("Notes: " + " ".join(note))
    return "\n".join(out)


# --- Email ------------------------------------------------------------------------
class _HtmlText(HTMLParser):
    """HTML to text that keeps a table row on one line, so a label stays next to its amount."""

    BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table", "section"}
    SKIP = {"style", "script", "head", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in self.BLOCK:
            self.out.append("\n")
        elif tag in ("td", "th"):
            self.out.append("   ")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)

    def text(self) -> str:
        lines = (re.sub(r"[ \t\xa0]+", " ", line).strip() for line in "".join(self.out).splitlines())
        return "\n".join(line for line in lines if line)


def html_text(markup: str) -> str:
    p = _HtmlText()
    p.feed(markup)
    return html.unescape(p.text())


def eml_text(path: Path) -> str:
    msg = email.message_from_bytes(Path(path).read_bytes(), policy=email.policy.default)
    head = [f"{h}: {msg[h]}" for h in ("From", "To", "Date", "Subject") if msg[h]]
    body = msg.get_body(preferencelist=("html", "plain"))
    text = ""
    if body is not None:
        content = body.get_content()
        text = html_text(content) if body.get_content_type() == "text/html" else content.strip()
    return "\n".join(head) + "\n\n" + text
