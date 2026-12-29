# 3. System Architecture

## 3.1 High-level view
```
 Browser (React SPA)                          Admin / analyst laptop
      │ HTTPS                                        │ CSV/XLSX upload
      ▼                                              ▼
 ┌──────────────┐   /api/*   ┌──────────────────────────────────────────────┐
 │ nginx (SPA + │──────────▶│ FastAPI (uvicorn, 2 workers)                  │
 │ reverse proxy)│           │  routers → services → MongoDB / S3 / Ollama   │
 └──────────────┘           │  ┌─────────────┐ ┌──────────┐ ┌────────────┐ │
                            │  │ Banking core│ │AML engine│ │ ML serving │ │
                            │  └─────────────┘ └──────────┘ └────────────┘ │
                            │  ┌─────────────┐ ┌──────────┐ ┌────────────┐ │
                            │  │ GenAI (RAG) │ │ ETL      │ │ Spark job  │ │
                            │  └─────────────┘ └──────────┘ └────────────┘ │
                            └──────┬───────────────┬──────────────┬────────┘
                                   │               │              │
                       ┌───────────▼───┐   ┌───────▼──────┐  ┌────▼──────────┐
                       │ MongoDB 8     │   │ S3 bucket or │  │ Ollama         │
                       │ replica set   │   │ local storage│  │ (llama3.2:3b)  │
                       └───────────────┘   └──────┬───────┘  └───────────────┘
                                                  │ s3:ObjectCreated (landing/)
                                           ┌──────▼───────┐
                                           │ Lambda: ETL  │ → CloudWatch Logs/Alarms
                                           │ validator    │
                                           └──────────────┘
```

## 3.2 Layers
| Layer | Location | Responsibility |
|---|---|---|
| Presentation | `frontend/src/pages/{public,customer,staff,admin,shared}` | Role-based portals, forms (react-hook-form + zod), charts (Recharts), React Query cache |
| API | `backend/app/routers/*.py` (14 routers, 92 endpoints) | Validation (Pydantic strict models), auth dependency, permission checks, HTTP mapping of errors |
| Services | `backend/app/services/` | Business logic: `transaction_service` (money movement), `aml/` (rules, scoring, engine), `alert_service`, `ml_service`, `ai/` (prompts, retrieval, RAG, grounding, Ollama client), `storage_service`, `statement_service` |
| Data | `backend/app/database/` | Connection, collection names, JSON-schema validators, indexes |
| Offline | `backend/ml/`, `backend/app/etl/`, `backend/scripts/` | Dataset generation, EDA, training; Pandas ETL; PySpark job; demo seeding |
| Infra | `docker-compose.yml`, `*/Dockerfile`, `infra/aws/` | Containers, EC2 user-data, IAM, Lambda, CloudWatch, budget |

## 3.3 Key flow — a customer transfer
1. `POST /api/transactions/transfer` → Pydantic validation (amount > 0, 2 dp, idempotency key).
2. `transaction_service` checks ownership, account status, funds and daily limits.
3. **AML engine** (`services/aml/engine.py`) builds a feature context (velocity windows, 48 h inflow, account age, dormancy, income, geography) and:
   - evaluates every enabled rule → hits with evidence;
   - computes 7 risk components (amount 20, velocity 15, geography 15, customer 10, behaviour 10, rules 20, ML 10) → 0–100 score;
   - calls the RandomForest classifier (same feature code as training).
4. Decision: score ≥ hold threshold → status `ON_HOLD`, funds reserved; else posted.
5. One MongoDB transaction writes: balance updates (guarded `$expr` balance − held_amount ≥ amount), the transaction document (with its `risk` block), the alert (if any), audit log, notifications.
6. Response returns the receipt. Customers never receive AML details.

## 3.4 GenAI flow
Question → intent router (regex over alert/transaction/customer/account numbers and topics) → **retrieval from MongoDB** (role-scoped: a customer can only retrieve their own data) + TF-IDF search over `knowledge/*.md` → prompt assembled from versioned templates (`PROMPT_VERSION 2026.11.1`) → Ollama `/api/chat` → **grounding check** (every alert/transaction ID and ₹ amount in the answer must appear in the retrieved data) → response with sources and warnings. Reports are stored as `DRAFT` and require human approval.
If Ollama is unreachable, the API returns HTTP 503 `AI_UNAVAILABLE` with the real error, the retrieved data and the prompt preview — never a fabricated answer.

## 3.5 Security architecture
- JWT (HS256) with `jti` revocation list (TTL index) and `tv` token-version claim → logout, password change, role change and deactivation end sessions immediately.
- Argon2id hashing, account lockout, per-IP rate limiting on auth endpoints.
- RBAC permission map (`app/core/roles.py`) applied with `require_permission(...)` on every staff route; customer routes filter by owner.
- Secrets only from environment / SSM Parameter Store; `JWT_SECRET` < 32 chars aborts startup.
- nginx security headers (CSP-friendly, X-Frame-Options DENY, nosniff, Referrer-Policy); MongoDB never published outside the Docker network.
- Audit log for all sensitive actions.

## 3.6 Deployment views
- **Local dev:** MongoDB replica set + `uvicorn` + `vite` (README).
- **Docker Compose:** `mongo` (rs0, healthcheck initiates replica set), `ollama`, `backend`, `frontend` (nginx on 8080).
- **AWS:** one EC2 instance running the compose stack with an IAM instance profile, S3 for ETL/report storage, Lambda validating files landed in S3, CloudWatch Logs/agent/alarms, AWS Budget. See `09-aws-deployment.md`.

## 3.7 Technology rationale
| Choice | Reason |
|---|---|
| FastAPI | Typed validation, auto OpenAPI, required by the guide |
| MongoDB replica set | Flexible AML/alert documents + ACID multi-document transactions for balances |
| scikit-learn + joblib | Explainable models, small artefacts, fast CPU inference |
| Ollama | Local LLM: no customer data leaves the deployment, no API keys |
| PySpark | Demonstrates scale-out processing on the 1.12M-row dataset |
