"""Account statements as CSV or PDF (ReportLab), generated from posted transactions."""
from __future__ import annotations

import csv
import io
from datetime import datetime

from pymongo.database import Database
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.database import collections as C


def _rows(db: Database, account: dict, start: datetime, end: datetime) -> list[dict]:
    acc_id = account["_id"]
    out = []
    for t in db[C.TRANSACTIONS].find({"status": "COMPLETED", "created_at": {"$gte": start, "$lte": end},
                                      "$or": [{"account_id": acc_id}, {"counterparty_account_id": acc_id}]}).sort("created_at", 1):
        credit = t["type"] == "DEPOSIT" or (t.get("counterparty_account_id") == acc_id)
        bal = t.get("counterparty_balance_after") if t.get("counterparty_account_id") == acc_id else t.get("balance_after")
        desc = t.get("description") or t["type"].title()
        if t["type"] == "TRANSFER":
            desc += f" ({'from ' + t['account_number'] if credit else 'to ' + t['counterparty_account_number']})"
        if t.get("payee"):
            desc += f" - {t['payee']['name']}"
        out.append({"date": t["created_at"].strftime("%d-%m-%Y %H:%M"), "reference": t["reference"], "description": desc,
                    "debit": "" if credit else f"{t['amount']:.2f}", "credit": f"{t['amount']:.2f}" if credit else "",
                    "balance": f"{bal:.2f}" if bal is not None else ""})
    return out


def csv_statement(db: Database, account: dict, start: datetime, end: datetime) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["date", "reference", "description", "debit", "credit", "balance"])
    w.writeheader()
    w.writerows(_rows(db, account, start, end))
    return buf.getvalue().encode()


def pdf_statement(db: Database, account: dict, customer: dict, start: datetime, end: datetime) -> bytes:
    rows = _rows(db, account, start, end)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
                            title=f"Statement {account['account_number']}")
    st = getSampleStyleSheet()
    story = [
        Paragraph("<b>CBA – Commonwealth Bank Australia</b> — Account Statement (independent demo)", st["Title"]),
        Paragraph(f"{customer['full_name']} &nbsp;|&nbsp; Customer {customer['customer_number']}", st["Normal"]),
        Paragraph(f"Account {account['account_number']} ({account['account_type'].title()}) &nbsp;|&nbsp; IFSC {account.get('ifsc', '')}", st["Normal"]),
        Paragraph(f"Period: {start:%d %b %Y} to {end:%d %b %Y} &nbsp;|&nbsp; Current balance: INR {account['balance']:,.2f}", st["Normal"]),
        Spacer(1, 6 * mm),
    ]
    data = [["Date", "Reference", "Description", "Debit", "Credit", "Balance"]] + [
        [r["date"], r["reference"], Paragraph(r["description"], st["BodyText"]), r["debit"], r["credit"], r["balance"]] for r in rows]
    if not rows:
        data.append(["", "", "No transactions in this period", "", "", ""])
    tbl = Table(data, colWidths=[28 * mm, 34 * mm, 58 * mm, 20 * mm, 20 * mm, 22 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#101C2C")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F7FA")]),
        ("ALIGN", (3, 1), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#D9DEE5")),
    ]))
    story += [tbl, Spacer(1, 6 * mm), Paragraph("This is a system-generated statement.", st["Italic"])]
    doc.build(story)
    return buf.getvalue()
