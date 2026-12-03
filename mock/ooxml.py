"""Small Word, Excel and PowerPoint writers for the mock inbox. Standard library only.

They write just enough Office Open XML for Office to open the files, with fixed zip
timestamps so the same bytes come out every time (the recorded readings are keyed by hash).
"""
from __future__ import annotations

import zipfile
from xml.sax.saxutils import escape

FIXED = (2026, 11, 1, 0, 0, 0)
CT = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS_S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
OFFDOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"


def _zip(path, files: dict[str, str]):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            info = zipfile.ZipInfo(name, FIXED)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, text.encode("utf-8"))


def _rels(*rels):
    body = "".join(f'<Relationship Id="{i}" Type="{t}" Target="{tg}"/>' for i, t, tg in rels)
    return f'{CT}<Relationships xmlns="{NS_PKG}">{body}</Relationships>'


def _types(defaults, overrides):
    d = "".join(f'<Default Extension="{e}" ContentType="{c}"/>' for e, c in defaults)
    o = "".join(f'<Override PartName="{p}" ContentType="{c}"/>' for p, c in overrides)
    return f'{CT}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{d}{o}</Types>'


BASE = [("rels", "application/vnd.openxmlformats-package.relationships+xml"), ("xml", "application/xml")]


# --- Word ---------------------------------------------------------------------------
def docx(path, blocks):
    """blocks: a str (paragraph), ("b", str) (bold paragraph), or ("table", [[cell, ...], ...])."""
    def para(text, bold=False):
        rpr = "<w:rPr><w:b/></w:rPr>" if bold else ""
        return f'<w:p><w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'

    body = []
    for b in blocks:
        if isinstance(b, str):
            body.append(para(b))
        elif b[0] == "b":
            body.append(para(b[1], True))
        elif b[0] == "table":
            rows = "".join("<w:tr>" + "".join(f"<w:tc><w:tcPr><w:tcW w:w=\"3000\" w:type=\"dxa\"/></w:tcPr>{para(c)}</w:tc>"
                                              for c in row) + "</w:tr>" for row in b[1])
            body.append(f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/></w:tblPr>{rows}</w:tbl>')
    doc = f'{CT}<w:document xmlns:w="{NS_W}"><w:body>{"".join(body)}<w:sectPr/></w:body></w:document>'
    _zip(path, {
        "[Content_Types].xml": _types(BASE, [("/word/document.xml",
              "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml")]),
        "_rels/.rels": _rels(("rId1", OFFDOC, "word/document.xml")),
        "word/document.xml": doc,
    })


# --- Excel --------------------------------------------------------------------------
def _col(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def xlsx(path, sheets):
    """sheets: [(name, rows)]. A cell is a str, a number, ("date", serial), ("sum", value, formula), or None."""
    files = {}
    sheet_xml = []
    for n, (name, rows) in enumerate(sheets, 1):
        out = []
        for r, row in enumerate(rows, 1):
            cells = []
            for c, v in enumerate(row):
                ref = f"{_col(c)}{r}"
                if v is None:
                    continue
                if isinstance(v, str):
                    cells.append(f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(v)}</t></is></c>')
                elif isinstance(v, tuple) and v[0] == "date":
                    cells.append(f'<c r="{ref}" s="1"><v>{v[1]}</v></c>')
                elif isinstance(v, tuple) and v[0] == "sum":
                    cells.append(f'<c r="{ref}" s="2"><f>{v[2]}</f><v>{v[1]}</v></c>')
                else:
                    cells.append(f'<c r="{ref}" s="2"><v>{v}</v></c>')
            out.append(f'<row r="{r}">{"".join(cells)}</row>')
        files[f"xl/worksheets/sheet{n}.xml"] = (f'{CT}<worksheet xmlns="{NS_S}"><sheetData>{"".join(out)}'
                                                f'</sheetData></worksheet>')
        sheet_xml.append((n, name))
    files["xl/workbook.xml"] = (f'{CT}<workbook xmlns="{NS_S}" xmlns:r="{NS_R}"><sheets>' + "".join(
        f'<sheet name="{escape(name)}" sheetId="{n}" r:id="rId{n}"/>' for n, name in sheet_xml) + "</sheets></workbook>")
    ws = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
    st = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles"
    files["xl/_rels/workbook.xml.rels"] = _rels(*[(f"rId{n}", ws, f"worksheets/sheet{n}.xml") for n, _ in sheet_xml],
                                                (f"rId{len(sheet_xml) + 1}", st, "styles.xml"))
    # style 1: dd/mm/yyyy date; style 2: #,##0.00
    files["xl/styles.xml"] = (
        f'{CT}<styleSheet xmlns="{NS_S}"><numFmts count="1"><numFmt numFmtId="164" formatCode="dd/mm/yyyy"/></numFmts>'
        '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
        '<xf numFmtId="4" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>'
        '</styleSheet>')
    ov = [("/xl/workbook.xml", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"),
          ("/xl/styles.xml", "application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml")]
    ov += [(f"/xl/worksheets/sheet{n}.xml", "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml")
           for n, _ in sheet_xml]
    files = {"[Content_Types].xml": _types(BASE, ov), "_rels/.rels": _rels(("rId1", OFFDOC, "xl/workbook.xml")),
             **files}
    _zip(path, files)


# --- PowerPoint ---------------------------------------------------------------------
_THEME = (f'{CT}<a:theme xmlns:a="{NS_A}" name="Plain"><a:themeElements>'
          '<a:clrScheme name="Plain"><a:dk1><a:srgbClr val="000000"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
          '<a:dk2><a:srgbClr val="1F1F1F"/></a:dk2><a:lt2><a:srgbClr val="EEEEEE"/></a:lt2>'
          + "".join(f'<a:accent{i}><a:srgbClr val="002FA7"/></a:accent{i}>' for i in range(1, 7)) +
          '<a:hlink><a:srgbClr val="002FA7"/></a:hlink><a:folHlink><a:srgbClr val="002FA7"/></a:folHlink></a:clrScheme>'
          '<a:fontScheme name="Plain"><a:majorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/>'
          '</a:majorFont><a:minorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont>'
          '</a:fontScheme><a:fmtScheme name="Plain"><a:fillStyleLst>' + '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' * 3 +
          '</a:fillStyleLst><a:lnStyleLst>' + '<a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>' * 3 +
          '</a:lnStyleLst><a:effectStyleLst>' + '<a:effectStyle><a:effectLst/></a:effectStyle>' * 3 +
          '</a:effectStyleLst><a:bgFillStyleLst>' + '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' * 3 +
          '</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')
_TREE = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
         '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/>'
         '</a:xfrm></p:grpSpPr>')


def _textbox(i, lines, y, size):
    paras = "".join(f'<a:p><a:r><a:rPr lang="en-GB" sz="{size}"/><a:t>{escape(t)}</a:t></a:r></a:p>' for t in lines)
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="Text {i}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="457200" y="{y}"/><a:ext cx="8229600" cy="1000000"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{paras}</p:txBody></p:sp>')


def pptx(path, slides):
    """slides: [(title, [lines])]."""
    R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
    hdr = f'xmlns:a="{NS_A}" xmlns:r="{NS_R}" xmlns:p="{NS_P}"'
    files = {
        "ppt/theme/theme1.xml": _THEME,
        "ppt/slideMasters/slideMaster1.xml": (
            f'{CT}<p:sldMaster {hdr}><p:cSld><p:spTree>{_TREE}</p:spTree></p:cSld>'
            '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" '
            'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
            '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>'),
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": _rels(("rId1", R + "slideLayout", "../slideLayouts/slideLayout1.xml"),
                                                              ("rId2", R + "theme", "../theme/theme1.xml")),
        "ppt/slideLayouts/slideLayout1.xml": (f'{CT}<p:sldLayout {hdr} type="blank"><p:cSld name="Blank"><p:spTree>{_TREE}'
                                              '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'),
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": _rels(("rId1", R + "slideMaster", "../slideMasters/slideMaster1.xml")),
    }
    for n, (title, lines) in enumerate(slides, 1):
        tree = _TREE + _textbox(2, [title], 300000, 3200) + _textbox(3, lines, 1400000, 1800)
        files[f"ppt/slides/slide{n}.xml"] = (f'{CT}<p:sld {hdr}><p:cSld><p:spTree>{tree}</p:spTree></p:cSld>'
                                             '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')
        files[f"ppt/slides/_rels/slide{n}.xml.rels"] = _rels(("rId1", R + "slideLayout", "../slideLayouts/slideLayout1.xml"))
    ids = "".join(f'<p:sldId id="{255 + n}" r:id="rId{n + 1}"/>' for n in range(1, len(slides) + 1))
    files["ppt/presentation.xml"] = (
        f'{CT}<p:presentation {hdr}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'<p:sldIdLst>{ids}</p:sldIdLst><p:sldSz cx="9144000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/>'
        '</p:presentation>')
    files["ppt/_rels/presentation.xml.rels"] = _rels(
        ("rId1", R + "slideMaster", "slideMasters/slideMaster1.xml"),
        *[(f"rId{n + 1}", R + "slide", f"slides/slide{n}.xml") for n in range(1, len(slides) + 1)],
        (f"rId{len(slides) + 2}", R + "theme", "theme/theme1.xml"))
    pml = "application/vnd.openxmlformats-officedocument.presentationml."
    ov = [("/ppt/presentation.xml", pml + "presentation.main+xml"),
          ("/ppt/slideMasters/slideMaster1.xml", pml + "slideMaster+xml"),
          ("/ppt/slideLayouts/slideLayout1.xml", pml + "slideLayout+xml"),
          ("/ppt/theme/theme1.xml", "application/vnd.openxmlformats-officedocument.theme+xml")]
    ov += [(f"/ppt/slides/slide{n}.xml", pml + "slide+xml") for n in range(1, len(slides) + 1)]
    _zip(path, {"[Content_Types].xml": _types(BASE, ov), "_rels/.rels": _rels(("rId1", OFFDOC, "ppt/presentation.xml")),
                **files})
