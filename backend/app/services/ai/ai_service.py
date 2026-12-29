"""Generative AI features (Ollama). Every response is grounded in retrieved records,
stored with its prompt version and model, and checked for unverifiable identifiers/amounts.

Features
  1. AI chat assistant (staff and customer variants)       — role + context-based prompting, RAG
  2. AI report generator (alert investigation, period report) — role + context + structured output
  3. AI content generation (customer insights, RFI letter)  — zero-shot and few-shot prompting
  4. Prompt lab comparing zero-shot / few-shot / role / context prompting on the same alert
"""
from __future__ import annotations

import hashlib
import logging
from datetime import timedelta

from pymongo.database import Database

from app.core.exceptions import AppError, BusinessRuleError, ConflictError, NotFoundError, ServiceUnavailableError
from app.core.roles import Role
from app.database import collections as C
from app.services import analytics_service, audit_service
from app.services.ai import grounding, ollama_client, prompts as P, rag, retrieval
from app.services.alert_service import get_alert
from app.services.aml.rules import inr
from app.utils.helpers import oid, serialize, utcnow

log = logging.getLogger(__name__)


def _tag(blocks: list[tuple[str, str]], prefix: str) -> tuple[str, list[dict]]:
    text, items = [], []
    for i, (title, body) in enumerate(blocks, 1):
        tag = f"{prefix}{i}"
        text.append(f"[{tag}] {title}\n{body}")
        items.append({"tag": tag, "title": title, "content": body})
    return ("\n\n".join(text) if text else "(none)"), items


def _policy(question: str, customer: bool) -> tuple[str, list[dict]]:
    sources = ("Customer Faq",) if customer else None
    hits = rag.retrieve(question, k=2 if customer else 3, sources=sources)
    return _tag([(f"{h['source']} — {h['heading']}", h["text"]) for h in hits], "P")


def _unavailable(exc: ServiceUnavailableError, sources: list[dict], prompt: str | None = None) -> AppError:
    """Re-raise with the retrieved data attached so the UI can still show it."""
    details = {"ai_status": ollama_client.status(quick=True), "retrieved_sources": sources}
    if prompt:
        details["prompt_preview"] = prompt
    return ServiceUnavailableError(exc.message, code=exc.code, details=details)


# ------------------------------------------------------------------ 1. chat
def chat(db: Database, user: dict, question: str, history: list[dict]) -> dict:
    is_customer = user["role"] == Role.CUSTOMER
    customer = db[C.CUSTOMERS].find_one({"user_id": user["_id"]}) if is_customer else None
    data_text, data_items = _tag(retrieval.route(db, user, question, customer), "D")
    policy_text, policy_items = _policy(question, is_customer)
    system = P.CUSTOMER_ASSISTANT_SYSTEM if is_customer else P.STAFF_ASSISTANT_SYSTEM
    user_msg = P.CHAT_USER_TEMPLATE.format(data=data_text, policy=policy_text, question=question)
    messages = [{"role": "system", "content": system}]
    for h in history[-6:]:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            messages.append({"role": h["role"], "content": h["content"][:2000]})
    messages.append({"role": "user", "content": user_msg})
    sources = data_items + policy_items
    try:
        res = ollama_client.chat(messages)
    except ServiceUnavailableError as exc:
        raise _unavailable(exc, sources) from exc
    check = grounding.check(res["content"], data_text + "\n" + policy_text)
    doc = {"user_id": user["_id"], "role": user["role"], "question": question, "answer": res["content"], "sources": sources,
           "model": res["model"], "prompt_version": P.PROMPT_VERSION, "latency_ms": res["latency_ms"], "grounding": check,
           "technique": ["role-based", "context-based", "RAG"], "created_at": utcnow()}
    doc["_id"] = db[C.AI_CHATS].insert_one(doc).inserted_id
    return serialize(doc)


