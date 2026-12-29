"""CBA platform extensions: customer insights & goals, network intelligence, monitoring,
AML command centre, case management and admin overview. All endpoints enforce roles server-side."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response
from pydantic import Field
from pymongo.database import Database

from app.core.deps import db_dep, require_permission, require_roles
from app.core.roles import Role
from app.schemas.common import StrictModel
from app.services import case_service, insights_service, intelligence_service, network_service
from app.services.account_service import customer_for_user

router = APIRouter(tags=["CBA intelligence"])
customer_only = require_roles(Role.CUSTOMER)
Priority = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


# ---------------------------------------------------------------- customer
class GoalCreate(StrictModel):
    name: str = Field(min_length=2, max_length=60)
    target_amount: float = Field(gt=0, le=1_000_000_000)
    account_id: str
    target_date: date | None = None


@router.get("/me/insights")
def my_insights(user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    return insights_service.customer_insights(db, customer_for_user(db, user))


@router.get("/me/goals")
def my_goals(user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    return insights_service.list_goals(db, customer_for_user(db, user))


@router.post("/me/goals", status_code=201)
def add_goal(body: GoalCreate, user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    return insights_service.create_goal(db, customer_for_user(db, user), body.name, body.target_amount, body.account_id, body.target_date)


@router.delete("/me/goals/{goal_id}")
def remove_goal(goal_id: str, user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    insights_service.delete_goal(db, customer_for_user(db, user), goal_id)
    return {"message": "Goal removed."}


# ---------------------------------------------------------------- staff intelligence
@router.get("/network/candidates")
def network_candidates(user: dict = Depends(require_permission("customers:read")), db: Database = Depends(db_dep)):
    return network_service.network_candidates(db)


@router.get("/network/customers/{customer_id}")
def network_graph(customer_id: str, days: int = Query(180, ge=7, le=730), depth: int = Query(1, ge=1, le=2),
                  user: dict = Depends(require_permission("customers:read")), db: Database = Depends(db_dep)):
    return network_service.customer_graph(db, customer_id, days=days, depth=depth)


@router.get("/monitoring/feed")
def monitoring_feed(since: datetime | None = None, level: str | None = None, type: str | None = None, flagged_only: bool = False,
                    q: str | None = Query(None, max_length=60), limit: int = Query(50, ge=1, le=200),
                    user: dict = Depends(require_permission("transactions:read_all")), db: Database = Depends(db_dep)):
    return intelligence_service.monitoring_feed(db, since=since, level=level, txn_type=type, flagged_only=flagged_only, q=q, limit=limit)


@router.get("/analytics/command-centre")
def command_centre(days: int = Query(30, ge=7, le=365), user: dict = Depends(require_permission("analytics:read")),
                   db: Database = Depends(db_dep)):
    return intelligence_service.command_centre(db, days)


@router.get("/admin/overview")
def admin_overview(user: dict = Depends(require_roles(Role.ADMIN)), db: Database = Depends(db_dep)):
    return intelligence_service.admin_overview(db)


# ---------------------------------------------------------------- cases
class CaseCreate(StrictModel):
    alert_ids: list[str] = Field(min_length=1, max_length=20)
    title: str | None = Field(default=None, max_length=160)
    priority: Priority | None = None
    description: str | None = Field(default=None, max_length=2000)


class CaseStatus(StrictModel):
    status: Literal["INVESTIGATING", "ESCALATED", "PENDING_DECISION"]
    note: str = Field(min_length=3, max_length=1000)


class CaseResolve(StrictModel):
    outcome: Literal["NO_FURTHER_ACTION", "SUSPICIOUS_MATTER_REPORTED", "ACCOUNT_RESTRICTED", "CUSTOMER_EXITED", "REFERRED_EXTERNALLY"]
    rationale: str = Field(min_length=10, max_length=2000)


class CaseNote(StrictModel):
    text: str = Field(min_length=1, max_length=2000)


class CaseEvidence(StrictModel):
    title: str = Field(min_length=2, max_length=120)
    kind: Literal["DOCUMENT", "TRANSACTION", "COMMUNICATION", "EXTERNAL_CHECK", "OTHER"]
    description: str = Field(min_length=3, max_length=2000)
    reference: str | None = Field(default=None, max_length=120)


class CaseAssign(StrictModel):
    assignee_id: str | None = None


class CasePriority(StrictModel):
    priority: Priority


class CaseLink(StrictModel):
    alert_ids: list[str] = Field(min_length=1, max_length=20)


staff_cases = require_permission("alerts:comment")


@router.get("/cases")
def list_cases(status: str | None = None, priority: str | None = None, assigned: str | None = None, q: str | None = Query(None, max_length=60),
               page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), user: dict = Depends(require_permission("alerts:read")),
               db: Database = Depends(db_dep)):
    return case_service.list_cases(db, status=status, priority=priority, assigned=assigned, q=q, page=page, page_size=page_size, viewer=user)


@router.post("/cases", status_code=201)
def create_case(body: CaseCreate, user: dict = Depends(staff_cases), db: Database = Depends(db_dep)):
    return case_service.create_case(db, alert_ids=body.alert_ids, title=body.title, priority=body.priority, description=body.description, actor=user)


@router.get("/cases/{case_id}")
def get_case(case_id: str, user: dict = Depends(require_permission("alerts:read")), db: Database = Depends(db_dep)):
    return case_service.case_detail(db, case_id)


@router.put("/cases/{case_id}/assign")
def assign_case(case_id: str, body: CaseAssign, user: dict = Depends(staff_cases), db: Database = Depends(db_dep)):
    return case_service.assign(db, case_id, body.assignee_id, user)


@router.put("/cases/{case_id}/priority")
def case_priority(case_id: str, body: CasePriority, user: dict = Depends(staff_cases), db: Database = Depends(db_dep)):
    return case_service.set_priority(db, case_id, body.priority, user)


@router.put("/cases/{case_id}/status")
def case_status(case_id: str, body: CaseStatus, user: dict = Depends(staff_cases), db: Database = Depends(db_dep)):
    return case_service.change_status(db, case_id, body.status, body.note, user)


@router.post("/cases/{case_id}/notes", status_code=201)
def case_note(case_id: str, body: CaseNote, user: dict = Depends(staff_cases), db: Database = Depends(db_dep)):
    return case_service.add_note(db, case_id, body.text, user)


@router.post("/cases/{case_id}/evidence/upload", status_code=201)
async def case_evidence_upload(case_id: str, file: UploadFile = File(...), title: str = Form(..., min_length=2, max_length=120),
                               kind: Literal["DOCUMENT", "TRANSACTION", "COMMUNICATION", "EXTERNAL_CHECK", "OTHER"] = Form("DOCUMENT"),
                               description: str = Form(..., min_length=3, max_length=2000),
                               user: dict = Depends(staff_cases), db: Database = Depends(db_dep)):
    """Attach a document (PDF, image, Office, CSV, text, e-mail; max 10 MB). Type is checked by signature and the SHA-256 is recorded."""
    from app.core import rate_limit
    rate_limit.check(f"evidence-upload:{user['_id']}", 20)
    data = await file.read(case_service.MAX_EVIDENCE_BYTES + 1)
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(case_service.upload_evidence, db, case_id, filename=file.filename or "", data=data, title=title, kind=kind,
                                   description=description, actor=user)


@router.get("/cases/{case_id}/evidence/{evidence_id}/download")
def case_evidence_download(case_id: str, evidence_id: str, user: dict = Depends(require_permission("alerts:read")), db: Database = Depends(db_dep)):
    meta, data, ok = case_service.evidence_file(db, case_id, evidence_id, user)
    if not ok:
        from app.core.exceptions import AppError
        raise AppError("The stored file no longer matches the hash recorded at upload. It has not been served.", code="INTEGRITY_CHECK_FAILED", status_code=409)
    safe = meta["filename"].replace('"', "")
    return Response(data, media_type=meta["content_type"], headers={
        "Content-Disposition": f'attachment; filename="{safe}"', "X-Content-Type-Options": "nosniff", "X-Evidence-SHA256": meta["sha256"],
        "Cache-Control": "no-store"})


@router.post("/cases/{case_id}/evidence", status_code=201)
def case_evidence(case_id: str, body: CaseEvidence, user: dict = Depends(staff_cases), db: Database = Depends(db_dep)):
    return case_service.add_evidence(db, case_id, title=body.title, kind=body.kind, description=body.description, reference=body.reference, actor=user)


@router.post("/cases/{case_id}/alerts")
def case_link(case_id: str, body: CaseLink, user: dict = Depends(staff_cases), db: Database = Depends(db_dep)):
    return case_service.link_alerts(db, case_id, body.alert_ids, user)


@router.post("/cases/{case_id}/resolve")
def case_resolve(case_id: str, body: CaseResolve, user: dict = Depends(require_permission("cases:manage")), db: Database = Depends(db_dep)):
    return case_service.resolve(db, case_id, body.outcome, body.rationale, user)
