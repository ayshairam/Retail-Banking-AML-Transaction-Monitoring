"""AML alerts, rule configuration and location risk."""
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.deps import db_dep, require_permission
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.database import collections as C
from app.schemas.aml import AlertAssign, AlertComment, AlertStatusUpdate, LocationRiskUpsert, RuleCreate, RuleUpdate
from app.services import alert_service, audit_service
from app.services.aml.rules import RULE_TYPES
from app.utils.helpers import oid, serialize, utcnow

router = APIRouter(prefix="/aml", tags=["AML"])


# ------------------------------------------------------------------ alerts
@router.get("/assignees")
def assignees(user: dict = Depends(require_permission("alerts:read")), db: Database = Depends(db_dep)):
    """Active staff who can own an alert (name and role only)."""
    staff = db[C.USERS].find({"role": {"$in": ["EMPLOYEE", "COMPLIANCE_OFFICER", "ADMIN"]}, "is_active": True},
                             {"full_name": 1, "role": 1}).sort("full_name", 1)
    return [{"id": str(u["_id"]), "full_name": u["full_name"], "role": u["role"]} for u in staff]


@router.get("/alerts")
def list_alerts(status: str | None = None, severity: str | None = None, rule_code: str | None = None, assigned: str | None = None,
                q: str | None = None, date_from: datetime | None = None, date_to: datetime | None = None, customer_id: str | None = None,
                sort: str = "newest", page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                user: dict = Depends(require_permission("alerts:read")), db: Database = Depends(db_dep)):
    return alert_service.list_alerts(db, status=status, severity=severity, rule_code=rule_code, assigned=assigned, q=q, date_from=date_from,
                                     date_to=date_to, customer_id=customer_id, sort=sort, page=page, page_size=page_size, viewer=user)


@router.get("/alerts/export")
def export_alerts(status: str | None = None, severity: str | None = None, user: dict = Depends(require_permission("alerts:read")),
                  db: Database = Depends(db_dep)):
    import csv
    import io
    flt = {}
    if status:
        flt["status"] = {"$in": status.split(",")}
    if severity:
        flt["severity"] = {"$in": severity.split(",")}
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["alert_number", "created_at", "status", "severity", "risk_score", "customer", "customer_number", "account", "amount",
                "type", "rules", "reasons", "assigned_to", "sla_due_at"])
    for a in db[C.AML_ALERTS].find(flt).sort("created_at", -1).limit(10000):
        w.writerow([a["alert_number"], a["created_at"].isoformat(), a["status"], a["severity"], a["risk_score"], a["customer_name"],
                    a["customer_number"], a["account_number"], a["amount"], a["transaction_type"],
                    "; ".join(r["code"] for r in a["triggered_rules"]), "; ".join(a["alert_reasons"]), a.get("assigned_to_name") or "",
                    a["sla_due_at"].isoformat()])
    audit_service.record(db, action="ALERTS_EXPORTED", actor=user, entity_type="alert")
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="aml_alerts.csv"'})


@router.get("/alerts/{alert_id}")
def alert_detail(alert_id: str, user: dict = Depends(require_permission("alerts:read")), db: Database = Depends(db_dep)):
    return alert_service.alert_detail(db, alert_id)


@router.put("/alerts/{alert_id}/assign")
def assign(alert_id: str, body: AlertAssign, user: dict = Depends(require_permission("alerts:assign")), db: Database = Depends(db_dep)):
    return alert_service.assign(db, alert_id, body.assignee_id, user)


@router.put("/alerts/{alert_id}/status")
def change_status(alert_id: str, body: AlertStatusUpdate, user: dict = Depends(require_permission("alerts:read")), db: Database = Depends(db_dep)):
    return alert_service.change_status(db, alert_id, body.status, body.note, user)


@router.post("/alerts/{alert_id}/comments", status_code=201)
def add_comment(alert_id: str, body: AlertComment, user: dict = Depends(require_permission("alerts:comment")), db: Database = Depends(db_dep)):
    return alert_service.comment(db, alert_id, body.text, user)


# ------------------------------------------------------------------ rules
@router.get("/rule-types")
def rule_types(user: dict = Depends(require_permission("alerts:read"))):
    return [t.schema() for t in RULE_TYPES.values()]


@router.get("/rules")
def list_rules(user: dict = Depends(require_permission("alerts:read")), db: Database = Depends(db_dep)):
    rules = list(db[C.AML_RULES].find({}).sort("code", 1))
    hits = {r["_id"]: r["n"] for r in db[C.AML_ALERTS].aggregate([
        {"$unwind": "$triggered_rules"}, {"$group": {"_id": "$triggered_rules.code", "n": {"$sum": 1}}}])}
    for r in rules:
        r["alert_count"] = hits.get(r["code"], 0)
        r["rule_type_label"] = RULE_TYPES[r["rule_type"]].label if r["rule_type"] in RULE_TYPES else r["rule_type"]
    return serialize(rules)


