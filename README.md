# CBA – Commonwealth Bank Australia (independent demo)

**Banking Smarter. Protecting Better.**

Intelligent retail banking with pre-posting anti-money-laundering (AML) screening, machine learning and local generative AI.
React · FastAPI · MongoDB · scikit-learn · Ollama · Pandas · PySpark · Docker · AWS

> **Independent academic / portfolio demonstration.** This application is not affiliated with or endorsed by Commonwealth Bank of Australia. It uses an original logo, not the bank's trademark. **All data is synthetic** (amounts are in INR because the synthetic dataset and trained models were generated that way). Do not host the sign-in page on a public URL: it resembles a real bank log-on screen.
>
> The project was previously named SentinelBank AI. Internal module names, the `sentinelbank` database name, collection names and API paths are unchanged. See [docs/14-cba-transformation.md](docs/14-cba-transformation.md).

## What's inside
| Area | Highlights |
|---|---|
| Sign-in | Full-screen building photograph with glass panel, 3-step registration with password strength meter, forgot/reset password |
| Customer portal | Dashboard (balances, income vs expenses, monthly activity, categories, savings goals, inferred upcoming payments, notifications), Smart insights (monthly comparison, unusual expenses, savings opportunities, recurring payments, ML forecast), accounts, deposit/withdraw/transfer/bill pay, statements (PDF/CSV), payees, AI banking assistant |
| Compliance portal | AML command centre (KPIs, risk trend, SLA, rule performance & precision), real-time transaction monitoring (MongoDB change streams pushed over Server-Sent Events, FAN_IN and BURST detectors), AML alerts with date/severity/customer filters, AI-assisted investigation workspace, case management with document uploads (type-checked, SHA-256 verified), transaction network graph, Customer 360, analytics, AI reports & RFI letters with a four-eyes approval workflow, prompt lab, ML workspace with evaluation & drift monitoring, Data & ETL, audit trail |
| Admin | Administration overview (permission matrix, service health, security events, ETL monitoring, audit-chain verification, active sessions with revoke), staff users, AML rules (versioned), geographic risk, system thresholds |
| AML engine | 8 rule types, 0–100 risk score from 7 components, ML probability, hold-for-review |
| ML | RandomForest risk classifier, LinearRegression outflow forecast, K-Means segmentation (+ Isolation Forest experiment) |
| GenAI | Ollama-based RAG assistant, investigation & period reports, insights, few-shot RFI letters, prompt lab; grounding check; human approval (draft, submit, approve/reject/request changes, locked after approval) |
| Data | Pandas ETL (upload CSV/XLSX), PySpark job (runs in the Docker image; 110,609 rows in about 70 s), S3 or local storage |
| Security | bcrypt, JWT with server-side sessions, 30-minute idle timeout, sign out everywhere, RBAC with audited access denials, hash-chained tamper-evident audit log, customer-record view logging, CSP and security headers, rate limits |
| Cloud | CloudFormation stack for EC2 + ECR + S3 + SSM + IAM + CloudWatch + Budgets, allowlisted access only (not deployed) |

## Quick start (local)
Prerequisites: Python 3.12, Node 20+, MongoDB 7+ **as a replica set**, Java 17+ (only for PySpark), optional Ollama.

```bash
# 1. MongoDB single-node replica set (once)
mongod --dbpath ./mongo-data --replSet rs0 --bind_ip 127.0.0.1 &
mongosh --eval 'rs.initiate()'

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env          # then set JWT_SECRET (see the comment in the file)
uvicorn app.main:app --reload --port 8000      # API docs: http://localhost:8000/api/docs

# 3. Demo data (choose your own password; it is not stored in the repo)
SEED_DEMO_PASSWORD='<your demo password>' python -m scripts.seed_demo --reset

# 4. Frontend
cd ../frontend && npm install && npm run dev   # http://localhost:5173
```
Demo logins (password = the `SEED_DEMO_PASSWORD` you chose): `admin@cba.demo` (admin), `compliance@cba.demo` (compliance officer), `analyst@cba.demo` and `analyst2@cba.demo` (analysts), `aysha.demo@cba.demo` and `monika.demo@cba.demo` (customers).

