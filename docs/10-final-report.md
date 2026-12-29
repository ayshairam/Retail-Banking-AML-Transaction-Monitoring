# 10. Final Project Report — SentinelBank AI

**Detect. Analyse. Protect.**
Team: _[names, roles, student IDs]_ · Course: _[course]_ · Date: _[submission date]_

## 1. Introduction
SentinelBank AI is a full-stack retail-banking platform with built-in anti-money-laundering (AML) monitoring, machine learning and generative AI. Customers bank online; every transaction is screened before it is posted; compliance staff investigate alerts with explainable evidence, ML opinions and AI-drafted reports that a human must approve.

## 2. Problem statement
See `01-project-proposal.md` §1.1: screening after the fact lets money move before review, opaque scores cannot be audited, and investigators spend time on repetitive writing.

## 3. Objectives and how they were met
| Objective | Result |
|---|---|
| Working digital bank | Registration, accounts, deposit/withdraw/transfer/bill pay, statements (PDF/CSV), beneficiaries, notifications |
| Pre-posting AML | 8 configurable rule types, 7-component 0–100 score, ML opinion, holds with compliance release/reject |
| Compliance workspace | Alert queue with SLAs, assignment, comments, workflow, customer risk profile, analytics, audit trail |
| 3 ML models | RandomForest classifier (F1 0.8345), LinearRegression forecaster (R² 0.35), K-Means segmentation (k=6) — 4/4/1 algorithms compared |
| ≥3 GenAI features | Assistant (RAG), report generator, content generation (insights, RFI letter) + prompt lab — implemented; **live LLM output not demonstrated in the build environment** (see §8) |
| Data engineering | Pandas ETL (110k rows, 5.5 s) and PySpark (1.12M rows, ~95 s) |
| Cloud | Docker Compose + complete AWS scripts; **not yet deployed** (no AWS account available) |

## 4. Architecture
See `03-system-architecture.md`. React SPA → nginx → FastAPI (14 routers, 92 endpoints) → MongoDB replica set; Ollama for GenAI; S3/local storage; Lambda validator; CloudWatch.

## 5. Implementation highlights
- **Atomic money movement:** MongoDB multi-document transactions with guarded balance updates and idempotency keys.
- **Explainable AML:** each alert shows which rules fired with evidence (e.g. "3 deposits between ₹9–10 lakh in 24 h"), the score breakdown per component, and the ML probability.
- **No tipping-off:** customers see "under review", never scores or alerts; the AI customer persona and RFI letter checker enforce the same.
- **Session security:** token revocation and token-version invalidation on password/role changes.
- **Shared feature code** between ML training and live scoring.
- **Honest degradation:** AI/S3 unavailability is reported with cause and remediation.

## 6. Screenshots
Real screenshots from the running application (synthetic demo data) are in `docs/screenshots/`:
| Screen | File |
|---|---|
| Login | `public_login.png` |
| Customer dashboard / transfer / assistant | `customer_dashboard.png`, `customer_transfer.png`, `customer_assistant.png` |
| Compliance overview / queue / alert detail | `compliance_overview.png`, `compliance_queue.png`, `alert_detail.png` |
| Risk analytics / customer risk profile | `compliance_analytics.png`, `risk_profile.png` |
| ML models / live prediction | `ml_models.png`, `ml_predict.png` |
| Data & ETL / ETL run details | `data_etl.png`, `etl_run.png` |
| Prompt lab | `prompt_lab.png` |
| Admin rules / users | `admin_rules.png`, `admin_users.png` |
| Mobile dashboard | `mobile_dashboard.png` |
_Add AWS console screenshots (EC2, S3, CloudWatch, Budgets) and live AI outputs after deployment._

## 7. Testing
See `11-testing-report.md`: 38 backend tests, 12 frontend tests, 2 Lambda tests — all passing; browser crawl of every page for all roles with zero console/page errors; 16-step end-to-end workflow script passing; mobile layout check.

## 8. Machine learning results
See `06-ml-documentation.md`. Classification: RandomForest P 0.931 / R 0.756 / F1 0.835 / ROC-AUC 0.949 / PR-AUC 0.819 on a customer-grouped hold-out; CV F1 0.780 ± 0.041. Regression: LinearRegression RMSE ₹191,285, R² 0.347 vs naive baseline R² −0.013. Clustering: K-Means k=6, silhouette 0.284. All on synthetic data.

## 9. AI features
See `07-ai-documentation.md`. Implemented with prompt versioning, RAG, grounding checks, human review and audit. **Limitation in this build:** the sandbox could not download an Ollama model, so AI endpoints returned an honest 503 during testing. Run the evaluation in `07 §7.6` after installing Ollama and paste the real results here.

## 10. Cloud deployment
See `09-aws-deployment.md`. Status: scripts and policies ready; not deployed. Estimated cost ≈ $15–20/month if stopped outside demo hours.

## 11. Challenges and lessons
| Challenge | Resolution |
|---|---|
| Extreme class imbalance (0.71%) | Grouped split, F1/PR-AUC selection, class weights, honest accuracy caveat |
| Leakage risk (same customer in train/test) | GroupShuffleSplit by customer |
| Concurrent overdraft risk | Guarded `$expr` updates inside transactions |
| Old JWTs valid after password reset | Token-version claim |
| Spark 4 ANSI mode failing on dirty dates | `try_to_timestamp` / `try_cast` |
| NaN values breaking JSON in ETL previews | Sanitised serialisation |
| LLM unavailable in build environment | Explicit 503 contract + UI state, no canned answers |

## 12. Conclusion and future work
The platform demonstrates the complete journey required by the guide: React UI → Python APIs → data engineering → ML → GenAI → cloud deployment design. Future work: deploy to AWS and collect evidence; run the AI evaluation; graph-based network analysis of counterparties; Isolation Forest as an additional detector; real-time streaming (Kafka/Kinesis); case management with STR export; real labelled data and fairness review.

## 13. Team contributions
| Member | Role | Main contributions |
|---|---|---|
| _[name]_ | Frontend | |
| _[name]_ | Backend | |
| _[name]_ | Data/ML | |
| _[name]_ | AI & Cloud | |
