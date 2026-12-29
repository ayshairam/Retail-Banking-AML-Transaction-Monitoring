from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import Field
from pymongo.database import Database

from app.core import rate_limit
from app.core.deps import db_dep, get_current_user, require_permission, require_roles
from app.core.roles import Role
from app.database import collections as C
from app.schemas.common import StrictModel
from app.services.ai import ai_service, ollama_client, prompts
from app.utils.helpers import oid, paginate, serialize

router = APIRouter(prefix="/ai", tags=["Generative AI"])


class ChatTurn(StrictModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(StrictModel):
    message: str = Field(min_length=2, max_length=1000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)


class RfiRequest(StrictModel):
    documents: str = Field(default="source of funds and purpose of the transaction", min_length=5, max_length=300)


class LabRequest(StrictModel):
    techniques: list[Literal["zero_shot", "few_shot", "role_based", "context_based"]] = Field(min_length=1, max_length=4)


class ReviewRequest(StrictModel):
    decision: Literal["APPROVED", "REJECTED", "CHANGES_REQUESTED"]
    notes: str = Field(min_length=5, max_length=2000)
    edited_content: str | None = Field(default=None, max_length=30000)


@router.get("/status")
def status(user: dict = Depends(get_current_user)):
    return {**ollama_client.status(), "prompt_version": prompts.PROMPT_VERSION}


@router.post("/chat")
def chat(body: ChatRequest, user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    rate_limit.check(f"ai-chat:{user['_id']}", 20)
    return ai_service.chat(db, user, body.message, [h.model_dump() for h in body.history])


@router.get("/chat/history")
def chat_history(limit: int = Query(20, ge=1, le=100), user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    return serialize(list(db[C.AI_CHATS].find({"user_id": user["_id"]}, {"sources": 0}).sort("created_at", -1).limit(limit)))


@router.post("/insights")
def insights(user: dict = Depends(require_roles(Role.CUSTOMER)), db: Database = Depends(db_dep)):
    return ai_service.customer_insights(db, user)


@router.post("/alerts/{alert_id}/investigation-report", status_code=201)
def investigation_report(alert_id: str, user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    rate_limit.check(f"ai-gen:{user['_id']}", 6)
    return ai_service.investigation_report(db, alert_id, user)


@router.post("/alerts/{alert_id}/rfi-letter", status_code=201)
def rfi_letter(alert_id: str, body: RfiRequest, user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    rate_limit.check(f"ai-gen:{user['_id']}", 6)
    return ai_service.rfi_letter(db, alert_id, body.documents, user)


@router.post("/reports/period", status_code=201)
def period_report(days: int = Query(30, ge=7, le=365), user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    rate_limit.check(f"ai-gen:{user['_id']}", 6)
    return ai_service.period_report(db, days, user)


@router.get("/reports")
def list_reports(kind: str | None = None, review_status: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                 user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    flt = {}
    if kind:
        flt["kind"] = kind
    if review_status:
        flt["review_status"] = review_status
    total = db[C.AI_REPORTS].count_documents(flt)
    items = list(db[C.AI_REPORTS].find(flt, {"prompt": 0, "content": 0, "content_reviewed": 0}).sort("created_at", -1)
                 .skip((page - 1) * page_size).limit(page_size))
    return {"items": serialize(items), **paginate(page, page_size, total)}


@router.get("/reports/{report_id}")
def get_report(report_id: str, user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    from app.core.exceptions import NotFoundError
    rep = db[C.AI_REPORTS].find_one({"_id": oid(report_id, "Report")})
    if not rep:
        raise NotFoundError("Report not found.")
    return serialize(rep)


@router.put("/reports/{report_id}/review")
def review(report_id: str, body: ReviewRequest, user: dict = Depends(require_permission("ai:review_reports")), db: Database = Depends(db_dep)):
    return ai_service.review_report(db, report_id, body.decision, body.notes, body.edited_content, user)


class EditRequest(StrictModel):
    content: str = Field(min_length=20, max_length=30000)
    reason: str = Field(min_length=5, max_length=500)


class SubmitRequest(StrictModel):
    note: str | None = Field(default=None, max_length=1000)


@router.put("/reports/{report_id}/content")
def edit_report(report_id: str, body: EditRequest, user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    """Edit a draft (or a report returned for changes). Every edit is versioned."""
    return ai_service.edit_report(db, report_id, body.content, body.reason, user)


@router.post("/reports/{report_id}/submit")
def submit_report(report_id: str, body: SubmitRequest, user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    """Send a draft to a compliance officer for approval."""
    return ai_service.submit_report(db, report_id, body.note, user)


@router.get("/prompt-lab/{alert_id}")
def lab_preview(alert_id: str, user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    """Shows the exact prompts for each technique (no model call)."""
    return ai_service.lab_prompts(db, alert_id)


@router.post("/prompt-lab/{alert_id}")
def lab_run(alert_id: str, body: LabRequest, user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    rate_limit.check(f"ai-gen:{user['_id']}", 6)
    return ai_service.prompt_lab(db, alert_id, body.techniques, user)