### Enable AI (optional but needed for the AI demo)
Install Ollama (https://ollama.com/download), then `ollama serve` and `ollama pull llama3.2:3b`. Without it, AI pages show a clear "AI model not available" message with the fix; they never show invented text.

**"Ollama not reachable at http://host.docker.internal:11434"** means the API is running in Docker and Ollama is not running on your computer (or the model isn't downloaded). Fix, pick one:
1. Open the Ollama app (or run `ollama serve`), run `ollama pull llama3.2:3b`, and check that http://localhost:11434 says "Ollama is running". On Linux start it with `OLLAMA_HOST=0.0.0.0 ollama serve`.
2. Or run Ollama in Docker instead: `OLLAMA_BASE_URL=http://ollama:11434 docker compose --profile ollama up -d`, then `docker compose exec ollama ollama pull llama3.2:3b`.

Check with `docker compose exec backend python -m scripts.check_ollama` (prints what is wrong and what to do), then refresh the AI page.

### Live monitoring demo traffic
`docker compose exec backend sh -c "SEED_DEMO_PASSWORD='<your password>' python -m scripts.simulate_activity --minutes 5 --fan-in --burst"` posts synthetic `[SIM]` payments through the real API so the Live monitoring page and its detectors have something to show.

### Rebuild data and models (optional — artefacts are included)
```bash
cd backend
python -m ml.generate_dataset --customers 1000            # data/raw
python -m app.etl.pipeline --input ../data/raw/synthetic_transactions_raw.csv --output ../data/processed
python -m ml.eda && python -m ml.train_models
python -m ml.generate_dataset --customers 10000 --large   # 115 MB file for PySpark
```

## Docker
```bash
cp backend/.env.example backend/.env   # set JWT_SECRET
docker compose up -d --build --remove-orphans   # http://localhost:8080 (includes Java + PySpark)
docker compose exec backend env SEED_DEMO_PASSWORD='<choose>' python -m scripts.seed_demo --reset
# AI: see "Enable AI" above (Ollama app on your computer, or --profile ollama)
```

## Tests
```bash
cd backend && python -m pytest -q                         # 70 tests (needs MongoDB replica set)
cd frontend && npx vitest run                             # 14 tests
cd infra/aws/lambda/etl_validator && python -m pytest -q  # 2 tests
```

## Project structure
```
backend/   FastAPI app (routers, services, AML engine, AI, ETL), ml/ training, scripts/seed_demo, tests/
frontend/  React + Vite + Tailwind SPA (public, customer, staff, admin pages)
data/      raw synthetic data, processed outputs, samples/ for upload demos
infra/aws/ CloudFormation stack, deploy.sh, EC2 script, IAM policies, Lambda validator, CloudWatch, Budget
docs/      01–14 project documents + screenshots
```

## Documentation
1 [Proposal](docs/01-project-proposal.md) · 2 [SRS](docs/02-srs.md) · 3 [Architecture](docs/03-system-architecture.md) · 4 [Database](docs/04-database-design.md) · 5 [Dataset](docs/05-dataset-documentation.md) · 6 [ML](docs/06-ml-documentation.md) · 7 [AI](docs/07-ai-documentation.md) · 8 [Data engineering](docs/08-data-engineering.md) · 9 [AWS](docs/09-aws-deployment.md) · 10 [Final report](docs/10-final-report.md) · 11 [Testing](docs/11-testing-report.md) · 12 [Presentation](docs/12-presentation.md) · 13 [Acceptance checklist](docs/13-acceptance-checklist.md) · 14 [CBA transformation](docs/14-cba-transformation.md) · 15 [Improvements round 2](docs/15-improvements-round-2.md) · 16 [Premium visual redesign](docs/16-premium-visual-redesign.md)

## Known limitations (honest status)
- **GenAI:** implemented; live generation not demonstrated in the build environment (Ollama model could not be downloaded there).
- **AWS:** not deployed (no AWS account in the build environment). The CloudFormation template passes cfn-lint; follow `docs/09-aws-deployment.md`.
- **Docker:** the full stack (mongo, backend, frontend) was run in the build environment: health, seeding, PySpark job, live stream through nginx and evidence upload/download all worked. The Ollama container was not run.
- The live stream and the Spark job lock live in the API process, so the API runs one worker. Scaling out would need a shared broker (e.g. Redis) for the stream.
- Drift monitoring currently reports a large shift (PSI about 1.0) because the seeded demo transactions were generated differently from the training data. That is a true finding, not an error.
- Audit records written before the hash chain existed are counted as "legacy, unchained" by the verifier.
- Models are trained on synthetic data; metrics will not transfer to real banking data.
- The AI assistant returns whole answers (no token streaming). Live monitoring falls back to 10-second polling if the stream connection drops.
- Evidence files are limited to PDF, images, Word/Excel, CSV, text and e-mail, 10 MB each, 50 per case; there is no virus scanning. Upcoming payments are inferred from payment history, not scheduled payments.
