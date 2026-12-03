"""Who reads the document. One setting picks the provider; the reading ladder picks the models.

    anthropic     Claude API (pay per token). Needs ANTHROPIC_API_KEY and `pip install anthropic`.
    openrouter    Any model on OpenRouter. Needs OPENROUTER_API_KEY. Standard library only.
    claude-code   Claude Code in headless mode (`claude -p`), on your Claude plan. Needs the
                  `claude` command, signed in.
    replay        Recorded answers from eval/recordings/. No network, no cost. Used by the eval and CI.

Every provider returns the same Reading, so the rest of the system never knows which one ran.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .formats import extract_text, kind_of, media_type
from .schema import RECORD_SCHEMA, SYSTEM_PROMPT, USER_PROMPT

# US dollars per million tokens (input, output), Claude API list prices, November 2026.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def as_text(path: Path) -> str:
    """Office files go to the model as their text, labelled with what they were."""
    kind = {"word": "Word document", "excel": "Excel workbook", "powerpoint": "PowerPoint deck",
            "email": "email"}[kind_of(path)]
    note = ""
    if kind == "email":  # kept here, not in the system prompt, so other documents read exactly as before
        note = ("It may be a receipt or invoice sent as the email itself. The party is the business that sent it; "
                "the date is the one in the body (order or payment date), else the sent date. A marketing "
                "email is other.\n")
    return f"The text of {'an' if kind[0] in 'aeiou' else 'a'} {kind} named {path.name!r}:\n{note}\n{extract_text(path)}"


@dataclass
class Reading:
    record: dict | None
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    error: str = ""
    seconds: float = 0.0
    meta: dict = field(default_factory=dict)


def api_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    base = model.split("/")[-1].replace(".", "-")
    if base not in PRICES:
        return 0.0
    i, o = PRICES[base]
    return round((input_tokens * i + output_tokens * o) / 1e6, 6)


class Provider:
    name = "base"

    def __init__(self, org: str):
        self.system = SYSTEM_PROMPT.format(org=org)

    def read(self, pdf: Path, model: str) -> Reading:
        raise NotImplementedError


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, org: str):
        super().__init__(org)
        self._client = None

    @property
    def client(self):
        if self._client is None:  # imported on first read, so commands that never read don't need the SDK
            import anthropic

            self._client = anthropic.Anthropic()
        return self._client

    def read(self, pdf: Path, model: str) -> Reading:
        t0 = time.time()
        kind = kind_of(pdf)
        if kind in ("pdf", "image"):
            data = base64.standard_b64encode(pdf.read_bytes()).decode()
            block = {"type": "document" if kind == "pdf" else "image",
                     "source": {"type": "base64", "media_type": media_type(pdf), "data": data}}
        else:
            block = {"type": "document", "title": pdf.name,
                     "source": {"type": "text", "media_type": "text/plain", "data": as_text(pdf)}}
        try:
            resp = self.client.messages.create(
                model=model,
                max_tokens=4000,
                system=self.system,
                output_config={"format": {"type": "json_schema", "schema": RECORD_SCHEMA}},
                messages=[{"role": "user", "content": [
                    block,
                    {"type": "text", "text": USER_PROMPT},
                ]}],
            )
        except Exception as e:  # the ladder treats any failure as "escalate"
            return Reading(None, model, error=f"{type(e).__name__}: {e}", seconds=time.time() - t0)
        u = resp.usage
        if resp.stop_reason == "refusal":
            return Reading(None, model, u.input_tokens, u.output_tokens,
                           api_cost(model, u.input_tokens, u.output_tokens), "refused", time.time() - t0)
        text = next((b.text for b in resp.content if b.type == "text"), "")
        try:
            record = json.loads(text)
        except json.JSONDecodeError as e:
            return Reading(None, model, u.input_tokens, u.output_tokens,
                           api_cost(model, u.input_tokens, u.output_tokens), f"bad JSON: {e}", time.time() - t0)
        return Reading(record, model, u.input_tokens, u.output_tokens,
                       api_cost(model, u.input_tokens, u.output_tokens), seconds=time.time() - t0)


class OpenRouterProvider(Provider):
    """OpenRouter's chat completions endpoint: a PDF as a file part, a photo as an image, office files as text."""

    name = "openrouter"
    URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, org: str):
        super().__init__(org)
        self.key = os.environ.get("OPENROUTER_API_KEY", "")
        if not self.key:
            raise RuntimeError("Set OPENROUTER_API_KEY to use the openrouter provider")

    def read(self, pdf: Path, model: str) -> Reading:
        t0 = time.time()
        kind = kind_of(pdf)
        data = base64.b64encode(pdf.read_bytes()).decode()
        if kind == "pdf":
            part = {"type": "file", "file": {"filename": pdf.name, "file_data": f"data:application/pdf;base64,{data}"}}
        elif kind == "image":
            part = {"type": "image_url", "image_url": {"url": f"data:{media_type(pdf)};base64,{data}"}}
        else:
            part = {"type": "text", "text": as_text(pdf)}
        body = {
            "model": model,
            "max_tokens": 4000,  # same cap as the API provider; also keeps OpenRouter's up-front credit hold small
            "messages": [
                {"role": "system", "content": self.system},
                {"role": "user", "content": [
                    part,
                    {"type": "text", "text": USER_PROMPT},
                ]},
            ],
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "record", "strict": True, "schema": RECORD_SCHEMA}},
            "usage": {"include": True},
        }
        req = urllib.request.Request(self.URL, data=json.dumps(body).encode(), method="POST", headers={
            "Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
            "X-Title": "archivist"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                out = json.loads(r.read())
            text = out["choices"][0]["message"]["content"]
            usage = out.get("usage", {})
            record = json.loads(text)
        except Exception as e:
            detail = e.read().decode(errors="replace")[:300] if hasattr(e, "read") else ""
            return Reading(None, model, error=f"{type(e).__name__}: {e} {detail}".strip(), seconds=time.time() - t0)
        it, ot = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        cost = usage.get("cost") or api_cost(model, it, ot)
        return Reading(record, model, it, ot, float(cost), seconds=time.time() - t0)


class ClaudeCodeProvider(Provider):
    """Claude Code in headless mode: runs on a Claude plan instead of an API key.

    Claude Code opens the PDF or photo with its own Read tool (office files: their text) and must answer in the record's JSON
    schema. Token counts include Claude Code's own overhead, so they run higher than the
    API's for the same document; cost_usd is what Claude Code reports (API-equivalent).
    """

    name = "claude-code"

    def __init__(self, org: str):
        super().__init__(org)
        self.bin = shutil.which("claude")
        if not self.bin:
            raise RuntimeError("The `claude` command is not installed or not on PATH")

    def read(self, pdf: Path, model: str) -> Reading:
        t0 = time.time()
        with tempfile.TemporaryDirectory() as tmp:
            if kind_of(pdf) in ("pdf", "image"):
                name = "document" + pdf.suffix.lower()
                shutil.copy(pdf, Path(tmp) / name)
            else:
                name = "document.txt"
                (Path(tmp) / name).write_text(as_text(pdf), encoding="utf-8")
            cmd = [self.bin, "-p", f"Read ./{name}, then fill in the record. " + USER_PROMPT,
                   "--model", model, "--system-prompt", self.system,
                   "--tools", "Read", "--allowedTools", "Read",
                   "--json-schema", json.dumps(RECORD_SCHEMA), "--output-format", "json",
                   "--no-session-persistence", "--strict-mcp-config", "--max-turns", "4"]
            try:
                p = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, timeout=600)
                out = json.loads(p.stdout)
            except Exception as e:
                return Reading(None, model, error=f"{type(e).__name__}: {e}", seconds=time.time() - t0)
        usage = out.get("usage", {})
        it = usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0) + usage.get(
            "cache_creation_input_tokens", 0)
        ot = usage.get("output_tokens", 0)
        record = out.get("structured_output")
        if record is None:
            try:
                record = json.loads(out.get("result", ""))
            except (json.JSONDecodeError, TypeError):
                return Reading(None, model, it, ot, float(out.get("total_cost_usd", 0)),
                               f"no structured output: {str(out.get('result', ''))[:200]}", time.time() - t0)
        return Reading(record, model, it, ot, float(out.get("total_cost_usd", 0)), seconds=time.time() - t0,
                       meta={"api_equivalent": True})


