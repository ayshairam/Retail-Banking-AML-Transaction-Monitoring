# 14 · CBA transformation report

**CBA – Commonwealth Bank Australia** · *Banking Smarter. Protecting Better.*

Independent academic / portfolio demonstration. Not affiliated with or endorsed by Commonwealth Bank of Australia. The logo is an original geometric mark (charcoal tile, yellow open "C", three white floor lines); the bank's real diamond logo is not used anywhere. All data is synthetic.

Date: 30 November 2026. Original project backed up unchanged to `sentinelbank-ai-backup-2026-11-30/` next to this folder.

> Do not deploy the sign-in page on a public URL. It resembles a real bank log-on screen and could be mistaken for one.

## 1. Redesigned pages

| Area | Page | Route |
|---|---|---|
| Public | Landing, About, Features, Security & trust, info pages | `/`, `/about`, `/features`, `/security`, … |
| Auth | Log on (full-screen building photo, glass panel) | `/login` |
| Auth | Register (3 steps, strength meter, show/hide, validation) | `/register` |
| Auth | Forgot password, reset password | `/forgot-password`, `/reset-password` |
| Customer | Dashboard | `/app` |
| Customer | Smart insights (new) | `/app/insights` |
| Customer | AI banking assistant | `/app/assistant` |
| Customer | Accounts, move money, payees, profile, notifications (restyled) | `/app/...` |
| Staff | AML command centre | `/compliance` |
| Staff | Live monitoring (new) | `/compliance/monitoring` |
| Staff | AML alerts (date filters added) and investigation workspace | `/compliance/alerts`, `/compliance/alerts/:id` |
| Staff | Case management list and detail (new) | `/compliance/cases`, `/compliance/cases/:id` |
| Staff | Network intelligence (new) | `/compliance/network` |
| Staff | Customer 360 | `/compliance/customers/:id/risk` |
| Staff | Risk analytics, ML workspace, AI reports, prompt lab, Data & ETL (restyled) | `/compliance/...` |
| Admin | Administration overview (new) | `/admin` |
| Admin | Users & roles, AML rules, geographic risk, system settings, audit trail | `/admin/...` |

Shared shell: charcoal sidebar for customers, navy for staff, yellow active indicator, "Demo · synthetic data" chip, branded loader, footer with tagline and disclaimer on every signed-in page. Auth screens show the disclaimer on both the photo side and the panel.

## 2. New features

1. **Smart financial insights** (`/app/insights`, dashboard card): month-to-date vs last month, 90-day categories, unusual expenses (robust z-score > 3.5 and > 2× category average), savings rate and trend, savings opportunities, recurring payees (≥ 3 months), ML spending forecast from the existing LinearRegression model. Every number is computed from the customer's posted transactions.
2. **Savings goals**: create/delete goals linked to an account; progress is the live account balance against the target.
3. **AI banking assistant**: new layout, suggested prompts, conversation history, "New conversation", typing indicator. Uses the existing Ollama/RAG backend.
4. **AML command centre**: KPIs over 7/30/90/180 days, daily risk trend, investigation SLA, rule performance with precision (confirmed ÷ (confirmed + cleared)), risk distributions, priority alerts, highest-risk customers.
5. **Transaction network graph**: force-directed graph of customers, accounts, payees and alerts built from posted transfers, payments, saved payees and alerts. 1 or 2 hops, 90 d/180 d/1 y, suspicious-only filter, inspector panel, animated suspicious links.
6. **AI-assisted investigation workspace**: alert detail now adds suggested next steps per rule type, related accounts (transfer counterparties with risk), linked case, plain-language explanation of the top risk components and ML probability, and the alert's audit history. The existing AI investigation summary is unchanged.
7. **Real-time monitoring**: polls the API every 10 s for transactions newer than the last seen one; filters by risk level, type, flagged-only and search; pause/resume. A notice states that it shows database activity from the synthetic demo, not live bank traffic.
8. **Case management**: cases group alerts for one customer; assign, prioritise, status workflow (Open → Investigating → Escalated → Pending decision → Closed), notes, evidence records, link alerts, resolution with outcome (compliance/admin only), SLA due dates, timeline and audit.
9. **Customer 360**: profile, accounts, payees, ML predictions summary, geographic exposure joined with location risk ratings, investigation history (cases and alerts), link to the network graph.
10. **Administration overview**: users by role, sign-ins and failed sign-ins in 24 h, locked/disabled users, permission matrix read from `app/core/roles.py`, service health (MongoDB, models, Ollama), collection counts, security events, ETL run monitoring.

