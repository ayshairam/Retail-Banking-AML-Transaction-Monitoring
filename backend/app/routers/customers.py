from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.deps import db_dep, require_permission
from app.schemas.banking import CustomerRiskUpdate
from app.services import customer_service

router = APIRouter(prefix="/customers", tags=["Customers (staff)"])


@router.get("")
def search(q: str | None = None, risk_level: str | None = None, kyc_status: str | None = None, page: int = Query(1, ge=1),
           page_size: int = Query(20, ge=1, le=100), user: dict = Depends(require_permission("customers:read")), db: Database = Depends(db_dep)):
    return customer_service.search(db, q, risk_level, kyc_status, page, page_size)


@router.get("/{customer_id}")
def detail(customer_id: str, user: dict = Depends(require_permission("customers:read")), db: Database = Depends(db_dep)):
    out = customer_service.detail(db, customer_id)
    _viewed(db, user, customer_id, "detail")
    return out


def _viewed(db: Database, user: dict, customer_id: str, view: str) -> None:
    """Data-access audit: who looked at which customer's record (at most once per user, customer and 10 minutes)."""
    from app.core import rate_limit
    from app.services import audit_service
    try:
        rate_limit.check(f"viewed:{user['_id']}:{customer_id}", 1, 600)
    except Exception:
        return
    audit_service.record(db, action="CUSTOMER_RECORD_VIEWED", actor=user, entity_type="customer", entity_id=customer_id, details={"view": view})


@router.get("/{customer_id}/risk-profile")
def risk_profile(customer_id: str, user: dict = Depends(require_permission("customers:read")), db: Database = Depends(db_dep)):
    out = customer_service.risk_profile(db, customer_id)
    _viewed(db, user, customer_id, "customer_360")
    return out


@router.put("/{customer_id}/risk-level")
def update_risk(customer_id: str, body: CustomerRiskUpdate, user: dict = Depends(require_permission("customers:update_risk")),
                db: Database = Depends(db_dep)):
    return customer_service.update_risk_level(db, customer_id, body.risk_level, body.reason, user)
