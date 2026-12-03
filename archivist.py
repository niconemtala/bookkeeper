"""Archivist: files every PDF that lands in the inbox, and answers questions about them.

    python3 archivist.py run                      file everything new in the inbox
    python3 archivist.py run --provider replay    the same, from recorded readings (free, offline)
    python3 archivist.py status                   what is filed, parked and skipped
    python3 archivist.py find --amount 126 --around 2026-10-16
    python3 archivist.py correct D0031 --category "Print & stationery"
    python3 archivist.py serve-mcp                MCP server for other agents (stdio)
    python3 archivist.py payments                 ask the reconciliation agent what has been paid
    python3 archivist.py learn-from-recon         vendors you named to recon, learned here too
    python3 archivist.py sync-index pull|push     keep the index next to the files (for GitHub Actions)

Settings live in archivist.json. ARCHIVIST_PROVIDER overrides the provider.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from archivist.index import Index  # noqa: E402
from archivist.mcp_client import McpClient  # noqa: E402
from archivist.mcp_server import serve  # noqa: E402
from archivist.recon_link import check_payments, learn_vendors, payments_report  # noqa: E402
from archivist.pipeline import Archivist, summary_line, write_report  # noqa: E402
from archivist.providers import make_provider  # noqa: E402
from archivist.rules import Rules  # noqa: E402
from archivist.sources import make_source  # noqa: E402
from archivist.storage import make_storage  # noqa: E402


def load_config(path: Path) -> dict:
    cfg = json.loads(path.read_text())
    cfg["provider"] = os.environ.get("ARCHIVIST_PROVIDER", cfg["provider"])
    cfg["storage"], cfg["source"] = dict(cfg["storage"]), dict(cfg["source"])
    for c, key in ((cfg["storage"], "root"), (cfg["source"], "folder")):  # local paths: relative to this folder
        if c.get(key):
            c[key] = str(HERE / c[key])
    return cfg


def build(cfg: dict, provider_name: str | None = None) -> tuple[Archivist, object]:
    name = provider_name or cfg["provider"]
    provider = make_provider(name, cfg["org_name"], HERE / "eval" / "recordings")
    storage, source = cfg["storage"], cfg["source"]
    arch = Archivist(provider, cfg["ladder"][name], Rules(HERE / cfg.get("rules_folder", ".")),
                     make_storage(storage), Index(HERE / cfg["index"]), org=cfg["org_name"])
    return arch, make_source(source)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(HERE / "archivist.json"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="file everything new in the inbox")
    r.add_argument("--provider")
    sub.add_parser("status")
    f = sub.add_parser("find")
    for k in ("currency", "around", "party", "reference", "text", "date_from", "date_to"):
        f.add_argument(f"--{k}")
    f.add_argument("--amount", type=float)
    c = sub.add_parser("correct", help="teach a rule from a correction and refile")
    c.add_argument("doc_id")
    c.add_argument("--category", help="bills category for this document's party")
    c.add_argument("--folder", help="folder template for this party and document type")
    sub.add_parser("serve-mcp")
    sub.add_parser("payments", help="ask the reconciliation agent which bills have been paid")
    sub.add_parser("learn-from-recon", help="add vendors the person named to the reconciliation agent")
    sy = sub.add_parser("sync-index", help="pull the index from storage before a run, push it back after")
    sy.add_argument("direction", choices=["pull", "push"])
    a = ap.parse_args(argv)
    cfg = load_config(Path(a.config))

    if a.cmd == "sync-index":
        storage, local = make_storage(cfg["storage"]), HERE / cfg["index"]
        remote = cfg.get("index_remote", "Archivist/index.sqlite")
        if a.direction == "pull":
            data = storage.get_state(remote)
            if data is None:
                print(f"no index at {remote} yet; starting a new one")
            else:
                local.parent.mkdir(parents=True, exist_ok=True)
                local.write_bytes(data)
                print(f"pulled {remote} ({len(data):,} bytes)")
        else:
            storage.put_state(remote, local.read_bytes())
            print(f"pushed {remote}")
        return
    if a.cmd in ("payments", "learn-from-recon"):
        command = os.environ.get("RECON_MCP") or cfg.get("recon_mcp")
        if not command:
            sys.exit("Set RECON_MCP to the command that starts recon's MCP server, "
                     "e.g. RECON_MCP=\"python3 ../recon-agent/recon_mcp.py\"")
        with McpClient(command) as recon:
            if a.cmd == "payments":
                checks = check_payments(Index(HERE / cfg["index"]), recon)
                text = payments_report(checks)
                path = HERE / "reports" / f"payments-{datetime.now():%Y%m%d-%H%M%S}.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
                print(text.split("\n")[2])
                for c in checks:
                    if c.status in ("unpaid", "paid twice", "no bank line"):
                        print(f"  needs you: {c.label}: {c.status}. {c.note}")
                print(f"Report: {path.relative_to(HERE)}")
            else:
                arch, source = build(cfg, "replay")
                for msg in learn_vendors(arch.rules, recon) or ["nothing new to learn"]:
                    print(msg)
                for o in arch.refile_parked(source):
                    print(f"filed {o.doc_id} -> {o.location}")
        return
    if a.cmd == "serve-mcp":
        serve(Index(HERE / cfg["index"]))
        return
    if a.cmd in ("status", "find"):
        index = Index(HERE / cfg["index"])
        if a.cmd == "find":
            args = {k: getattr(a, k) for k in ("amount", "currency", "around", "party", "reference", "text",
                                                "date_from", "date_to") if getattr(a, k) is not None}
            for row in index.find(**args):
                print(f"{row['doc_id']}  {row['document_date']}  {row['party']}  {row['currency']} "
                      f"{row['total_amount']}  {row['reference']}  ->  {row['location']}")
            return
        for status in ("filed", "parked", "duplicate", "skipped"):
            rows = index.all(status)
            print(f"\n{status} ({len(rows)})")
            for row in rows:
                print(f"  {row['doc_id']}  {row['source_name']}  {row['location'] or row['reasons'] or ''}")
        return

    arch, source = build(cfg, getattr(a, "provider", None))
    if a.cmd == "run":
        outcomes = arch.run(source)
        report = HERE / "reports" / f"run-{datetime.now():%Y%m%d-%H%M%S}.md"
        write_report(outcomes, report)
        print(summary_line(outcomes))
        for o in outcomes:
            if o.status == "parked":
                print(f"  needs you: {o.doc_id} {o.source_name}: {o.why}")
        print(f"Report: {report.relative_to(HERE)}")
    elif a.cmd == "correct":
        row = arch.index.get(a.doc_id)
        if row and row["status"] == "parked":
            if a.category:
                arch.rules.add_vendor(row["party"], a.category)
            if a.folder:
                arch.rules.add_rule(row["doc_type"], row["party"], a.folder.rstrip("/") + "/")
            done = arch.refile_parked(source)
            print("\n".join(f"filed {o.doc_id} -> {o.location}" for o in done) or "nothing refiled")
        else:
            o = arch.correct(a.doc_id, a.folder, a.category)
            print(f"moved {o.doc_id} -> {o.location}")


if __name__ == "__main__":
    main()
