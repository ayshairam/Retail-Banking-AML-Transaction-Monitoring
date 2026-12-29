"""Tests for the second improvement round: Spark status, ML evaluation, report approval workflow,
evidence uploads, audit hash chain, session controls and streaming."""
import base64
import json
import time
from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app.database import collections as C
from app.services import audit_service, spark_service
from app.streaming.processor import BURST_TXNS, FAN_IN_SENDERS, Detectors
from app.utils.helpers import utcnow

from .conftest import auth, deposit, login, make_staff, register_customer


def _code(r):
    return (r.json().get("error") or {}).get("code")


def _jti(token: str) -> str:
    body = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))["jti"]


# ------------------------------------------------------------------ 1. Spark ETL
def test_spark_status_and_unavailable_error(client, officer, monkeypatch):
    r = client.get("/api/data/spark/status", headers=officer)
    assert r.status_code == 200 and "available" in r.json() and "problems" in r.json()
    monkeypatch.setattr(spark_service, "status", lambda: {"available": False, "problems": ["Java was not found."]})
    r = client.post("/api/data/spark/run?dataset=anything.csv", headers=officer)
    assert r.status_code == 503 and _code(r) == "SPARK_UNAVAILABLE" and "Java" in r.json()["error"]["message"]


def test_spark_requires_etl_permission(client, employee):
    assert client.get("/api/data/spark/status", headers=employee).status_code == 403


# ------------------------------------------------------------------ 2. ML evaluation
def test_ml_evaluation_reproduces_saved_metrics(client, officer):
    r = client.get("/api/ml/evaluation", headers=officer)
    assert r.status_code == 200, r.text
    body = r.json()
    off = body["offline"]
    clf = off["transaction_risk_classifier"]
    assert 0.5 < clf["roc_auc"] <= 1 and len(clf["roc_curve"]) > 5 and len(clf["threshold_table"]) >= 5
    assert off["monthly_outflow_regressor"]["mae"] > 0 and off["customer_segmentation"]["clusters"]
    # the re-scored test split must reproduce the metrics saved at training time (no invented numbers)
    saved = json.load(open("app/ml_models/artifacts/metrics.json"))
    sel = saved["transaction_risk_classifier"]
    assert abs(clf["roc_auc"] - sel["candidates"][sel["selected_algorithm"]]["roc_auc"]) < 1e-3
    assert clf["test_rows"] == sel["test_rows"]
    assert "live_feedback" in body and "drift" in body


def test_ml_evaluation_is_staff_only(client, customer):
    assert client.get("/api/ml/evaluation", headers=customer["h"]).status_code == 403


# ------------------------------------------------------------------ 3. human approval of AI reports
def _report(db, created_by: str, grounded: bool = True) -> str:
    return str(db[C.AI_REPORTS].insert_one({
        "title": "Test investigation report", "kind": "INVESTIGATION", "content": "## Summary\nSynthetic test content for the workflow.",
        "model": "test-model", "prompt_version": "t1", "created_by": created_by, "created_at": utcnow(), "review_status": "DRAFT",
        "grounding": {"grounded": grounded}, "versions": [], "workflow": []}).inserted_id)


