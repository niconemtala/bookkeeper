"""Record real model readings of the mock inbox, for the eval to replay.

    python3 record.py --provider claude-code                 every model in the ladder
    python3 record.py --provider anthropic --models claude-haiku-5-5

Spends real tokens: about 50 documents x the models you name.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from archivist.formats import kind_of  # noqa: E402
from archivist.providers import append_recording, make_provider, sha256  # noqa: E402

CONFIG = json.loads((HERE / "archivist.json").read_text())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="claude-code")
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default=str(HERE / "eval" / "recordings"))
    a = ap.parse_args()
    provider = make_provider(a.provider, CONFIG["org_name"])
    models = a.models or CONFIG["ladder"][a.provider]
    seen, docs = set(), []
    for pdf in sorted(p for p in (HERE / "mock" / "inbox").iterdir() if kind_of(p)):
        h = sha256(pdf.read_bytes())
        if h not in seen:
            seen.add(h)
            docs.append(pdf)
    out = Path(a.out)
    for model in models:
        done = set()
        path = out / f"{model.replace('/', '__')}.jsonl"
        if path.exists():
            done = {json.loads(l)["sha256"] for l in path.read_text().splitlines() if l.strip()}
        todo = [d for d in docs if sha256(d.read_bytes()) not in done]
        print(f"{model}: {len(todo)} to read", flush=True)
        with ThreadPoolExecutor(a.workers) as pool:
            for pdf, r in zip(todo, pool.map(lambda d: provider.read(d, model), todo)):
                append_recording(out, pdf, r)
                print(f"  {pdf.name}: {'ok' if r.record else r.error}  ${r.cost_usd:.4f}", flush=True)


if __name__ == "__main__":
    main()