# ------------------------------------------------------------------ 2a. investigation report
def _alert_context(db: Database, alert: dict) -> str:
    txn = db[C.TRANSACTIONS].find_one({"_id": alert["transaction_id"]})
    _, cust_block = retrieval.customer_lookup(db, number=alert["customer_number"])
    since = alert["created_at"] - timedelta(days=30)
    hist = list(db[C.TRANSACTIONS].find({"$or": [{"account_id": alert["account_id"]}, {"counterparty_account_id": alert["account_id"]}],
                                         "created_at": {"$gte": since, "$lte": alert["created_at"]}}).sort("created_at", 1).limit(25))
    hist_lines = "\n".join(
        f"- {t['created_at']:%d %b %H:%M} {t['reference']} {t['type']} {inr(t['amount'])} {t.get('location_country')} "
        f"{'IN' if t.get('counterparty_account_id') == alert['account_id'] else 'OUT' if t['type'] != 'DEPOSIT' else 'IN'} score {t['risk']['score']}"
        for t in hist)
    related = list(db[C.AML_ALERTS].find({"customer_id": alert["customer_id"], "_id": {"$ne": alert["_id"]}}).sort("created_at", -1).limit(5))
    rel_lines = "\n".join(f"- {a['alert_number']} {a['status']} {a['severity']} score {a['risk_score']} {a['created_at']:%d %b %Y}" for a in related)
    _, alert_block = retrieval.alert_lookup(db, alert["alert_number"])
    return (f"[D1] Alert\n{alert_block}\n\n[D2] Customer\n{cust_block}\n\n[D3] Flagged transaction\n"
            f"{retrieval.txn_lookup(db, txn['reference'])[1] if txn else 'missing'}\n\n"
            f"[D4] Account activity in the 30 days before the alert\n{hist_lines or 'none'}\n\n[D5] Other alerts for this customer\n{rel_lines or 'none'}")


def investigation_report(db: Database, alert_id: str, user: dict) -> dict:
    alert = get_alert(db, alert_id)
    data = _alert_context(db, alert)
    policy_text, policy_items = _tag([(f"{h['source']} — {h['heading']}", h["text"]) for h in
                                      rag.retrieve("alert handling escalation reporting disposition", k=2, sources=("Aml Policy",))], "P")
    prompt = P.INVESTIGATION_TEMPLATE.format(data=data, policy=policy_text)
    try:
        res = ollama_client.chat([{"role": "system", "content": P.INVESTIGATION_SYSTEM}, {"role": "user", "content": prompt}], max_tokens=1400)
    except ServiceUnavailableError as exc:
        raise _unavailable(exc, [{"tag": "D", "title": "Alert context", "content": data}], prompt) from exc
    doc = {"kind": "ALERT_INVESTIGATION", "alert_id": alert["_id"], "alert_number": alert["alert_number"], "customer_id": alert["customer_id"],
           "title": f"Investigation report — {alert['alert_number']}", "content": res["content"], "prompt": prompt,
           "grounding": grounding.check(res["content"], data + policy_text), "model": res["model"], "prompt_version": P.PROMPT_VERSION,
           "latency_ms": res["latency_ms"], "technique": ["role-based", "context-based", "structured output"],
           "review_status": "DRAFT", "created_by": user["email"], "created_at": utcnow()}
    doc["_id"] = db[C.AI_REPORTS].insert_one(doc).inserted_id
    db[C.AML_ALERTS].update_one({"_id": alert["_id"]}, {"$push": {"history": {"at": utcnow(), "by": user["email"], "action": "AI_REPORT_GENERATED",
                                                                              "note": f"AI draft report generated with {res['model']}"}}})
    audit_service.record(db, action="AI_REPORT_GENERATED", actor=user, entity_type="alert", entity_id=alert["_id"], details={"model": res["model"]})
    return serialize(doc)


