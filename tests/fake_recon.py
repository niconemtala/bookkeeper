"""A stand-in for the reconciliation agent's MCP server, for the tests."""
import json
import sys

LINES = [
    {"line_id": "B026", "date": "2026-10-12", "account": "GBP-OPS", "amount": "-480.00", "description": "Relaywire",
     "memo": "INV-2207", "action": "match", "category": "", "mentions_reference": True},
    {"line_id": "B027", "date": "2026-10-15", "account": "GBP-OPS", "amount": "-480.00", "description": "Relaywire",
     "memo": "INV-2207", "action": "park", "category": "", "mentions_reference": True},
    {"line_id": "C007", "date": "2026-11-10", "account": "GBP-OPS", "amount": "480.00", "description": "Relaywire",
     "memo": "", "action": "match", "category": "", "mentions_reference": False},
    {"line_id": "B030", "date": "2026-10-16", "account": "GBP-OPS", "amount": "-126.00", "description": "Transaction",
     "memo": "", "action": "park", "category": "", "mentions_reference": False},
]
DECISIONS = [{"id": "DR-1.2", "alias": "Namefold", "category": "Software & apps", "human_said": "It is Namefold"},
             {"id": "DR-1.3", "alias": "", "category": "Memberships", "human_said": "Card-plan fee"},
             {"id": "DR-9", "alias": "Harbour Offices", "category": "Office rent", "human_said": "Landlord"}]

for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    if msg["method"] == "tools/call":
        p = msg["params"]
        if p["name"] == "find_payment":
            a = p["arguments"]
            hits = [dict(l) for l in LINES if abs(float(l["amount"])) == round(a["amount"], 2)]
            for h in hits:
                h["mentions_reference"] = bool(a.get("reference")) and a["reference"] in h["memo"]
            out = {"payments": hits, "count": len(hits), "feed_ends": "2026-11-24"}
        else:
            out = {"decisions": DECISIONS}
        result = {"content": [], "structuredContent": out, "isError": False}
    else:
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "fake-recon", "version": "0"}}
    print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}), flush=True)
