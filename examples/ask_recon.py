"""The other direction: the archivist asks the reconciliation agent, over recon's MCP server.

    RECON_MCP="python3 ../recon-agent/recon_mcp.py" python3 examples/ask_recon.py [--write]

1. Files the mock inbox (recorded readings) with Namefold missing from vendors.csv, the way it
   was before anyone knew who the £126 "Transaction" was. Both Namefold invoices park.
2. learn-from-recon: the person told recon "It is Namefold, the domain registrar". The archivist
   reads recon's decision register, adds the vendor, and files the two parked invoices.
3. payments: for every bill, asks recon for the bank line that paid it.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from archivist.index import Index  # noqa: E402
from archivist.mcp_client import McpClient  # noqa: E402
from archivist.pipeline import Archivist  # noqa: E402
from archivist.providers import make_provider  # noqa: E402
from archivist.recon_link import check_payments, learn_vendors, payments_report  # noqa: E402
from archivist.rules import Rules  # noqa: E402
from archivist.sources import LocalInbox  # noqa: E402
from archivist.storage import LocalFolder  # noqa: E402

CONFIG = json.loads((HERE / "archivist.json").read_text())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="save examples/ask_recon.md")
    a = ap.parse_args()
    command = os.environ.get("RECON_MCP")
    if not command:
        sys.exit('Set RECON_MCP, e.g. RECON_MCP="python3 ../recon-agent/recon_mcp.py"')

    out = ["# The archivist asks the reconciliation agent", ""]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copy(HERE / "rules.csv", tmp / "rules.csv")
        vendors = (HERE / "vendors.csv").read_text().splitlines()
        (tmp / "vendors.csv").write_text("\n".join(v for v in vendors if not v.startswith("Namefold,")) + "\n")
        inbox = LocalInbox(HERE / "mock" / "inbox")
        arch = Archivist(make_provider("replay", CONFIG["org_name"], HERE / "eval" / "recordings"),
                         CONFIG["ladder"]["replay"], Rules(tmp), LocalFolder(tmp / "filed"),
                         Index(tmp / "index.sqlite"), today=date(2026, 12, 3), org=CONFIG["org_name"])
        parked = [o for o in arch.run(inbox) if o.status == "parked"]
        out += ["## 1. Filing, before anyone has named Namefold", ""]
        out += [f"- parked {o.doc_id} {o.source_name}: {o.why}" for o in parked]

        with McpClient(command) as recon:
            out += ["", f"Connected to {recon.info['serverInfo']['name']}.", "",
                    "## 2. What the person told recon, learned here", ""]
            out += [f"- {m}" for m in learn_vendors(arch.rules, recon)]
            out += [f"- filed {o.doc_id} -> `{o.location}`" for o in arch.refile_parked(inbox)]
            checks = check_payments(arch.index, recon, today=date(2026, 12, 3))
        out += ["", "## 3. " + payments_report(checks).split("\n", 2)[2].lstrip()]
    text = "\n".join(out) + "\n"
    print(text)
    if a.write:
        (HERE / "examples" / "ask_recon.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