# ------------------------------------------------------------------ 2b. period report
def period_report(db: Database, days: int, user: dict) -> dict:
    ov = analytics_service.compliance_overview(db, days)
    k = ov["kpis"]
    stats = [
        ("Transactions", f"{k['transactions']:,}"), ("Transaction value", inr(k["volume"])), ("Flagged transactions", f"{k['flagged_transactions']:,}"),
        ("Flag rate", f"{k['flag_rate']:.2%}"), ("Average risk score", str(k["avg_risk_score"])), ("Open alerts", str(k["open_alerts"])),
        ("Alerts past SLA", str(k["overdue_alerts"])), ("Held transactions", str(k["held_transactions"])),
        ("Average resolution (hours)", str(k["avg_resolution_hours"])), ("Confirmation rate of closed alerts",
                                                                          f"{k['confirmation_rate']:.0%}" if k["confirmation_rate"] is not None else "n/a"),
    ]
    trend = ov["alerts_trend"]
    half = len(trend) // 2
    first, second = sum(d["count"] for d in trend[:half]), sum(d["count"] for d in trend[half:])
    data = ("[D1] Key statistics\n" + "\n".join(f"- {a}: {b}" for a, b in stats) +
            "\n\n[D2] Alerts by rule\n" + "\n".join(f"- {r['rule']}: {r['count']}" for r in ov["alerts_by_rule"]) +
            "\n\n[D3] Alerts by source\n" + "\n".join(f"- {r['source']}: {r['count']}" for r in ov["alerts_by_source"]) +
            f"\n\n[D4] Alert trend\n- First half of period: {first} alerts; second half: {second} alerts" +
            "\n\n[D5] Open alerts by severity\n" + "\n".join(f"- {s}: {n}" for s, n in ov["open_alerts_by_severity"].items()) +
            "\n\n[D6] Customer risk ratings\n" + "\n".join(f"- {s}: {n}" for s, n in ov["customer_risk_levels"].items()) +
            "\n\n" + "[D7] " + "\n".join(retrieval.rule_performance(db)))
    prompt = P.PERIOD_REPORT_TEMPLATE.format(days=days, data=data)
    try:
        res = ollama_client.chat([{"role": "system", "content": P.PERIOD_REPORT_SYSTEM}, {"role": "user", "content": prompt}], max_tokens=900)
    except ServiceUnavailableError as exc:
        raise _unavailable(exc, [{"tag": "D", "title": "Statistics", "content": data}], prompt) from exc
    table = "\n\n## Statistics (computed from the database)\n\n| Metric | Value |\n|---|---|\n" + "\n".join(f"| {a} | {b} |" for a, b in stats)
    doc = {"kind": "PERIOD_REPORT", "title": f"Compliance monitoring report — last {days} days", "content": res["content"] + table,
           "prompt": prompt, "grounding": grounding.check(res["content"], data), "model": res["model"], "prompt_version": P.PROMPT_VERSION,
           "latency_ms": res["latency_ms"], "technique": ["role-based", "context-based"], "period_days": days, "review_status": "DRAFT",
           "created_by": user["email"], "created_at": utcnow()}
    doc["_id"] = db[C.AI_REPORTS].insert_one(doc).inserted_id
    audit_service.record(db, action="AI_PERIOD_REPORT_GENERATED", actor=user, entity_type="ai_report", entity_id=doc["_id"])
    return serialize(doc)


# ------------------------------------------------------------------ 3a. customer insights (zero-shot)
def customer_insights(db: Database, user: dict) -> dict:
    customer = db[C.CUSTOMERS].find_one({"user_id": user["_id"]})
    if not customer:
        raise NotFoundError("Customer profile not found.")
    blocks = [retrieval.customer_accounts(db, customer), retrieval.customer_spending(db, customer)]
    data, items = _tag(blocks, "D")
    prompt = P.CUSTOMER_INSIGHTS_TEMPLATE.format(data=data)
    try:
        res = ollama_client.chat([{"role": "system", "content": P.CUSTOMER_INSIGHTS_SYSTEM}, {"role": "user", "content": prompt}], temperature=0.4)
    except ServiceUnavailableError as exc:
        raise _unavailable(exc, items) from exc
    return {"content": res["content"], "sources": items, "model": res["model"], "prompt_version": P.PROMPT_VERSION,
            "grounding": grounding.check(res["content"], data), "technique": ["zero-shot", "context-based"], "generated_at": utcnow().isoformat()}


# ------------------------------------------------------------------ 3b. RFI letter (few-shot)
def rfi_letter(db: Database, alert_id: str, documents: str, user: dict) -> dict:
    alert = get_alert(db, alert_id)
    activity = f"{alert['transaction_type'].lower()} of {inr(alert['amount'])} on {alert['created_at']:%d %B %Y}"
    first_name = alert["customer_name"]
    msg = P.RFI_TEMPLATE.format(name=first_name, activity=activity, documents=documents)
    messages = [{"role": "system", "content": P.RFI_SYSTEM}, *P.RFI_FEW_SHOT, {"role": "user", "content": msg}]
    try:
        res = ollama_client.chat(messages, temperature=0.3)
    except ServiceUnavailableError as exc:
        raise _unavailable(exc, [{"tag": "D1", "title": "Letter inputs", "content": msg}]) from exc
    banned = [w for w in ("suspicious", "money laundering", "investigation", "alert", "aml", "fraud") if w in res["content"].lower()]
    doc = {"kind": "RFI_LETTER", "alert_id": alert["_id"], "alert_number": alert["alert_number"], "customer_id": alert["customer_id"],
           "title": f"Request for information — {alert['customer_name']}", "content": res["content"], "prompt": msg, "model": res["model"],
           "prompt_version": P.PROMPT_VERSION, "technique": ["few-shot", "role-based"], "latency_ms": res["latency_ms"],
           "tipping_off_check": {"passed": not banned, "flagged_terms": banned}, "review_status": "DRAFT", "created_by": user["email"],
           "created_at": utcnow()}
    doc["_id"] = db[C.AI_REPORTS].insert_one(doc).inserted_id
    audit_service.record(db, action="AI_RFI_DRAFTED", actor=user, entity_type="alert", entity_id=alert["_id"])
    return serialize(doc)


