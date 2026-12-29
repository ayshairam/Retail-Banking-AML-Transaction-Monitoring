"""Simple post-generation hallucination check.

Extracts identifiers and rupee amounts from the model output and verifies each one occurs in
the retrieved context. Unverified items are returned to the UI and highlighted for the analyst.
"""
from __future__ import annotations

import re

ID_PATTERNS = [r"ALT-\d{6}", r"TXN\d{15}", r"SBC\d{6}", r"\b7310\d{8}\b"]
AMOUNT_PATTERN = r"₹\s?([\d,]+(?:\.\d+)?)"


def _norm_amount(s: str) -> str:
    v = float(s.replace(",", ""))
    return f"{v:.2f}"


def check(output: str, context: str) -> dict:
    unverified: list[str] = []
    checked = 0
    for pat in ID_PATTERNS:
        for m in set(re.findall(pat, output)):
            checked += 1
            if m not in context:
                unverified.append(m)
    ctx_amounts = {_norm_amount(a) for a in re.findall(AMOUNT_PATTERN, context)}
    ctx_numbers = {_norm_amount(n) for n in re.findall(r"\b\d[\d,]*(?:\.\d+)?\b", context) if n.replace(",", "").replace(".", "").isdigit()}
    for a in set(re.findall(AMOUNT_PATTERN, output)):
        checked += 1
        n = _norm_amount(a)
        if n not in ctx_amounts and n not in ctx_numbers:
            unverified.append("₹" + a)
    return {"checked_items": checked, "unverified": sorted(set(unverified)), "grounded": not unverified}
