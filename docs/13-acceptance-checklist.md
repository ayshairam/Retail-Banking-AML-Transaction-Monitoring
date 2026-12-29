# 13. Acceptance Checklist — verification status

Legend: ✅ verified in the build environment · ⚠️ implemented but not verifiable here (reason given) · ⬜ team action needed

## 13.1 Guide submission items (§15)
| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Complete React application | ✅ | `frontend/`; crawl of all routes, `npm run build` |
| 2 | Python FastAPI backend | ✅ | `backend/app`, 92 endpoints, `/api/docs` |
| 3 | Database | ✅ | MongoDB replica set, 22 collections, validators, indexes (`04`) |
| 4 | Authentication & authorization | ✅ | JWT + revocation + token version, Argon2, lockout, RBAC; `test_auth.py`, `test_rbac.py` |
| 5 | CRUD modules | ✅ | Beneficiaries, staff users, AML rules, location risk, alerts/comments, AI reports, notifications |
| 6 | Dashboard and charts | ✅ | Customer dashboard, compliance overview, risk analytics, ETL analytics, ML charts — DB-computed |
| 7 | Dataset with data dictionary | ✅ | `05` §5.4, `data/raw/*` |
| 8 | ETL pipeline | ✅ | `app/etl`, UI upload, `test_etl_upload_endpoint` |
| 9 | Pandas implementation | ✅ | `transform.py`; 110,609 → 108,661 rows in 5.5 s |
| 10 | PySpark demonstration | ✅ | `spark_job.py`; 1,120,656 rows, run from UI COMPLETED |
| 11 | ≥2 integrated ML models, ≥3 components | ✅ | Classifier + regressor + clustering integrated in API/UI; anomaly experiment |
| 12 | Three GenAI features | ⚠️ | Implemented and tested for honest failure; live generation needs Ollama (`07` §7.8) |
| 13 | AWS cloud deployment | ⚠️⬜ | Scripts/policies ready (`infra/aws`, `09`); not deployed — no AWS account |
| 14 | Docker implementation | ⚠️ | Dockerfiles + compose written; no Docker daemon here to run them |
| 15 | GitHub repository | ⬜ | Local git repo initialised; not pushed (awaiting team approval/repo) |
| 16 | Documentation | ✅ | `docs/01`–`13`, README |
| 17 | Testing report | ✅ | `11-testing-report.md` |
| 18 | Final presentation | ✅⬜ | Outline + demo script in `12`; slides to be built by the team |

## 13.2 Live demo checklist (§13)
| # | Demo item | Status |
|---|---|---|
| 1 | Login | ✅ |
| 2 | Role-based access | ✅ |
| 3 | CRUD operations | ✅ |
| 4 | React dashboard | ✅ |
| 5 | Upload CSV | ✅ (`data/samples/sample_transactions_2000_SYNTHETIC.csv`) |
| 6 | ETL processing | ✅ |
| 7 | Pandas cleaning | ✅ |
| 8 | PySpark processing | ✅ |
| 9 | Trained ML model | ✅ |
| 10 | Live ML prediction | ✅ |
| 11 | Evaluation metrics | ✅ |
| 12 | AI chat assistant | ⚠️ needs Ollama |
| 13 | AI report | ⚠️ needs Ollama |
| 14 | AI content generation | ⚠️ needs Ollama |
| 15 | AWS deployment | ⬜ deploy first |
| 16 | S3 storage | ⬜ code ready; set `S3_BUCKET` on EC2 |
| 17 | CloudWatch monitoring | ⬜ deploy first |
| 18 | Architecture | ✅ `03` |
| 19 | Member contributions | ⬜ team fills `10` §13 |

## 13.3 Project rules from the brief
| Rule | Status |
|---|---|
| Old project's source not modified or reused | ✅ new codebase; old project used as business reference only |
| No buttons that do nothing | ✅ every control wired; crawl + workflow scripts |
| No hard-coded dashboard values | ✅ all KPIs aggregated from MongoDB per request |
| No simulated API success / fake integrations | ✅ AI → 503 with real error; storage reports `local` when S3 absent |
| No fabricated ML metrics, AI responses, records or deployment evidence | ✅ metrics from `metrics.json`; no AI text; AWS marked not deployed |
| Synthetic/demo data labelled | ✅ files, API and UI |
| Secrets via environment; none in repo | ✅ `.env` git-ignored, `.env.example` blank secrets, SSM on AWS |
| Blocked integrations documented with manual steps | ✅ `07` §7.8, `09` §9.3 |

## 13.4 Marking scheme self-assessment (100)
| Component | Marks | Readiness |
|---|---|---|
| Problem & planning | 5 | Ready |
| React frontend | 10 | Ready |
| Python backend & API | 15 | Ready |
| Database & CRUD | 10 | Ready |
| Data engineering & ETL | 10 | Ready |
| ML implementation | 15 | Ready |
| GenAI implementation | 10 | Code ready; **needs Ollama run + evaluation evidence** |
| AWS deployment & cloud | 10 | Scripts ready; **needs actual deployment** |
| Git & teamwork | 5 | **Needs GitHub repo and commit history from the team** |
| Testing & documentation | 5 | Ready |
| Final demo & presentation | 5 | Script ready; slides to build |