# ------------------------------------------------------------------ 4. prompt lab
def lab_prompts(db: Database, alert_id: str) -> dict:
    alert = get_alert(db, alert_id)
    facts = (f"{alert['transaction_type'].title()} {inr(alert['amount'])}; rules: " +
             ("; ".join(f"{r['name']} ({r['reason']})" for r in alert["triggered_rules"]) or "none") +
             f"; risk score {alert['risk_score']}/100.")
    full = _alert_context(db, alert)
    return {
        "zero_shot": [{"role": "user", "content": f"Facts: {facts}\n{P.LAB_TASK}"}],
        "few_shot": [{"role": "user", "content": f"{P.LAB_FEW_SHOT_EXAMPLES}\nNow answer for:\nFacts: {facts}\nAnswer:"}],
        "role_based": [{"role": "system", "content": "You are a senior AML investigator with 15 years of experience at an Indian bank. Be precise and neutral."},
                       {"role": "user", "content": f"Facts: {facts}\n{P.LAB_TASK}"}],
        "context_based": [{"role": "system", "content": P.STAFF_ASSISTANT_SYSTEM},
                          {"role": "user", "content": f"DATA:\n{full}\n\n{P.LAB_TASK} Cite tags."}],
    }


def prompt_lab(db: Database, alert_id: str, techniques: list[str], user: dict) -> dict:
    variants = lab_prompts(db, alert_id)
    results = {}
    for t in techniques:
        if t not in variants:
            raise BusinessRuleError(f"Unknown technique {t}.")
        try:
            res = ollama_client.chat(variants[t], max_tokens=400)
        except ServiceUnavailableError as exc:
            raise _unavailable(exc, [], prompt=str(variants[t])) from exc
        results[t] = {"messages": variants[t], "output": res["content"], "latency_ms": res["latency_ms"], "model": res["model"],
                      "completion_tokens": res["completion_tokens"]}
    audit_service.record(db, action="AI_PROMPT_LAB_RUN", actor=user, entity_type="alert", entity_id=alert_id, details={"techniques": techniques})
    return results


# ------------------------------------------------------------------ human review
# ------------------------------------------------------------------ human approval workflow
# DRAFT -> PENDING_REVIEW -> APPROVED (locked) | REJECTED (closed) | CHANGES_REQUESTED -> (edit) -> PENDING_REVIEW
# A second officer may also review a DRAFT directly (submission is optional; the four-eyes rule still applies).
# Four-eyes: the reviewer can never be the person who generated or last edited/submitted the draft.
EDITABLE = ("DRAFT", "CHANGES_REQUESTED")
REVIEWABLE = ("DRAFT", "PENDING_REVIEW")
REVIEW_DECISIONS = ("APPROVED", "REJECTED", "CHANGES_REQUESTED")


def _report(db: Database, report_id: str) -> dict:
    rep = db[C.AI_REPORTS].find_one({"_id": oid(report_id, "Report")})
    if not rep:
        raise NotFoundError("Report not found.")
    return rep


def _event(rep: dict, user: dict, action: str, note: str | None = None, **extra) -> dict:
    return {"at": utcnow(), "by": user["email"], "by_name": user.get("full_name"), "role": user.get("role"), "action": action,
            "note": note, "from_status": rep.get("review_status"), **extra}


def edit_report(db: Database, report_id: str, content: str, reason: str, user: dict) -> dict:
    rep = _report(db, report_id)
    if rep.get("review_status") not in EDITABLE:
        raise BusinessRuleError(f"A report that is {rep.get('review_status', '').replace('_', ' ').lower()} can't be edited.", code="REPORT_LOCKED")
    current = rep.get("content_reviewed") or rep["content"]
    if content.strip() == current.strip():
        raise BusinessRuleError("No changes to save.")
    version = len(rep.get("versions") or []) + 2  # v1 is the AI output
    db[C.AI_REPORTS].update_one({"_id": rep["_id"]}, {
        "$set": {"content_reviewed": content, "edited_by_human": True, "last_edited_by": user["email"], "updated_at": utcnow()},
        "$push": {"versions": {"version": version, "content": content, "edited_by": user["email"], "at": utcnow(), "reason": reason},
                  "workflow": _event(rep, user, "EDITED", reason, version=version)}})
    audit_service.record(db, action="AI_REPORT_EDITED", actor=user, entity_type="ai_report", entity_id=rep["_id"], details={"version": version, "reason": reason})
    return serialize(db[C.AI_REPORTS].find_one({"_id": rep["_id"]}))