class ReplayProvider(Provider):
    """Answers recorded earlier, keyed by the PDF's SHA-256. Deterministic and free."""

    name = "replay"

    def __init__(self, org: str, folder: Path):
        super().__init__(org)
        self.folder = Path(folder)
        self.cache: dict[str, dict] = {}

    def _load(self, model: str) -> dict:
        if model not in self.cache:
            path = self.folder / f"{model.replace('/', '__')}.jsonl"
            rows = {}
            if path.exists():
                for line in path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        row = json.loads(line)
                        rows[row["sha256"]] = row
            self.cache[model] = rows
        return self.cache[model]

    def read(self, pdf: Path, model: str) -> Reading:
        row = self._load(model).get(sha256(pdf.read_bytes()))
        if row is None:
            return Reading(None, model, error="no recording for this document and model")
        return Reading(row["record"], model, row["input_tokens"], row["output_tokens"], row["cost_usd"],
                       row.get("error", ""), row.get("seconds", 0.0), meta=row.get("meta", {}))


def append_recording(folder: Path, pdf: Path, reading: Reading) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{reading.model.replace('/', '__')}.jsonl"
    row = {"sha256": sha256(pdf.read_bytes()), "file": pdf.name, "record": reading.record,
           "input_tokens": reading.input_tokens, "output_tokens": reading.output_tokens,
           "cost_usd": reading.cost_usd, "error": reading.error, "seconds": round(reading.seconds, 2),
           "meta": reading.meta}
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")


def make_provider(name: str, org: str, recordings: Path | None = None) -> Provider:
    if name == "anthropic":
        return AnthropicProvider(org)
    if name == "openrouter":
        return OpenRouterProvider(org)
    if name == "claude-code":
        return ClaudeCodeProvider(org)
    if name == "replay":
        return ReplayProvider(org, recordings or Path("eval/recordings"))
    raise ValueError(f"unknown provider {name!r}: use anthropic, openrouter, claude-code or replay")