def test_report_approval_workflow_with_four_eyes(client, db):
    author_email, reviewer_email = make_staff(db, "COMPLIANCE_OFFICER"), make_staff(db, "COMPLIANCE_OFFICER")
    author, reviewer = auth(login(client, author_email)), auth(login(client, reviewer_email))
    rid = _report(db, author_email)

    # not approved yet: cannot be archived
    assert _code(client.post(f"/api/reports/ai/{rid}/archive", headers=reviewer)) == "NOT_APPROVED"
    pdf = client.get(f"/api/reports/ai/{rid}/download?fmt=md", headers=author)
    assert "[DRAFT - NOT APPROVED]" in pdf.text

    # author edits (versioned) and submits
    r = client.put(f"/api/ai/reports/{rid}/content", headers=author, json={"content": "## Summary\nEdited by the analyst after checking.", "reason": "Fixed wording"})
    assert r.status_code == 200 and r.json()["versions"][0]["version"] == 2
    assert client.post(f"/api/ai/reports/{rid}/submit", headers=author, json={"note": "Ready"}).json()["review_status"] == "PENDING_REVIEW"
    # pending reports can't be edited
    assert _code(client.put(f"/api/ai/reports/{rid}/content", headers=author, json={"content": "x" * 30, "reason": "late edit"})) == "REPORT_LOCKED"

    # four-eyes: the author cannot approve their own report
    r = client.put(f"/api/ai/reports/{rid}/review", headers=author, json={"decision": "APPROVED", "notes": "Self approval"})
    assert _code(r) == "FOUR_EYES_REQUIRED"

    # a second officer requests changes, the author resubmits, the reviewer approves
    r = client.put(f"/api/ai/reports/{rid}/review", headers=reviewer, json={"decision": "CHANGES_REQUESTED", "notes": "Add the source of funds"})
    assert r.json()["review_status"] == "CHANGES_REQUESTED"
    client.put(f"/api/ai/reports/{rid}/content", headers=author, json={"content": "## Summary\nEdited again with source of funds.", "reason": "Added SoF"})
    client.post(f"/api/ai/reports/{rid}/submit", headers=author, json={})
    r = client.put(f"/api/ai/reports/{rid}/review", headers=reviewer, json={"decision": "APPROVED", "notes": "Checked against the case file"})
    rep = r.json()
    assert rep["review_status"] == "APPROVED" and rep["locked"] and len(rep["approved_content_sha256"]) == 64

    # approved reports are locked and can be archived
    assert _code(client.put(f"/api/ai/reports/{rid}/review", headers=reviewer, json={"decision": "REJECTED", "notes": "Changed mind"})) == "REPORT_LOCKED"
    assert client.post(f"/api/reports/ai/{rid}/archive", headers=reviewer).status_code == 200
    actions = {a["action"] for a in db[C.AUDIT_LOGS].find({"entity_id": rid})}
    assert {"AI_REPORT_EDITED", "AI_REPORT_SUBMITTED", "AI_REPORT_CHANGES_REQUESTED", "AI_REPORT_APPROVED", "REPORT_ARCHIVED"} <= actions


def test_ungrounded_report_needs_justification(client, db):
    author_email = make_staff(db, "EMPLOYEE")
    author, reviewer = auth(login(client, author_email)), auth(login(client, make_staff(db, "COMPLIANCE_OFFICER")))
    rid = _report(db, author_email, grounded=False)
    client.post(f"/api/ai/reports/{rid}/submit", headers=author, json={})
    assert _code(client.put(f"/api/ai/reports/{rid}/review", headers=reviewer, json={"decision": "APPROVED", "notes": "ok fine"})) == "GROUNDING_JUSTIFICATION_REQUIRED"
    r = client.put(f"/api/ai/reports/{rid}/review", headers=reviewer, json={"decision": "APPROVED", "notes": "Amounts verified manually against the ledger"})
    assert r.json()["review_status"] == "APPROVED"


def test_analyst_cannot_review_reports(client, db, employee):
    rid = _report(db, "someone@test.sentinelbank")
    db[C.AI_REPORTS].update_one({"_id": ObjectId(rid)}, {"$set": {"review_status": "PENDING_REVIEW"}})
    assert client.put(f"/api/ai/reports/{rid}/review", headers=employee, json={"decision": "APPROVED", "notes": "not allowed"}).status_code == 403


# ------------------------------------------------------------------ 4. evidence uploads
def _case(client, officer, employee):
    c = register_customer(client, income=300_000)
    deposit(client, c, 900_000, description="Large cash deposit")
    alert = client.get("/api/aml/alerts?page_size=100", headers=officer).json()["items"]
    alert = next(a for a in alert if a.get("customer_email") == c["email"] or a.get("account_number") == c["account"]["account_number"])
    r = client.post("/api/cases", headers=employee, json={"alert_ids": [alert["id"]]})
    assert r.status_code == 201, r.text
    return r.json()["case"]["id"]


PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def test_evidence_upload_download_and_integrity(client, db, officer, employee):
    cid = _case(client, officer, employee)
    up = lambda name, data, mime="application/octet-stream": client.post(  # noqa: E731
        f"/api/cases/{cid}/evidence/upload", headers=employee, files={"file": (name, data, mime)},
        data={"title": "Bank statement", "kind": "DOCUMENT", "description": "Statement provided by customer"})
    r = up("statement.pdf", PDF, "application/pdf")
    assert r.status_code == 201, r.text
    ev = r.json()["case"]["evidence"][-1]
    assert ev["file"]["sha256"] and ev["file"]["size"] == len(PDF)

    # content must match the extension, duplicates and unsupported types are refused
    assert up("fake.pdf", b"MZ\x90\x00 not a pdf").status_code == 422
    assert up("script.exe", b"MZ\x90\x00").status_code == 422
    assert up("statement-copy.pdf", PDF, "application/pdf").status_code == 422
    assert up("big.pdf", b"%PDF-" + b"0" * (10 * 1024 * 1024 + 10)).status_code in (413, 422)

    d = client.get(f"/api/cases/{cid}/evidence/{ev['id']}/download", headers=officer)
    assert d.status_code == 200 and d.content == PDF and d.headers["x-evidence-sha256"] == ev["file"]["sha256"]
    assert d.headers["x-content-type-options"] == "nosniff"

    # tampering with the stored hash makes the download refuse to serve the file
    db[C.AML_CASES].update_one({"_id": ObjectId(cid), "evidence.id": ev["id"]}, {"$set": {"evidence.$.file.sha256": "0" * 64}})
    d = client.get(f"/api/cases/{cid}/evidence/{ev['id']}/download", headers=officer)
    assert d.status_code == 409 and _code(d) == "INTEGRITY_CHECK_FAILED"
    assert db[C.AUDIT_LOGS].find_one({"entity_id": cid, "action": {"$regex": "INTEGRITY"}})


def test_customer_cannot_upload_evidence(client, customer, officer, employee):
    cid = _case(client, officer, employee)
    r = client.post(f"/api/cases/{cid}/evidence/upload", headers=customer["h"], files={"file": ("a.pdf", PDF, "application/pdf")},
                    data={"title": "x doc", "kind": "DOCUMENT", "description": "nope"})
    assert r.status_code == 403


# ------------------------------------------------------------------ 5. audit chain and security controls
def test_audit_chain_detects_tampering(client, db, officer):
    v = client.get("/api/admin/security/audit-verify", headers=officer).json()
    assert v["valid"] and v["checked"] > 0, v
    victim = db[C.AUDIT_LOGS].find_one({"seq": {"$exists": True}}, sort=[("seq", -1)])
    original = victim["details"]
    db[C.AUDIT_LOGS].update_one({"_id": victim["_id"]}, {"$set": {"details": {"tampered": True}}})
    try:
        bad = audit_service.verify_chain(db)
        assert not bad["valid"] and bad["first_problem"]["seq"] == victim["seq"]
    finally:
        db[C.AUDIT_LOGS].update_one({"_id": victim["_id"]}, {"$set": {"details": original}})
    assert audit_service.verify_chain(db)["valid"]


def test_session_idle_timeout_and_revocation(client, db):
    email = make_staff(db, "EMPLOYEE")
    token = login(client, email)
    h = auth(token)
    assert client.get("/api/me/sessions", headers=h).status_code == 200
    db[C.USER_SESSIONS].update_one({"jti": _jti(token)}, {"$set": {"last_seen_at": datetime.now(timezone.utc) - timedelta(hours=2)}})
    r = client.get("/api/me/sessions", headers=h)
    assert r.status_code == 401 and _code(r) == "SESSION_IDLE"

    # an admin can revoke a specific session
    token2 = login(client, email)
    admin = auth(login(client, make_staff(db, "ADMIN")))
    assert client.post(f"/api/admin/security/sessions/{_jti(token2)}/revoke", headers=admin).status_code == 200
    r = client.get("/api/me/sessions", headers=auth(token2))
    assert r.status_code == 401 and _code(r) == "TOKEN_REVOKED"


def test_sign_out_everywhere(client, db):
    email = make_staff(db, "EMPLOYEE")
    t1, t2 = login(client, email), login(client, email)
    uid = str(db[C.USERS].find_one({"email": email})["_id"])
    admin = auth(login(client, make_staff(db, "ADMIN")))
    assert client.post(f"/api/admin/users/{uid}/sign-out-everywhere", headers=admin).status_code == 200
    for t in (t1, t2):
        assert client.get("/api/me/sessions", headers=auth(t)).status_code == 401


def test_access_denied_is_audited(client, db, customer):
    assert client.get("/api/admin/overview", headers=customer["h"]).status_code == 403
    assert db[C.AUDIT_LOGS].find_one({"action": "ACCESS_DENIED", "actor_email": customer["email"]})


def test_security_headers(client):
    r = client.get("/api/health")
    assert "frame-ancestors 'none'" in r.headers.get("content-security-policy", "")
    assert r.headers.get("permissions-policy")