def submit_report(db: Database, report_id: str, note: str | None, user: dict) -> dict:
    rep = _report(db, report_id)
    if rep.get("review_status") not in EDITABLE:
        raise BusinessRuleError("Only drafts or reports returned for changes can be submitted for approval.", code="INVALID_TRANSITION")
    db[C.AI_REPORTS].update_one({"_id": rep["_id"]}, {
        "$set": {"review_status": "PENDING_REVIEW", "submitted_by": user["email"], "submitted_at": utcnow()},
        "$push": {"workflow": _event(rep, user, "SUBMITTED", note)}})
    audit_service.record(db, action="AI_REPORT_SUBMITTED", actor=user, entity_type="ai_report", entity_id=rep["_id"], details={"note": note})
    return serialize(db[C.AI_REPORTS].find_one({"_id": rep["_id"]}))


def review_report(db: Database, report_id: str, decision: str, notes: str, edited_content: str | None, user: dict) -> dict:
    rep = _report(db, report_id)
    if decision not in REVIEW_DECISIONS:
        raise BusinessRuleError("Unknown decision.")
    status = rep.get("review_status")
    if status in ("APPROVED", "REJECTED"):
        raise BusinessRuleError(f"This report was already {status.lower()} and is locked.", code="REPORT_LOCKED")
    if status not in REVIEWABLE:
        raise BusinessRuleError("This report was returned for changes. The author must edit and resubmit it before it can be reviewed.",
                                code="INVALID_TRANSITION")
    if not notes or len(notes.strip()) < 5:
        raise BusinessRuleError("Reviewer notes are required (at least 5 characters).", code="NOTES_REQUIRED")
    notes = notes.strip()
    authors = {rep.get("created_by"), rep.get("submitted_by"), rep.get("last_edited_by")} - {None}
    if user["email"] in authors:
        raise BusinessRuleError("Four-eyes rule: you generated, edited or submitted this report, so another compliance officer must review it.",
                                code="FOUR_EYES_REQUIRED")
    if decision == "APPROVED" and not (rep.get("grounding") or {}).get("grounded", True) and len(notes.strip()) < 20:
        raise BusinessRuleError("The grounding check flagged unverified values. Explain in at least 20 characters why the report is still correct.",
                                code="GROUNDING_JUSTIFICATION_REQUIRED")
    update = {"review_status": decision, "reviewed_by": user["email"], "reviewed_by_name": user.get("full_name"), "reviewed_by_role": user.get("role"),
              "reviewed_at": utcnow(), "review_notes": notes}
    push = {"workflow": _event(rep, user, decision, notes)}
    if edited_content and edited_content.strip() != (rep.get("content_reviewed") or rep["content"]).strip():
        version = len(rep.get("versions") or []) + 2
        update |= {"content_reviewed": edited_content, "edited_by_human": True}
        push["versions"] = {"version": version, "content": edited_content, "edited_by": user["email"], "at": utcnow(), "reason": "Reviewer edit"}
    if decision == "APPROVED":
        final = update.get("content_reviewed") or rep.get("content_reviewed") or rep["content"]
        update |= {"approved_content_sha256": hashlib.sha256(final.encode()).hexdigest(), "locked": True}
    # Compare-and-set on the status read above: a second click or a second reviewer acting at the same time
    # finds the status already changed and is refused, so a report is never reviewed twice.
    res = db[C.AI_REPORTS].update_one({"_id": rep["_id"], "review_status": status, "locked": {"$ne": True}}, {"$set": update, "$push": push})
    if res.modified_count != 1:
        raise ConflictError("Someone else reviewed this report a moment ago. Reload to see the decision.", code="ALREADY_REVIEWED")
    audit_service.record(db, action=f"AI_REPORT_{decision}", actor=user, entity_type="ai_report", entity_id=rep["_id"],
                         details={"notes": notes, "from_status": status, "content_edited_by_reviewer": "versions" in push,
                                  "approved_content_sha256": update.get("approved_content_sha256")})
    if rep.get("alert_id"):
        db[C.AML_ALERTS].update_one({"_id": rep["alert_id"]}, {"$push": {"history": {"at": utcnow(), "by": user["email"], "action": f"AI_REPORT_{decision}",
                                                                                    "note": f"{rep['title']}: {notes}"}}})
    return serialize(db[C.AI_REPORTS].find_one({"_id": rep["_id"]}))
