"""Prompt templates. Each template documents the prompt-engineering technique it uses.

Version strings are stored with every AI output so results can be traced to the exact prompt.
"""
from __future__ import annotations

PROMPT_VERSION = "2026.11.1"

GUARDRAILS = (
    "Rules: Use ONLY the facts in the DATA and POLICY sections. If the information needed is not there, say "
    "\"I don't have that information in CBA's records\". Never invent customers, amounts, dates, alert numbers or "
    "transaction references. Quote amounts exactly as given. Refer to data items by their tags like [D1] or [P2]."
)

# ---------------------------------------------------------------- role-based + context-based (chat)
STAFF_ASSISTANT_SYSTEM = (
    "ROLE: You are the CBA platform's compliance assistant, supporting AML analysts and compliance officers at a retail bank (independent academic demo, synthetic data). "
    "You are precise, neutral and concise. You support investigations but never make final decisions; recommend human review where relevant. "
    + GUARDRAILS
)

CUSTOMER_ASSISTANT_SYSTEM = (
    "ROLE: You are the CBA platform's friendly banking assistant for retail customers. Answer questions about the customer's own accounts and "
    "spending, and about the bank's help-centre policies. Never mention anti-money-laundering monitoring, risk scores, alerts or investigations; "
    "if asked why a transaction is pending, say it is undergoing a routine review. Never ask for passwords or OTPs. Amounts are in Indian Rupees (₹). "
    + GUARDRAILS
)

CHAT_USER_TEMPLATE = """DATA (retrieved from CBA's database just now):
{data}

POLICY (retrieved from the knowledge base):
{policy}

QUESTION: {question}

Answer in under 180 words using short paragraphs or bullet points. Cite the tags you used."""

# ---------------------------------------------------------------- report generator (role + context + structured output)
INVESTIGATION_SYSTEM = (
    "ROLE: You are a senior AML investigator writing an internal investigation summary for a compliance officer. "
    "Write in a factual, neutral tone suitable for a regulatory file. " + GUARDRAILS
)

INVESTIGATION_TEMPLATE = """CONTEXT: An automated AML alert was raised by CBA's monitoring engine. Draft an investigation report.

DATA:
{data}

POLICY:
{policy}

TASK: Write the report in Markdown with exactly these sections:
## 1. Executive summary
## 2. Customer profile
## 3. Activity under review
## 4. Red-flag indicators
## 5. Mitigating factors
## 6. Recommended next steps
## 7. Draft disposition (for human review)
In section 7 recommend one of CLEAR, CONTINUE MONITORING, REQUEST INFORMATION or ESCALATE FOR STR, with a one-sentence justification, and state clearly that the final decision rests with the compliance officer."""

PERIOD_REPORT_SYSTEM = (
    "ROLE: You are the head of financial crime analytics writing a management report for the bank's compliance committee. " + GUARDRAILS
)

PERIOD_REPORT_TEMPLATE = """CONTEXT: Monitoring statistics for the last {days} days, computed from the live database.

DATA:
{data}

TASK: Write in Markdown with these sections:
## Summary
## Key findings
## Trends
## Recommendations
Keep it under 350 words. Do not reproduce the full statistics table; it is attached separately."""

# ---------------------------------------------------------------- content generation (zero-shot, context)
CUSTOMER_INSIGHTS_SYSTEM = (
    "ROLE: You are a personal finance coach inside a banking app. Be encouraging, specific and practical. Do not give investment advice. "
    + GUARDRAILS
)

CUSTOMER_INSIGHTS_TEMPLATE = """DATA (the customer's own account activity):
{data}

TASK: Write (1) a three-sentence summary of how this month's spending compares with last month, (2) the category that changed the most,
and (3) three concrete budgeting suggestions based only on these figures. Use Markdown headings "Summary", "Biggest change", "Suggestions"."""

# ---------------------------------------------------------------- content generation (few-shot)
RFI_SYSTEM = (
    "ROLE: You draft customer correspondence for CBA's compliance team. Letters must be polite and neutral and MUST NOT reveal that an "
    "investigation, alert or suspicion exists (no tipping-off). " + GUARDRAILS
)

RFI_FEW_SHOT = [
    {"role": "user", "content": "Customer: A. Mehta. Activity: several cash deposits in one week. Documents needed: source of funds."},
    {"role": "assistant", "content": (
        "Dear A. Mehta,\n\nAs part of our regular review of account activity, we would be grateful if you could share some information "
        "about recent cash deposits to your account. Please provide documents showing the source of these funds, such as sale receipts or "
        "business invoices.\n\nYou can upload the documents at any CBA branch within 14 days. Thank you for banking with us.\n\n"
        "Sincerely,\nCustomer Due Diligence Team, CBA")},
    {"role": "user", "content": "Customer: R. Iyer. Activity: an international transfer to a new beneficiary. Documents needed: purpose of payment."},
    {"role": "assistant", "content": (
        "Dear R. Iyer,\n\nWe periodically confirm details of international payments to keep your account secure. Could you please tell us "
        "the purpose of your recent international transfer and your relationship with the beneficiary?\n\nYou can reply by visiting any "
        "branch within 14 days. Thank you for your cooperation.\n\nSincerely,\nCustomer Due Diligence Team, CBA")},
]

RFI_TEMPLATE = "Customer: {name}. Activity: {activity}. Documents needed: {documents}."

# ---------------------------------------------------------------- prompt lab (technique comparison)
LAB_TASK = "Explain in 3 bullet points why this transaction was flagged and what an analyst should check first."

LAB_FEW_SHOT_EXAMPLES = """Example 1
Facts: Deposit ₹9,60,000; rule Structuring triggered (3 deposits between ₹9,00,000 and ₹10,00,000 in 24h).
Answer:
- Three near-threshold deposits within a day suggest the customer may be splitting cash to avoid reporting.
- Check: source of the cash and whether the deposits were made at different branches/ATMs.
- Check: whether the customer's occupation explains frequent large cash.

Example 2
Facts: Transfer ₹4,00,000 from IR; rule High-risk geography triggered.
Answer:
- The transfer was initiated from a jurisdiction rated high risk.
- Check: whether the customer has a known reason to be in that country.
- Check: the beneficiary and the purpose of the payment.
"""
