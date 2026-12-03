"""The archivist's questions for the reconciliation agent, over recon's MCP server.

    check_payments   has each bill been paid? Marks it paid, paid twice, refunded or
                     unpaid in the index, citing the bank line.
    learn_vendors    what the person told recon becomes a vendor rule here too, so a
                     vendor they named once files itself in both places.

Recon's server is started with the command in RECON_MCP (or "recon_mcp" in archivist.json),
e.g. "python3 ../recon-agent/recon_mcp.py".
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .index import Index
from .rules import Rules

PAYABLE = {"invoice", "receipt", "expense_claim", "statement", "credit_note"}
WINDOW = 45  # days after the bill's date to look for the payment


@dataclass
class PaymentCheck:
    doc_id: str
    label: str
    status: str  # paid | paid twice | refunded | unpaid | no bank line | too new to check
    paid_by: str
    note: str


def _label(row) -> str:
    return f"{row['party']} {row['doc_type'].replace('_', ' ')} {row['reference'] or ''}".strip()


def check_payments(index: Index, recon, today: date | None = None) -> list[PaymentCheck]:
    today = today or date.today()
    rows = sorted((r for r in index.all("filed") if r["doc_type"] in PAYABLE and r["total_amount"] is not None),
                  key=lambda r: r["document_date"])
    used: set[str] = set()
    # Bills whose reference the bank line quotes go first, so they claim their own payment.
    asks = []
    for r in rows:
        res = recon.call("find_payment", amount=abs(r["total_amount"]), currency=r["currency"],
                         around=r["document_date"], days=WINDOW, reference=r["reference"] or "")
        asks.append((r, res["payments"], res.get("feed_ends", "")))
    asks.sort(key=lambda a: not any(p["mentions_reference"] for p in a[1]))

    out = []
    for r, payments, feed_ends in asks:
        money_in = r["doc_type"] == "credit_note"
        lines = [p for p in payments if (float(p["amount"]) > 0) == money_in and p["line_id"] not in used]
        quoted = [p for p in lines if p["mentions_reference"]]
        if len(quoted) > 1:
            status, chosen = "paid twice", quoted
            note = (f"{len(quoted)} payments quote {r['reference']}: "
                    + ", ".join(f"{p['line_id']} on {p['date']}" for p in quoted)
                    + f". Recon has {quoted[-1]['line_id']} as: {quoted[-1]['action'] or 'not decided'}")
        elif lines:
            p = (quoted or sorted(lines, key=lambda p: abs((date.fromisoformat(p["date"])
                                                             - date.fromisoformat(r["document_date"])).days)))[0]
            chosen = [p]
            status = "refunded" if money_in else "paid"
            how = "quotes the reference" if p["mentions_reference"] else "same amount"
            note = (f"{p['line_id']} on {p['date']}, {p['account']}, {p['description']} ({how}); "
                    f"recon: {p['action'] or 'not decided'}{' to ' + p['category'] if p['category'] else ''}")
        elif not feed_ends or r["document_date"] > feed_ends:
            status, chosen = "too new to check", []
            note = f"recon's {r['currency']} bank feed ends {feed_ends or '(none)'}"
        else:
            age = (today - date.fromisoformat(r["document_date"])).days
            chosen = []
            what = f"no bank line for {abs(r['total_amount']):.2f} {r['currency']}"
            if r["doc_type"] == "receipt":  # a receipt says it was paid, so the money should be in the bank
                status, note = "no bank line", f"{what}, though the receipt says it was paid; feed ends {feed_ends}"
            else:
                status, note = "unpaid", f"{what} within {WINDOW} days of {r['document_date']} ({age} days old)"
        used.update(p["line_id"] for p in chosen)
        paid_by = ", ".join(p["line_id"] for p in chosen)
        index.update(r["doc_id"], payment=status, paid_by=paid_by, payment_note=note)
        out.append(PaymentCheck(r["doc_id"], _label(r), status, paid_by, note))
    return sorted(out, key=lambda c: c.doc_id)


def learn_vendors(rules: Rules, recon) -> list[str]:
    """Vendors the person named to recon, added here with recon's category. Never overwrites."""
    out = []
    for d in recon.call("list_decisions")["decisions"]:
        alias, category = (d.get("alias") or "").strip(), (d.get("category") or "").strip()
        if not alias or not category:
            continue
        mine = rules.category(alias)
        if mine is None:
            rules.add_vendor(alias, category, source=f"recon {d['id']}")
            out.append(f"learned {alias} -> {category} (recon {d['id']}: \"{d['human_said']}\")")
        elif mine != category:
            out.append(f"kept {alias} -> {mine}; recon {d['id']} says {category}, check which is right")
    return out


def payments_report(checks: list[PaymentCheck]) -> str:
    n = lambda s: sum(c.status == s for c in checks)  # noqa: E731
    lines = ["# Payments, checked with the reconciliation agent", "",
             f"{n('paid')} paid, {n('refunded')} refunded, {n('paid twice')} paid twice, {n('unpaid')} unpaid, "
             f"{n('no bank line')} receipts with no bank line, {n('too new to check')} too new to check.", "",
             "| Doc | Bill | Status | Bank line | Detail |", "|---|---|---|---|---|"]
    for c in checks:
        lines.append(f"| {c.doc_id} | {c.label} | {c.status} | {c.paid_by} | {c.note} |")
    flagged = [c for c in checks if c.status in ("unpaid", "paid twice", "no bank line")]
    if flagged:
        lines += ["", "## Needs you", ""] + [f"- **{c.label}** ({c.doc_id}): {c.status}. {c.note}" for c in flagged]
    return "\n".join(lines) + "\n"