## 3. Files

**Created (backend):** `app/routers/intelligence.py`, `app/services/insights_service.py`, `app/services/network_service.py`, `app/services/case_service.py`, `app/services/intelligence_service.py`, `tests/test_cba_features.py`.

**Created (frontend):** `public/images/cba-building-login.png` (byte-identical copy of the supplied photograph), `src/components/BrandLoader.jsx`, `PasswordInput.jsx`, `PasswordStrength.jsx`, `src/pages/customer/Insights.jsx`, `src/pages/staff/Monitoring.jsx`, `Network.jsx`, `Cases.jsx`, `CaseDetail.jsx`, `src/pages/admin/AdminOverview.jsx`. Docs: `docs/14-cba-transformation.md`.

**Modified (backend):** `.env.example`, `app/main.py`, `app/core/config.py`, `app/database/collections.py`, `app/database/indexes.py`, `app/etl/pipeline.py`, `app/knowledge/aml_policy.md`, `app/knowledge/customer_faq.md`, `app/routers/beneficiaries.py`, `data.py`, `reports.py`, `app/services/account_service.py`, `alert_service.py`, `auth_service.py`, `customer_service.py`, `statement_service.py`, `transaction_service.py`, `ai/prompts.py`, `scripts/seed_demo.py`.

**Modified (frontend):** `index.html`, `package.json`, `package-lock.json`, `tailwind.config.js`, `public/favicon.svg`, `src/App.jsx`, `src/index.css`, `src/api/client.js`, `src/api/services.js`, `src/components/AIUnavailable.jsx`, `aml.jsx`, `banking.jsx`, `charts/index.jsx`, `layout/AppShell.jsx`, `layout/Logo.jsx`, `layout/PublicLayout.jsx`, `layout/nav.js`, `ui/index.jsx`, and pages `admin/Locations, Rules, SystemSettings, Users`, `customer/Beneficiaries, Dashboard, MoveMoney, Profile`, `public/About, AuthLayout, Features, ForgotPassword, InfoPage, Landing, Login, Register, ResetPassword, SecurityTrust`, `shared/Assistant, Notifications`, `staff/AIReportDetail, AlertDetail, AlertsView, CustomerRiskProfile, CustomerSearch, DataETL, MLModels, Overview, PromptLab, RiskAnalytics, TransactionDetail`. Plus `README.md`.

## 4. Dependencies added

- Frontend: `react-force-graph-2d@1.29.2` (pinned exact version) for the network graph.
- Fonts: Plus Jakarta Sans (Google Fonts, display headings) alongside the existing Inter.
- Backend: none.

## 5. Backend modifications

New router `intelligence` (tag "CBA intelligence"):

| Method & path | Who | Purpose |
|---|---|---|
| `GET /api/me/insights` | customer | Smart insights |
| `GET/POST /api/me/goals`, `DELETE /api/me/goals/{id}` | customer | Savings goals (max 6) |
| `GET /api/network/candidates` | `customers:read` | Customers with most open alerts |
| `GET /api/network/customers/{id}?days&depth` | `customers:read` | Graph nodes/edges/summary |
| `GET /api/monitoring/feed?since&level&txn_type&flagged_only&q` | `transactions:read_all` | Monitoring feed |
| `GET /api/analytics/command-centre?days` | `analytics:read` | Command centre aggregates |
| `GET /api/admin/overview` | ADMIN | Admin overview |
| `GET /api/cases`, `GET /api/cases/{id}` | `alerts:read` | Case list/detail |
| `POST /api/cases`, `PUT …/assign`, `…/priority`, `…/status`, `POST …/notes`, `…/evidence`, `…/alerts` | `alerts:comment` (staff) | Case work |
| `POST /api/cases/{id}/resolve` | `cases:manage` (compliance, admin) | Final decision |

Extended: `alert_service.alert_detail` (case, audit, suggested steps, related accounts); `customer_service.risk_profile` (geographic risk, beneficiaries, ML summary, cases). Branding strings changed in emails, PDF statements, AI prompts and the knowledge base. Authentication, JWT, password hashing, RBAC and audit logging are untouched; every new write is audited.

## 6. Database modifications