# ------------------------------------------------------------------ 7. streaming
def test_detectors_fan_in_and_burst():
    d, now = Detectors(), datetime.now(timezone.utc)
    sigs = []
    for i in range(FAN_IN_SENDERS):
        sigs += d.observe({"type": "TRANSFER", "account_number": f"S{i}", "counterparty_account_number": "TARGET", "amount": 100, "reference": f"R{i}"},
                          now + timedelta(minutes=i))
    assert [s["kind"] for s in sigs] == ["FAN_IN"] and sigs[0]["account_number"] == "TARGET"
    sigs = []
    for i in range(BURST_TXNS):
        sigs += d.observe({"type": "PAYMENT", "account_number": "BUSY", "amount": 10, "reference": f"P{i}"}, now + timedelta(seconds=i))
    assert [s["kind"] for s in sigs] == ["BURST"]
    # outside the window nothing fires
    d2 = Detectors()
    out = []
    for i in range(BURST_TXNS):
        out += d2.observe({"type": "PAYMENT", "account_number": "SLOW", "amount": 10, "reference": f"S{i}"}, now + timedelta(minutes=5 * i))
    assert out == []


def test_stream_processor_sees_new_transactions(client, officer, customer):
    st = client.get("/api/stream/status", headers=officer).json()
    assert st["running"], st
    before = st.get("processed_since_start", 0)
    assert deposit(client, customer, 2_500, description="stream test").status_code == 201
    for _ in range(40):
        st = client.get("/api/stream/status", headers=officer).json()
        if st["processed_since_start"] > before:
            break
        time.sleep(0.25)
    assert st["processed_since_start"] > before, st
    assert client.get("/api/stream/windows?minutes=60", headers=officer).status_code == 200
    assert client.get("/api/stream/signals", headers=officer).status_code == 200


def test_stream_is_staff_only(client, customer):
    assert client.get("/api/stream/status", headers=customer["h"]).status_code == 403
    assert client.get("/api/stream/events", headers=customer["h"]).status_code == 403


def test_spark_only_offers_transaction_files(tmp_path, monkeypatch):
    (tmp_path / "customers.csv").write_text("customer_ref,occupation\nC1,Engineer\n")
    (tmp_path / "txns.csv").write_text("txn_id,timestamp,type,amount,currency,channel,country\nT1,2026-01-01T10:00:00,DEPOSIT,10,INR,WEB,IN\n")
    monkeypatch.setattr(spark_service, "raw_dir", lambda: tmp_path)
    assert [d["name"] for d in spark_service.datasets()] == ["txns.csv"]
    assert "txn_id" in spark_service.missing_columns(tmp_path / "customers.csv")


def test_stream_processor_survives_collection_drop(client, db, officer, customer):
    """seed_demo --reset drops the database, which invalidates the change stream; the processor must reopen it."""
    db[C.TRANSACTIONS].drop()
    time.sleep(2.5)
    before = client.get("/api/stream/status", headers=officer).json()["processed_since_start"]
    assert deposit(client, customer, 1_500, description="after drop").status_code == 201
    for _ in range(40):
        st = client.get("/api/stream/status", headers=officer).json()
        if st["processed_since_start"] > before:
            break
        time.sleep(0.25)
    assert st["processed_since_start"] > before and st["connected"], st


# ------------------------------------------------------------------ human oversight: review a draft directly
def _officers(client, db):
    author_email = make_staff(db, "COMPLIANCE_OFFICER")
    return author_email, auth(login(client, author_email)), make_staff(db, "COMPLIANCE_OFFICER")


def test_approve_draft_with_edits_persists_reviewer_and_keeps_original(client, db):
    author_email, author, reviewer_email = _officers(client, db)
    reviewer = auth(login(client, reviewer_email))
    rid = _report(db, author_email)
    original = db[C.AI_REPORTS].find_one({"_id": ObjectId(rid)})["content"]
    r = client.put(f"/api/ai/reports/{rid}/review", headers=reviewer,
                   json={"decision": "APPROVED", "notes": "Figures checked against the ledger", "edited_content": "## Summary\nCorrected by the reviewer."})
    assert r.status_code == 200, r.text
    doc = db[C.AI_REPORTS].find_one({"_id": ObjectId(rid)})
    assert doc["review_status"] == "APPROVED" and doc["locked"] and doc["reviewed_by"] == reviewer_email
    assert doc["reviewed_at"] and doc["review_notes"] == "Figures checked against the ledger"
    assert doc["content"] == original  # the AI draft is preserved
    assert doc["content_reviewed"] == "## Summary\nCorrected by the reviewer." and doc["versions"][-1]["edited_by"] == reviewer_email
    log = db[C.AUDIT_LOGS].find_one({"entity_id": rid, "action": "AI_REPORT_APPROVED"})
    assert log and log["actor_email"] == reviewer_email and log["details"]["from_status"] == "DRAFT" and log["details"]["content_edited_by_reviewer"]
    # the list shows the final status
    items = client.get("/api/ai/reports?review_status=APPROVED&page_size=100", headers=reviewer).json()["items"]
    assert any(i["id"] == rid for i in items)
    # no second decision on an approved report
    for decision in ("APPROVED", "REJECTED"):
        again = client.put(f"/api/ai/reports/{rid}/review", headers=reviewer, json={"decision": decision, "notes": "second attempt"})
        assert again.status_code == 422 and _code(again) == "REPORT_LOCKED"
    assert db[C.AUDIT_LOGS].count_documents({"entity_id": rid, "action": {"$in": ["AI_REPORT_APPROVED", "AI_REPORT_REJECTED"]}}) == 1


