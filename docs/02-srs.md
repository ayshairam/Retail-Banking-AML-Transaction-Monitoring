# 2. Software Requirements Specification (SRS)

## 2.1 Purpose
Defines the functional and non-functional requirements of SentinelBank AI v1.0.

## 2.2 Roles and permissions
| Permission | Customer | Employee | Compliance officer | Admin |
|---|:-:|:-:|:-:|:-:|
| Own accounts, transactions, statements, beneficiaries | ✓ | | | |
| Read all customers / transactions / alerts | | ✓ | ✓ | ✓ |
| Comment, assign, mark under review, escalate alerts | | ✓ | ✓ | ✓ |
| Clear / confirm alerts, decide holds, freeze accounts, change customer risk | | | ✓ | ✓ |
| Audit trail, ETL / PySpark | | | ✓ | ✓ |
| Manage AML rules, location risk, users, system thresholds, reload ML models | | | | ✓ |
Enforced server-side (`app/core/roles.py`, `require_permission`) and mirrored in the UI.

## 2.3 Functional requirements
**Authentication (FR-A)**
- FR-A1 Customers self-register (18+, strong password: ≥10 chars, upper, lower, digit, symbol); a savings or current account opens instantly.
- FR-A2 Login issues a JWT (HS256, 60 min). Five failed attempts lock the account for 15 minutes. Auth endpoints are rate-limited per IP.
- FR-A3 Logout revokes the token (jti block-list with TTL). Password change/reset, role change and deactivation invalidate all sessions (token version).
- FR-A4 Forgot/reset password with single-use, hashed, 30-minute tokens; identical response for unknown emails (no enumeration).

**Banking (FR-B)**
- FR-B1 Deposit, withdraw, transfer (to any SentinelBank account), bill payment (8 payee categories).
- FR-B2 Amounts > 0, max 2 decimals; insufficient funds, frozen accounts, same-account transfers and daily limits (₹5,00,000 withdrawals, ₹20,00,000 transfers+payments) are rejected with clear errors.
- FR-B3 Optional idempotency key: repeating a request never posts twice.
- FR-B4 Balances update atomically in a MongoDB multi-document transaction (debit, credit, transaction record, audit).
- FR-B5 Transaction history with search, filters, pagination; receipt view; PDF/CSV statements up to one year.
- FR-B6 Beneficiaries: create, rename, delete, pay from list.
- FR-B7 Notifications for credits, debits, holds, security events; mark read / delete.

**AML (FR-M)**
- FR-M1 Every customer transaction is evaluated **before posting** by enabled rules (8 rule types, parameters validated by schema), a 7-component risk score and the ML classifier.
- FR-M2 An alert is raised if any rule triggers, ML probability ≥ threshold (default 0.85), or score ≥ 65 without a rule.
- FR-M3 If score ≥ hold threshold (default 75) the transaction is held: funds reserved, not posted; compliance releases or rejects.
- FR-M4 Alerts carry severity, SLA (48 h for HIGH/CRITICAL, 7 days otherwise), triggered-rule evidence, risk breakdown, ML opinion, history and comments.
- FR-M5 Workflow OPEN → UNDER_REVIEW / ESCALATED → CLEARED / CONFIRMED_SUSPICIOUS; final states only by compliance; not while a hold is pending. Confirming raises the customer to HIGH risk.
- FR-M6 Customers never see risk scores, rules or alerts (no tipping-off).
- FR-M7 Rules are versioned with a change log and reason; location risk table editable.

**Analytics (FR-N):** compliance KPIs and trends, risk distribution by type/channel/country/hour, ML-vs-rules agreement, customer risk profile with regression forecast and segment. All computed from MongoDB at request time.

**ML (FR-L):** model registry/metrics page, live prediction forms for all three models (prediction, confidence, inputs, model info, limitations), prediction log, EDA figures.

**GenAI (FR-G):** grounded chat for customers and staff; customer spending insights; investigation report; period compliance report; RFI letter (few-shot, tipping-off check); prompt lab comparing four techniques; human review (approve/reject/edit) with provenance; download as PDF/Markdown; archive to S3/local.

**Data (FR-D):** upload CSV/XLSX → extract, clean, validate, screen, load (MongoDB + aggregates + S3/local files); run history with downloads; analytics on imported data; background PySpark job on the large dataset.

**Admin (FR-X):** staff user CRUD (deactivate, never delete), system thresholds, audit trail with filters.

## 2.4 Non-functional requirements
| ID | Requirement |
|---|---|
| NFR-1 Security | Argon2 password hashing; JWT secret from env (≥32 chars, startup fails otherwise); CORS allow-list; security headers; no secrets in code; generic auth errors; RBAC on every endpoint |
| NFR-2 Integrity | ACID multi-document transactions; guarded balance updates (`$expr` balance ≥ amount); JSON-schema validators on core collections |
| NFR-3 Auditability | Append-only audit log of every security, money, AML, AI and data action |
| NFR-4 Honesty | No simulated success: AI/S3/ML unavailability is reported with the real error and remediation; synthetic data labelled |
| NFR-5 Performance | Typical API response < 200 ms locally; Pandas ETL ~110k rows in ~6 s; PySpark 1.12M rows in ~95 s (local[*]) |
| NFR-6 Usability | Responsive (phone to desktop), keyboard-accessible tables/modals, loading/empty/error states everywhere |
| NFR-7 Maintainability | Modular routers/services/schemas; shared feature definitions for training and serving; automated tests |

## 2.5 External interfaces
REST/JSON under `/api` (92 endpoints, OpenAPI at `/api/docs`); Ollama HTTP API; AWS S3 (boto3); SMTP (optional).

## 2.6 Constraints and assumptions
INR only; single bank branch code; MongoDB must run as a replica set; LLM runs locally (no cloud LLM APIs).
