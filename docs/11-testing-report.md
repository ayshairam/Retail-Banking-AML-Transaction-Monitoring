# 11. Testing Report

Date of final run: 2026-11-25. Environment: Linux container, Python 3.12 (`/opt/venv`), MongoDB 8.3 single-node replica set, Node 22, Chromium (Playwright). Ollama and AWS not available (see limitations).

## 11.1 Summary
| Suite | Tool | Tests | Result |
|---|---|---|---|
| Backend API & services | pytest + FastAPI TestClient against a real MongoDB (`sentinelbank_test`) | 38 | **38 passed** |
| Frontend units/components | Vitest + Testing Library | 12 | **12 passed** |
| Lambda ETL validator | pytest | 2 | **2 passed** |
| Page crawl (all routes × all roles) | Playwright script | public 9 routes + customer, compliance, admin portals | **No page errors, console errors or unexpected 4xx/5xx** |
| End-to-end workflows | Playwright script | 16 steps | **16 passed** (see 11.4) |
| Responsive | Playwright iPhone 13 | dashboard, home | No horizontal scroll |
| Production build | `npm run build` | — | Passes |

Commands:
```
cd backend && python -m pytest -q
cd frontend && npx vitest run
cd infra/aws/lambda/etl_validator && python -m pytest -q
```

## 11.2 Backend tests (38)
| File | Tests | Covers |
|---|---|---|
| `test_auth.py` | 8 | health reports real dependencies; weak password / under-18 rejected; register → login → me, duplicate e-mail; wrong password + lockout; logout revokes token; missing/forged token; password reset flow (old session invalid); change password requires current |
| `test_rbac.py` | 6 | customer blocked from staff APIs; staff cannot move customer money; employee permissions; compliance cannot manage rules/users; customer cannot read another customer's data; deactivation and role change end sessions |
| `test_transactions.py` | 9 | deposit/withdraw and customer view hides risk; insufficient funds with no side-effects; amount validation; transfer between customers; unknown/same account; idempotency; daily withdrawal limit (`DAILY_LIMIT`); bill payment + statement; beneficiary CRUD |
| `test_aml.py` | 9 | risk-level boundaries; large deposit alerts without hold at default threshold; small normal txn no alert; with hold threshold lowered by admin: alert + hold, release posts; rejected hold releases reservation; structuring rule; alert workflow + permissions (cannot close while hold pending); rule versioning by admin; compliance analytics computed |
| `test_ml_ai_etl.py` | 6 | ML metrics endpoint reports the real stored metrics; predictions for all 3 models; AI returns 503 `AI_UNAVAILABLE` with details (no fake text); prompt-lab preview works without a model; transform cleans/rejects; ETL upload end-to-end |

## 11.3 Frontend tests (12)
Formatting (Indian rupee grouping, lakh/crore compaction, titles/percent/masking), risk badge rendering, table empty state and row click, safe AI markdown rendering with citation tags, AI error detection, AI-unavailable panel explains the fix and shows retrieved data.

## 11.4 End-to-end workflow script (Playwright, real browser against the running stack)
1 customer deposit · 2 client-side balance validation · 3 transfer · 4 beneficiary saved via transfer · 5 statement PDF download · 6 assistant shows honest AI-unavailable state with retrieved data · 7 compliance adds alert note · 8 assign to me / **release held payment** · 9 alert cleared · 10 investigation report shows honest 503 · 11 ETL upload via UI · 12 ML predict · 13 regression forecast · 14 segment · 15 compliance sees rules read-only; admin toggles a rule · 16 employee blocked from admin pages.

## 11.5 Defects found and fixed during testing
| # | Defect | Fix |
|---|---|---|
| 1 | ETL upload returned 500: NaN in rejected-row preview not JSON-serialisable | NaN/inf → null in serializer; preview sanitised |
| 2 | Move-money balance check used a stale account in form validation | Checks moved into review step with explicit field errors |
| 3 | ML Predict tab crashed while a request was loading | Result component renders nothing until data exists |
| 4 | Compliance users got 403 toggling rules (admin-only permission) | Rules/Locations pages read-only for non-admins with a notice |
| 5 | Staff transaction page referenced non-existent hold fields | Uses `hold.*` fields from the API |
| 6 | Password reset did not invalidate existing sessions | `tv` token-version claim checked on every request |
| 7 | PySpark job failed under Spark 4 ANSI mode on malformed dates/amounts | `try_to_timestamp` / `try_cast` (first UI run FAILED, rerun COMPLETED: 1,120,656 rows, 96.5 s) |
| 8 | EDA monthly chart used a dual y-axis (misleading) | Two stacked panels sharing the x-axis |
| 9 | Unused `cases` collection created at start-up | Removed |
| 10 | Playwright script race: clicked "Update status" before the hold panel loaded; the API correctly refused to close an alert with a pending hold (422) | Test-script timing issue, not an app defect; re-runs passed all 16 steps |

## 11.6 Not tested (and why)
| Area | Reason | What to do |
|---|---|---|
| Live LLM generation quality | Ollama model download blocked in the sandbox | Install Ollama, run `07 §7.6` evaluation |
| AWS (EC2, S3, Lambda trigger, CloudWatch alarms, Budget) | No AWS account/credentials | Follow `09 §9.3–9.4` and record evidence |
| Docker Compose stack | No Docker daemon in the sandbox | `docker compose up -d --build` and repeat the crawl |
| Load / performance testing | Out of scope for the build | e.g. Locust against `/api/transactions/*` |
| SMTP e-mail delivery | No SMTP server | Set SMTP_* and test password reset |

## Round 2 update (1 Dec 2026)
Backend: **65 passed** (19 new in `tests/test_round2.py`). Frontend vitest: 12 passed. Lambda: 2 passed. Vite build OK. Full Docker compose stack exercised end to end (see [15-improvements-round-2.md](15-improvements-round-2.md#verification)).
