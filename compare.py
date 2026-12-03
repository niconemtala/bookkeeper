"""Compare Claude, GPT and Gemini on the mock inbox, alone and in ladders. Replays recordings: free and offline.

    python3 compare.py            print the tables
    python3 compare.py --write    also write eval/model-comparison.md

Recordings come from `python3 record.py --provider openrouter --models <slug>` (non-Claude models)
and the Claude recordings the main eval uses.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval as ev  # noqa: E402
from archivist.providers import make_provider  # noqa: E402
from archivist.rules import Rules  # noqa: E402

NAMES = {
    "claude-haiku-5-5": "Claude Haiku 5.5 (Claude Code)", "claude-sonnet-5-5": "Claude Sonnet 5.5 (Claude Code)",
    "claude-opus-5-5": "Claude Opus 5.5 (Claude Code)",
    "anthropic/claude-haiku-5.5": "Claude Haiku 5.5 (API)", "anthropic/claude-sonnet-5.5": "Claude Sonnet 5.5 (API)",
    "openai/gpt-6-luna": "GPT-6 Luna", "openai/gpt-6.2-sol": "GPT-6.2 Sol", "openai/gpt-6.2-astra": "GPT-6.2 Astra",
    "google/gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite", "google/gemini-3.8-flash": "Gemini 3.8 Flash",
    "google/gemini-4-hydrogen": "Gemini 4 Hydrogen", "google/gemini-4-neon": "Gemini 4 Neon",
}
SINGLES = list(NAMES)
H, S, O = "anthropic/claude-haiku-5.5", "anthropic/claude-sonnet-5.5", "claude-opus-5-5"
LADDERS = [
    ("Claude: Haiku → Sonnet → Opus (all Claude Code, the main eval)", ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]),
    ("Claude: Haiku → Sonnet → Opus (API, Opus via Claude Code)", [H, S, O]),
    ("GPT: Luna → Sol → Astra", ["openai/gpt-6-luna", "openai/gpt-6.2-sol", "openai/gpt-6.2-astra"]),
    ("Gemini: Flash-Lite → Hydrogen → Neon", ["google/gemini-3.5-flash-lite", "google/gemini-4-hydrogen", "google/gemini-4-neon"]),
    ("Mixed: GPT Luna → Claude Sonnet → Claude Opus", ["openai/gpt-6-luna", S, O]),
    ("Mixed: Gemini Flash-Lite → Claude Sonnet → Claude Opus", ["google/gemini-3.5-flash-lite", S, O]),
    ("Mixed: GPT Luna → Claude Haiku → Claude Sonnet", ["openai/gpt-6-luna", H, S]),
    ("Mixed: Claude Haiku → GPT Luna → Claude Sonnet", [H, "openai/gpt-6-luna", S]),
    ("Mixed: GPT Luna → Gemini Flash-Lite → Claude Sonnet", ["openai/gpt-6-luna", "google/gemini-3.5-flash-lite", S]),
    ("Mixed: GPT Luna → Gemini Hydrogen → Claude Opus", ["openai/gpt-6-luna", "google/gemini-4-hydrogen", O]),
    ("Mixed: Claude Haiku → GPT Sol → Claude Opus", [H, "openai/gpt-6.2-sol", O]),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    provider = make_provider("replay", ev.CONFIG["org_name"], HERE / "eval" / "recordings")
    key = ev.load_key()
    ev.KNOWN = Rules(HERE).known_parties
    reads = {m: ev.field_accuracy(provider, m, key, ev.KNOWN) for m in SINGLES}

    out = ["# Claude, GPT and Gemini on the archivist", "",
           "Same 52 mock files, same prompt, same JSON schema, same checks. Claude readings came through Claude Code; "
           "GPT, Gemini and Claude (API) through OpenRouter (`record.py --provider openrouter`), December 2026. "
           "Claude Code adds its own prompt to every call, so the same Claude model costs about twice as much there; "
           "compare GPT and Gemini with the (API) rows. "
           "Costs are what each route reported. Replayed offline by `python3 compare.py`.", "",
           "## What each model read, before any checks (50 unique files)", "",
           "| Model | Type | Party | Date | Amount | Currency | Reference | Failed to answer | Cost / doc | Seconds / doc |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for m, r in reads.items():
        cells = [f"{r['right'][f]}" for f in ev.FIELDS]
        failed = sum(1 for doc, f, got, want in r["misses"] if f == "doc_type" and got is None)
        out.append(f"| {NAMES[m]} | {' | '.join(cells)} | {failed} | ${r['cost'] / r['n']:.4f} | {r['secs'] / r['n']:.1f} |")

    out += ["", "## Filing the inbox end to end", "",
            "A single model can never file the five scans and photos: the checks want two models to agree on a scan. "
            "So 46/52 is the ceiling for any one model on its own.", "",
            "| Setup | Right outcome | Wrong filings | Wrong figures indexed | Escalated | Cost / doc | Planted mistakes caught |",
            "|---|---|---|---|---|---|---|"]
    detail = []
    rows = [(NAMES[m] + " only", [m]) for m in SINGLES] + LADDERS
    for name, ladder in rows:
        r = ev.run_setup(provider, ladder, key)
        caught = ""
        if len(ladder) > 1:
            f = ev.fault_injection(provider, ladder, key)
            caught = f"{sum(1 for x in f if x[3])}/{len(f)}"
        out.append(f"| {name} | {r['outcomes']}/{r['n']} | {r['wrong_filings']} | {r['wrong_records']} | "
                   f"{r['escalated']} | ${r['cost'] / r['n']:.4f} | {caught} |")
        if r["problems"]:
            detail += ["", f"### {name}", ""] + [f"- {p}" for p in r["problems"]]
    misses = [(m, x) for m in SINGLES for x in reads[m]["misses"] if m.startswith(("openai", "google"))]
    if misses:
        out += ["", "## Where GPT and Gemini read a field wrong", "", "| Model | Document | Field | Read | Answer key |",
                "|---|---|---|---|---|"]
        out += [f"| {NAMES[m]} | {d} | {f} | {g} | {w} |" for m, (d, f, g, w) in misses]
    out += ["", "## Outcomes that differ from the key"] + detail
    text = "\n".join(out) + "\n"
    print(text)
    if a.write:
        (HERE / "eval" / "model-comparison.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
