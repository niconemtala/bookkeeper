"""The reconciliation agent's parked bank lines, answered from the filing index over MCP.

    python3 examples/recon_questions.py            print the answers
    python3 examples/recon_questions.py --write    also save examples/recon_answers.md

Files the mock inbox from recorded readings (free, offline), starts `archivist.py serve-mcp`
as a separate process, and talks to it the way any MCP client would: initialize, list the
tools, then one find_document call per bank line, with the amount, currency and bank date.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from archivist.index import Index  # noqa: E402
from archivist.pipeline import Archivist  # noqa: E402
from archivist.providers import make_provider  # noqa: E402
from archivist.rules import Rules  # noqa: E402
from archivist.sources import LocalInbox  # noqa: E402
from archivist.storage import LocalFolder  # noqa: E402

CONFIG = json.loads((HERE / "archivist.json").read_text())
DAYS = 30  # look a month either side of the bank date


class McpClient:
    """A minimal stdio MCP client: one JSON-RPC message per line."""

    def __init__(self, cmd: list[str]):
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.next_id = 0

    def request(self, method: str, params: dict | None = None) -> dict:
        self.next_id += 1
        msg = {"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params or {}}
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        reply = json.loads(self.proc.stdout.readline())
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply["result"]

    def notify(self, method: str) -> None:
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}) + "\n")
        self.proc.stdin.flush()

    def close(self) -> None:
        self.proc.stdin.close()
        self.proc.wait(timeout=5)


def answer(matches: list[dict]) -> str:
    if not matches:
        return "No paperwork filed for this amount within a month of the bank date."
    parts = []
    for m in matches:
        kind = m["doc_type"].replace("_", " ")
        parts.append(f"{kind.capitalize()} {m['reference']} from {m['party']}, dated {m['document_date']}: "
                     f"{m['summary'].rstrip('.')}. Filed at `{m['location']}`.")
    return "<br>".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # 1. File the mock inbox into a fresh store and index.
        index_path = tmp / "index.sqlite"
        arch = Archivist(make_provider("replay", CONFIG["org_name"], HERE / "eval" / "recordings"),
                         CONFIG["ladder"]["replay"], Rules(HERE), LocalFolder(tmp / "filed"), Index(index_path),
                         org=CONFIG["org_name"])
        arch.run(LocalInbox(HERE / "mock" / "inbox"))
        cfg = {**CONFIG, "index": str(index_path)}
        (tmp / "archivist.json").write_text(json.dumps(cfg))

        # 2. Start the MCP server as its own process and ask it about each parked line.
        client = McpClient([sys.executable, str(HERE / "archivist.py"), "--config", str(tmp / "archivist.json"),
                            "serve-mcp"])
        info = client.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                             "clientInfo": {"name": "recon-example", "version": "1"}})
        client.notify("notifications/initialized")
        tools = [t["name"] for t in client.request("tools/list")["tools"]]
        print(f"Connected to {info['serverInfo']['name']} {info['serverInfo']['version']}, tools: {', '.join(tools)}\n")

        rows = []
        with open(HERE / "mock" / "recon_parked_lines.csv", newline="", encoding="utf-8") as f:
            for line in csv.DictReader(f):
                args = {"amount": abs(float(line["amount"])), "currency": line["currency"],
                        "around": line["bank_date"], "days": DAYS}
                res = client.request("tools/call", {"name": "find_document", "arguments": args})
                matches = res["structuredContent"]["matches"]
                rows.append((line, args, matches))
        client.close()

    out = ["# Recon's parked lines, answered by the archivist", "",
           "Each row is a bank line the reconciliation agent parked with a question. The archivist was asked "
           f"`find_document(amount, currency, around=bank date, days={DAYS})` over MCP.", "",
           "| Line | Bank line | Recon asked | The archivist found |", "|---|---|---|---|"]
    for line, _, matches in rows:
        bank = f"{line['bank_date']} {line['description']} {line['memo']} {line['currency']} {line['amount']}"
        out.append(f"| {line['line']} | {' '.join(bank.split())} | {line['recon_question']} | {answer(matches)} |")
    found = sum(bool(m) for _, _, m in rows)
    missing = [line["line"] for line, _, m in rows if not m]
    out += ["", f"{found} of {len(rows)} lines have paperwork behind them. "
            f"No paperwork for {', '.join(missing)}: the archivist says so rather than guessing."]
    text = "\n".join(out) + "\n"
    print(text)
    if a.write:
        (HERE / "examples" / "recon_answers.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
