from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.deps import db_dep, require_permission
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/compliance")
def compliance(days: int = Query(30, ge=7, le=365), user: dict = Depends(require_permission("analytics:read")), db: Database = Depends(db_dep)):
    return analytics_service.compliance_overview(db, days)


@router.get("/risk")
def risk(days: int = Query(90, ge=7, le=365), user: dict = Depends(require_permission("analytics:read")), db: Database = Depends(db_dep)):
    return analytics_service.risk_analytics(db, days)