def test_reject_draft(client, db):
    author_email, _, reviewer_email = _officers(client, db)
    reviewer = auth(login(client, reviewer_email))
    rid = _report(db, author_email)
    r = client.put(f"/api/ai/reports/{rid}/review", headers=reviewer, json={"decision": "REJECTED", "notes": "Wrong customer referenced"})
    assert r.status_code == 200 and r.json()["review_status"] == "REJECTED"
    doc = db[C.AI_REPORTS].find_one({"_id": ObjectId(rid)})
    assert doc["reviewed_by"] == reviewer_email and doc["review_notes"] == "Wrong customer referenced" and "content_reviewed" not in doc
    assert _code(client.put(f"/api/ai/reports/{rid}/review", headers=reviewer, json={"decision": "APPROVED", "notes": "changed my mind"})) == "REPORT_LOCKED"
    assert _code(client.put(f"/api/ai/reports/{rid}/content", headers=reviewer, json={"content": "x" * 30, "reason": "edit after reject"})) == "REPORT_LOCKED"


def test_review_requires_notes(client, db):
    author_email, _, reviewer_email = _officers(client, db)
    reviewer = auth(login(client, reviewer_email))
    rid = _report(db, author_email)
    for notes in ("", "   ", "ok"):
        r = client.put(f"/api/ai/reports/{rid}/review", headers=reviewer, json={"decision": "APPROVED", "notes": notes})
        assert r.status_code == 422, (notes, r.text)
    assert client.put(f"/api/ai/reports/{rid}/review", headers=reviewer, json={"decision": "APPROVED"}).status_code == 422
    assert db[C.AI_REPORTS].find_one({"_id": ObjectId(rid)})["review_status"] == "DRAFT"


def test_review_authorization(client, db, employee, customer):
    author_email, author, _ = _officers(client, db)
    rid = _report(db, author_email)
    body = {"decision": "APPROVED", "notes": "Looks fine to me"}
    assert client.put(f"/api/ai/reports/{rid}/review", headers=employee, json=body).status_code == 403
    assert client.put(f"/api/ai/reports/{rid}/review", headers=customer["h"], json=body).status_code == 403
    assert client.put(f"/api/ai/reports/{rid}/review", json=body).status_code == 401
    assert _code(client.put(f"/api/ai/reports/{rid}/review", headers=author, json=body)) == "FOUR_EYES_REQUIRED"
    # an admin counts as a second reviewer
    admin = auth(login(client, make_staff(db, "ADMIN")))
    assert client.put(f"/api/ai/reports/{rid}/review", headers=admin, json=body).json()["review_status"] == "APPROVED"


def test_concurrent_review_is_applied_once(client, db):
    """Two reviewers who loaded the report at the same time: the second write is refused, not applied twice."""
    from app.services.ai import ai_service
    author_email, _, r1 = _officers(client, db)
    r2 = make_staff(db, "COMPLIANCE_OFFICER")
    rid = _report(db, author_email)
    u1, u2 = db[C.USERS].find_one({"email": r1}), db[C.USERS].find_one({"email": r2})
    real_find = ai_service._report
    stale = real_find(db, rid)
    ai_service.review_report(db, rid, "APPROVED", "First reviewer approves", None, u1)
    ai_service._report = lambda *_: stale  # second reviewer still holds the DRAFT they loaded earlier
    try:
        import pytest
        with pytest.raises(Exception) as exc:
            ai_service.review_report(db, rid, "REJECTED", "Second reviewer rejects", None, u2)
        assert getattr(exc.value, "code", "") == "ALREADY_REVIEWED"
    finally:
        ai_service._report = real_find
    assert db[C.AI_REPORTS].find_one({"_id": ObjectId(rid)})["review_status"] == "APPROVED"