@router.post("/rules", status_code=201)
def create_rule(body: RuleCreate, user: dict = Depends(require_permission("rules:manage")), db: Database = Depends(db_dep)):
    if body.rule_type not in RULE_TYPES:
        raise BusinessRuleError(f"Unknown rule type {body.rule_type}.", code="UNKNOWN_RULE_TYPE")
    doc = body.model_dump()
    doc["parameters"] = RULE_TYPES[body.rule_type].validate_params(body.parameters)
    doc |= {"version": 1, "created_at": utcnow(), "updated_at": utcnow(), "created_by": user["email"], "updated_by": user["email"],
            "change_log": [{"version": 1, "at": utcnow(), "by": user["email"], "reason": "Created", "changes": {}}]}
    try:
        doc["_id"] = db[C.AML_RULES].insert_one(doc).inserted_id
    except DuplicateKeyError as exc:
        raise ConflictError("A rule with this code already exists.") from exc
    audit_service.record(db, action="RULE_CREATED", actor=user, entity_type="aml_rule", entity_id=doc["_id"], details={"code": body.code})
    return serialize(doc)


@router.put("/rules/{rule_id}")
def update_rule(rule_id: str, body: RuleUpdate, user: dict = Depends(require_permission("rules:manage")), db: Database = Depends(db_dep)):
    rule = db[C.AML_RULES].find_one({"_id": oid(rule_id, "Rule")})
    if not rule:
        raise NotFoundError("Rule not found.")
    changes = body.model_dump(exclude_none=True, exclude={"change_reason"})
    if "parameters" in changes:
        merged = {**rule["parameters"], **changes["parameters"]}
        changes["parameters"] = RULE_TYPES[rule["rule_type"]].validate_params(merged)
    diff = {k: {"from": rule.get(k), "to": v} for k, v in changes.items() if rule.get(k) != v}
    if not diff:
        raise BusinessRuleError("No changes to save.")
    version = rule.get("version", 1) + 1
    db[C.AML_RULES].update_one({"_id": rule["_id"]}, {
        "$set": {**changes, "version": version, "updated_at": utcnow(), "updated_by": user["email"]},
        "$push": {"change_log": {"version": version, "at": utcnow(), "by": user["email"], "reason": body.change_reason, "changes": diff}}})
    audit_service.record(db, action="RULE_UPDATED", actor=user, entity_type="aml_rule", entity_id=rule["_id"],
                         details={"code": rule["code"], "changes": diff, "reason": body.change_reason})
    return serialize(db[C.AML_RULES].find_one({"_id": rule["_id"]}))


@router.delete("/rules/{rule_id}")
def delete_rule(rule_id: str, user: dict = Depends(require_permission("rules:manage")), db: Database = Depends(db_dep)):
    rule = db[C.AML_RULES].find_one({"_id": oid(rule_id, "Rule")})
    if not rule:
        raise NotFoundError("Rule not found.")
    if db[C.AML_ALERTS].count_documents({"triggered_rules.code": rule["code"]}):
        raise BusinessRuleError("This rule has generated alerts and must be kept for the audit trail. Disable it instead.", code="RULE_IN_USE")
    db[C.AML_RULES].delete_one({"_id": rule["_id"]})
    audit_service.record(db, action="RULE_DELETED", actor=user, entity_type="aml_rule", entity_id=rule["_id"], details={"code": rule["code"]})
    return {"message": "Rule deleted."}


# ------------------------------------------------------------------ location risk
@router.get("/locations")
def list_locations(user: dict = Depends(require_permission("alerts:read")), db: Database = Depends(db_dep)):
    return serialize(list(db[C.LOCATION_RISK].find({}).sort("risk_score", -1)))


@router.put("/locations")
def upsert_location(body: LocationRiskUpsert, user: dict = Depends(require_permission("rules:manage")), db: Database = Depends(db_dep)):
    doc = body.model_dump()
    doc["country"] = doc["country"].upper()
    before = db[C.LOCATION_RISK].find_one({"country": doc["country"]})
    db[C.LOCATION_RISK].update_one({"country": doc["country"]}, {"$set": {**doc, "updated_at": utcnow(), "updated_by": user["email"]}}, upsert=True)
    audit_service.record(db, action="LOCATION_RISK_UPDATED", actor=user, entity_type="location_risk", entity_id=doc["country"],
                         details={"from": before.get("risk_score") if before else None, "to": doc["risk_score"]})
    return serialize(db[C.LOCATION_RISK].find_one({"country": doc["country"]}))


@router.delete("/locations/{country}")
def delete_location(country: str, user: dict = Depends(require_permission("rules:manage")), db: Database = Depends(db_dep)):
    res = db[C.LOCATION_RISK].delete_one({"country": country.upper()})
    if not res.deleted_count:
        raise NotFoundError("Location not found.")
    audit_service.record(db, action="LOCATION_RISK_DELETED", actor=user, entity_type="location_risk", entity_id=country.upper())
    return {"message": "Location removed."}
