# 1. Project Proposal — SentinelBank AI

**Tagline:** Detect. Analyse. Protect.
**Team:** _[add team member names, roles and student IDs]_
**Course / submission:** _[course code, date]_

## 1.1 Problem statement
Retail banks must post customer payments in real time while screening every transaction for money laundering (AML) and financial crime. Typical student and small-bank systems either (a) run AML screening as an after-the-fact batch, so suspicious money has already moved, or (b) use opaque scores that investigators cannot explain or audit. Investigators also spend a large share of time writing repetitive case narratives and customer letters.

## 1.2 Objectives
1. A working digital-banking platform: registration, accounts, deposits, withdrawals, transfers, bill payments, statements.
2. **Pre-posting AML screening**: every transaction is evaluated by configurable rules, an explainable 0–100 risk score and a machine-learning model *before* money moves; high-risk payments are held for human review.
3. A compliance workspace: alert queue with SLAs, investigation workflow, customer risk profiles, analytics, audit trail.
4. Three ML components (classification, regression, clustering) trained on a ≥1,000-record dataset with honest evaluation.
5. Three or more GenAI features using a **local** LLM (Ollama): grounded assistant, report generator, letter drafting, plus a prompt-engineering lab.
6. A data-engineering pipeline (Pandas ETL + PySpark batch) and an AWS deployment design (EC2, S3, Lambda, IAM, CloudWatch, Docker).

## 1.3 Scope
**In scope:** web app (React), REST API (FastAPI), MongoDB, ML training + serving, GenAI via Ollama, ETL, Docker, AWS deployment scripts and documentation.
**Out of scope:** real payment-network integration (UPI/NEFT), real KYC document verification, regulatory filing (STR to FIU-IND), mobile apps.

## 1.4 Users
| Role | Goal |
|---|---|
| Customer | Bank online, see balances/history, move money, download statements |
| Employee (AML analyst) | Triage alerts, investigate, escalate |
| Compliance officer | Decide holds, close alerts, manage risk ratings, run ETL, approve AI drafts |
| Administrator | Manage staff, AML rules, location risk, system thresholds |

## 1.5 Technology choices (per the Group Project Development Guide)
React + Vite + Tailwind + Recharts · FastAPI + Pydantic · MongoDB (replica set for transactions) · scikit-learn · Ollama · Pandas + PySpark · Docker · AWS EC2/S3/Lambda/IAM/CloudWatch.

## 1.6 Data
No real banking data is used. A reproducible generator creates **1,000 synthetic customers and ~110,000 transactions** with eight injected laundering typologies, realistic dirty-data problems and label noise. All synthetic data is labelled `SYNTHETIC` in the UI and in every file.

## 1.7 Deliverables and milestones
| # | Milestone | Output |
|---|---|---|
| 1 | Requirements & design | Proposal, SRS, architecture, DB design |
| 2 | Core banking + auth | API, DB, customer portal |
| 3 | AML engine + compliance portal | Rules, risk score, alerts, holds |
| 4 | ML + data engineering | Dataset, EDA, 3 models, ETL, PySpark |
| 5 | GenAI | Assistant, reports, RFI letters, prompt lab |
| 6 | Deployment & QA | Docker, AWS scripts, tests, final report, presentation |

## 1.8 Risks
| Risk | Mitigation |
|---|---|
| LLM hardware/model availability | Local Ollama; app degrades honestly (503 with remediation, retrieved data still shown) |
| AWS cost | Single t3.medium/t3.large, budget alarm, stop instance when idle |
| Synthetic-data optimism | Grouped train/test split by customer, label noise, metrics reported with caveats |