- New collection `aml_cases` with a JSON-schema validator (status and priority enums) and indexes: unique `case_number`, `status`, `priority`, `created_at`, `alert_ids`, `customer_id`, `assigned_to`.
- New collection `savings_goals` with indexes on `customer_id`.
- `aml_alerts` documents gain optional `case_id` and `case_number` when linked to a case.
- Seed script: demo email domains changed from `@sentinelbank.demo` to `@cba.demo` (staff/customers) and `@demo.cba` (generated customers). Database name `sentinelbank`, existing collections and records are unchanged; nothing is deleted except by the existing `--reset` flag the user runs on purpose.

## 7. ML / AI integration

- Spending forecast on the dashboard and insights page uses the existing LinearRegression outflow model through `customer_service.risk_profile`.
- Command centre, Customer 360 and the alert workspace show RandomForest probabilities already stored on transactions; Customer 360 summarises average/max probability and the count predicted suspicious.
- The ML workspace keeps the real metrics from `ml/artifacts` and its limitations text; nothing new is claimed.
- The assistant, investigation summaries and reports use the existing Ollama RAG pipeline. When Ollama is not running, pages show the existing "AI model not available" state; no text is invented.
- Suggested next steps are a deterministic playbook per rule type, labelled as guidance, not AI output.

## 8. Frontend build

`npx vite build` succeeded (built in 5.6 s). Largest chunks: main vendor 388 kB (98 kB gzip), app 294 kB (98 kB gzip), Network page 230 kB (79 kB gzip, lazy-loaded). `npx vitest run`: 12 of 12 tests passed.

Browser checks (Playwright, Chromium): 12 customer pages, 19 staff pages and 4 admin pages loaded with no console errors and no API responses ≥ 400. Mobile checks at 390 px for login, customer dashboard and command centre; a horizontal overflow on the command centre tables was found and fixed.

## 9. Backend tests

`python -m pytest -q`: **46 passed** (38 existing + 8 new in `tests/test_cba_features.py`), against MongoDB 8 running as a single-node replica set. The new tests cover insights and goals, customers blocked from staff endpoints (403), staff blocked from customer endpoints, network graph links, monitoring feed and `since`, command centre, alert detail extras, the full case lifecycle (including 403 for an analyst trying to resolve and 422 for invalid status transitions), and admin-only access to the admin overview.

## 10. Known limitations

- Amounts stay in INR with Indian synthetic names and locations. Switching to AUD would need the dataset regenerated and the models retrained.
- The AI assistant does not stream tokens; the existing Ollama client is request/response. Ollama was not running in the build sandbox, so live AI answers were not demonstrated.
- Live monitoring uses 10-second polling, not WebSockets, and shows the demo database only.
- Case evidence stores descriptions and references, not uploaded files.
- Upcoming payments are inferred from recurring history, not real scheduled payments.
- The login photograph is the supplied 1920×1080 PNG (about 2.8 MB), kept unmodified as requested; a compressed WebP would load faster.
- Docker and AWS were not run in the sandbox. MongoDB was installed from conda-forge because the official download host was blocked.

## 11. Commands

```bash
# MongoDB replica set (once)
mongod --dbpath ./mongo-data --replSet rs0 --bind_ip 127.0.0.1 --fork --logpath ./mongod.log
mongosh --eval 'rs.initiate()'

# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env                     # set JWT_SECRET
SEED_DEMO_PASSWORD='<choose one>' python -m scripts.seed_demo --reset
uvicorn app.main:app --reload --port 8000
python -m pytest -q                      # 46 tests

# Frontend
cd ../frontend
npm install
npm run dev                              # http://localhost:5173
npx vitest run                           # 12 tests
npx vite build

# Optional AI
ollama serve && ollama pull llama3.2:3b
```

## 12. Demo logins (from `scripts/seed_demo.py`)

Password for every account is the `SEED_DEMO_PASSWORD` you set when seeding. It is not stored in the repository.

| Email | Name | Role |
|---|---|---|
| admin@cba.demo | Dinesh Gupta | Administrator |
| compliance@cba.demo | Vilas Sangre | Compliance officer |
| analyst@cba.demo | Pooja Agarwal | Analyst (employee) |
| analyst2@cba.demo | Rumee | Analyst (employee) |
| aysha.demo@cba.demo | Aysha Iram | Customer |
| monika.demo@cba.demo | Monika M | Customer |

The seed also creates 38 further synthetic customers (`@demo.cba`), 1,842 transactions and 18 AML alerts.
