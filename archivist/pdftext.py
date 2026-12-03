"""Pull the text layer out of a PDF, so code can check what the model read.

Tries `pdftotext` (poppler) when it is installed, else a small built-in reader that
handles simple text PDFs (Tj/TJ operators, Flate or plain streams). A scanned PDF
has no text layer: this returns "" and the grounding checks are skipped for it.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import zlib
from pathlib import Path

_STREAM = re.compile(rb"<<((?:(?!<<).)*?)>>\s*stream\r?\n", re.S)
_LEN = re.compile(rb"/Length\s+(\d+)(?!\s+\d+\s+R)")
_TJ = re.compile(rb"\((?:\\.|[^\\)])*\)\s*Tj|\[(?:.*?)\]\s*TJ|\bT\*|\bET\b", re.S)
_STR = re.compile(rb"\((?:\\.|[^\\)])*\)")


def _unescape(raw: bytes) -> str:
    out = bytearray()
    i = 0
    while i < len(raw):
        c = raw[i]
        if c == 0x5C and i + 1 < len(raw):  # backslash
            n = raw[i + 1]
            out += {0x6E: b"\n", 0x72: b"\r", 0x74: b"\t", 0x28: b"(", 0x29: b")", 0x5C: b"\\"}.get(n, bytes([n]))
            i += 2
        else:
            out.append(c)
            i += 1
    return out.decode("cp1252", "replace")


def _builtin(data: bytes) -> str:
    lines = []
    for m in _STREAM.finditer(data):
        head, start = m.group(1), m.end()
        n = _LEN.search(head)
        if n:
            body = data[start:start + int(n.group(1))]
        else:
            end = data.find(b"endstream", start)
            body = data[start:end].rstrip(b"\r\n")
        if b"FlateDecode" in head:
            try:
                body = zlib.decompress(body)
            except zlib.error:
                continue
        elif b"/Filter" in head:
            continue
        line = []
        for m in _TJ.finditer(body):
            tok = m.group(0)
            if tok.endswith(b"ET") or tok == b"T*":
                if line:
                    lines.append("".join(line))
                    line = []
                continue
            for s in _STR.findall(tok):
                line.append(_unescape(s[1:-1]))
        if line:
            lines.append("".join(line))
    return "\n".join(lines)


def extract_text(path: str | Path) -> str:
    path = Path(path)
    if shutil.which("pdftotext"):
        try:
            return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True,
                                  timeout=60, check=True).stdout.decode("utf-8", "replace")
        except (subprocess.SubprocessError, OSError):
            pass
    return _builtin(path.read_bytes())
