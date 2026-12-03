"""An MCP server over the document index, so other agents can ask for paperwork.

The reconciliation agent calls find_document when a bank line has no bill behind it.
Standard library only: JSON-RPC 2.0 over stdio, one message per line.

    python3 archivist.py serve-mcp            (add this command to an MCP client's config)
"""
from __future__ import annotations

import json
import sys

from .index import Index

PROTOCOL = "2025-06-18"

TOOLS = [
    {
        "name": "find_document",
        "description": (
            "Search the filed documents (invoices, receipts, credit notes, statements, contracts). "
            "Use it when a bank line needs the paperwork behind it: pass the amount (sign is ignored), "
            "the currency, and the bank date as `around` to look a few weeks either side. Narrow with "
            "party, reference or text. Returns matching documents with where they are filed."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "amount": {"type": "number", "description": "Matched to the penny, sign ignored"},
                "currency": {"type": "string", "description": "GBP, USD or EUR"},
                "around": {"type": "string", "description": "YYYY-MM-DD, e.g. the bank line's date"},
                "days": {"type": "integer", "description": "Window either side of `around`, default 21"},
                "date_from": {"type": "string"}, "date_to": {"type": "string"},
                "party": {"type": "string"}, "reference": {"type": "string"},
                "text": {"type": "string", "description": "Words to look for in the summary, party or reference"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_document",
        "description": "Everything the index holds about one document, by its doc_id (e.g. D0012).",
        "inputSchema": {"type": "object", "properties": {"doc_id": {"type": "string"}},
                        "required": ["doc_id"], "additionalProperties": False},
    },
    {
        "name": "list_parked",
        "description": "Documents the archivist could not file on its own, with the reason for each.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]

PUBLIC = ["doc_id", "doc_type", "party", "document_date", "currency", "total_amount", "reference", "summary",
          "location", "status", "payment", "paid_by", "payment_note"]


def _public(row: dict) -> dict:
    return {k: row.get(k) for k in PUBLIC}


def call_tool(index: Index, name: str, args: dict) -> dict:
    if name == "find_document":
        rows = index.find(**{k: v for k, v in args.items() if v not in (None, "")})
        return {"matches": [_public(r) for r in rows], "count": len(rows)}
    if name == "get_document":
        row = index.get(args["doc_id"])
        return {"document": row} if row else {"error": f"no document {args['doc_id']}"}
    if name == "list_parked":
        return {"parked": [{"doc_id": r["doc_id"], "source_name": r["source_name"], "why": r["reasons"],
                            **_public(r)} for r in index.all("parked")]}
    raise KeyError(name)


def handle(index: Index, msg: dict) -> dict | None:
    mid, method = msg.get("id"), msg.get("method")
    if mid is None:  # a notification, e.g. notifications/initialized
        return None
    try:
        if method == "initialize":
            result = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                      "serverInfo": {"name": "archivist", "version": "2.0.0"}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            p = msg.get("params", {})
            try:
                out = call_tool(index, p["name"], p.get("arguments") or {})
                result = {"content": [{"type": "text", "text": json.dumps(out, indent=1)}],
                          "structuredContent": out, "isError": "error" in out}
            except (KeyError, TypeError, ValueError) as e:
                result = {"content": [{"type": "text", "text": f"error: {e}"}], "isError": True}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"no method {method}"}}
    except Exception as e:  # never crash the server on one bad request
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def serve(index: Index, stdin=sys.stdin, stdout=sys.stdout) -> None:
    for line in stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            stdout.write(json.dumps({"jsonrpc": "2.0", "id": None,
                                     "error": {"code": -32700, "message": "parse error"}}) + "\n")
            stdout.flush()
            continue
        reply = handle(index, msg)
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()
