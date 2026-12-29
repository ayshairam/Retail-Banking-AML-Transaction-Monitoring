"""Roles and the permission matrix. Authorization is always enforced server-side."""
from enum import StrEnum


class Role(StrEnum):
    CUSTOMER = "CUSTOMER"
    EMPLOYEE = "EMPLOYEE"  # bank operations staff / AML analyst
    COMPLIANCE_OFFICER = "COMPLIANCE_OFFICER"
    ADMIN = "ADMIN"


STAFF_ROLES = (Role.EMPLOYEE, Role.COMPLIANCE_OFFICER, Role.ADMIN)
COMPLIANCE_ROLES = (Role.COMPLIANCE_OFFICER, Role.ADMIN)

# Which roles may perform which privileged action.
PERMISSIONS: dict[str, tuple[Role, ...]] = {
    "customers:read": STAFF_ROLES,
    "transactions:read_all": STAFF_ROLES,
    "alerts:read": STAFF_ROLES,
    "alerts:assign": STAFF_ROLES,
    "alerts:comment": STAFF_ROLES,
    "alerts:disposition": COMPLIANCE_ROLES,  # clear / confirm suspicious / escalate
    "transactions:release_hold": COMPLIANCE_ROLES,
    "accounts:freeze": COMPLIANCE_ROLES,
    "customers:update_risk": COMPLIANCE_ROLES,
    "cases:manage": COMPLIANCE_ROLES,
    "ai:reports": STAFF_ROLES,
    "ai:review_reports": COMPLIANCE_ROLES,
    "rules:manage": (Role.ADMIN,),
    "users:manage": (Role.ADMIN,),
    "settings:manage": (Role.ADMIN,),
    "audit:read": COMPLIANCE_ROLES,
    "etl:run": (Role.ADMIN, Role.COMPLIANCE_OFFICER),
    "ml:manage": (Role.ADMIN,),
    "analytics:read": STAFF_ROLES,
}
