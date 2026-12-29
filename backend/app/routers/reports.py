"""Downloadable reports: AI reports (Markdown/PDF) and archived report files in S3/local storage."""
import io
import re

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pymongo.database import Database
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.core.deps import db_dep, require_permission
from app.core.exceptions import NotFoundError
from app.database import collections as C
from app.services import audit_service, storage_service
from app.utils.helpers import oid, serialize, utcnow

router = APIRouter(prefix="/reports", tags=["Reports"])


def _md_to_pdf(title: str, md: str, footer: str) -> bytes:
    st = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title=title)
    story = [Paragraph(f"<b>CBA – Commonwealth Bank Australia</b> — {title}", st["Title"])]
    for line in md.splitlines():
        line = line.strip()
        esc = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        esc = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc)
        if not line:
            story.append(Spacer(1, 2 * mm))
        elif line.startswith("## ") or line.startswith("# "):
            story.append(Paragraph(esc.lstrip("# "), st["Heading2"]))
        elif line.startswith("|"):
            if set(line) <= set("|-: "):
                continue
            story.append(Paragraph(" &nbsp;|&nbsp; ".join(c.strip() for c in esc.strip("|").split("|")), st["BodyText"]))
        elif line.startswith(("- ", "* ")):
            story.append(Paragraph("• " + esc[2:], st["BodyText"]))
        else:
            story.append(Paragraph(esc, st["BodyText"]))
    story += [Spacer(1, 6 * mm), Paragraph(footer, st["Italic"])]
    doc.build(story)
    return buf.getvalue()


@router.get("/ai/{report_id}/download")
def download_ai_report(report_id: str, fmt: str = "pdf", user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    rep = db[C.AI_REPORTS].find_one({"_id": oid(report_id, "Report")})
    if not rep:
        raise NotFoundError("Report not found.")
    content = rep.get("content_reviewed") or rep["content"]
    approved = rep.get("review_status") == "APPROVED"
    footer = (("" if approved else "DRAFT - NOT APPROVED. ") + f"AI-generated draft ({rep['model']}, prompt {rep['prompt_version']}) created {rep['created_at']:%d %b %Y %H:%M} UTC by {rep['created_by']}. "
              f"Review status: {rep['review_status']}" + (f" by {rep.get('reviewed_by')}" if rep.get("reviewed_by") else "") +
              ". AI output must be verified by a human before use.")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", rep["title"]).strip("_").lower()
    audit_service.record(db, action="AI_REPORT_DOWNLOADED", actor=user, entity_type="ai_report", entity_id=rep["_id"], details={"format": fmt})
    if fmt == "md":
        return Response(f"# {'' if approved else '[DRAFT - NOT APPROVED] '}{rep['title']}\n\n{content}\n\n---\n_{footer}_\n", media_type="text/markdown",
                        headers={"Content-Disposition": f'attachment; filename="{slug}.md"'})
    title = rep["title"] if approved else f"[DRAFT - NOT APPROVED] {rep['title']}"
    return Response(_md_to_pdf(title, content, footer), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{slug}.pdf"'})


@router.post("/ai/{report_id}/archive")
def archive_ai_report(report_id: str, user: dict = Depends(require_permission("ai:review_reports")), db: Database = Depends(db_dep)):
    """Stores the reviewed PDF in S3 (or local storage when S3 is not configured)."""
    rep = db[C.AI_REPORTS].find_one({"_id": oid(report_id, "Report")})
    if not rep:
        raise NotFoundError("Report not found.")
    if rep.get("review_status") != "APPROVED":
        from app.core.exceptions import BusinessRuleError
        raise BusinessRuleError("Only approved reports can be archived as records.", code="NOT_APPROVED")
    content = rep.get("content_reviewed") or rep["content"]
    pdf = _md_to_pdf(rep["title"], content, f"Archived {utcnow():%d %b %Y %H:%M} UTC by {user['email']}. Review status: {rep['review_status']}.")
    stored = storage_service.save_bytes(f"reports/ai/{utcnow():%Y/%m}/{rep['_id']}.pdf", pdf, "application/pdf")
    db[C.AI_REPORTS].update_one({"_id": rep["_id"]}, {"$set": {"archive": stored}})
    db[C.REPORT_FILES].insert_one({"kind": "AI_REPORT", "ref_id": rep["_id"], "title": rep["title"], "stored": stored, "created_by": user["email"],
                                   "created_at": utcnow()})
    audit_service.record(db, action="REPORT_ARCHIVED", actor=user, entity_type="ai_report", entity_id=rep["_id"], details=stored)
    return stored


@router.get("/files")
def list_files(user: dict = Depends(require_permission("ai:reports")), db: Database = Depends(db_dep)):
    return {"storage": storage_service.storage_status(),
            "items": serialize(list(db[C.REPORT_FILES].find({}).sort("created_at", -1).limit(100)))}
