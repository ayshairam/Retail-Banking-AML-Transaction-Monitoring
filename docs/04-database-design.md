# 4. Database Design (MongoDB)

Database: `sentinelbank` (tests use `sentinelbank_test`). MongoDB runs as a replica set so money movement uses multi-document ACID transactions. Collections, validators and indexes are created idempotently at API start-up (`app/database/indexes.py`).

## 4.1 Collections
| Collection | Purpose | Key fields | Indexes |
|---|---|---|---|
| `users` | Login identities (all roles) | email, password_hash (Argon2), role, is_active, failed_logins, locked_until, token_version | email unique; role |
| `customers` | KYC/profile, risk rating | user_id, customer_number (SBC######), full_name, dob, occupation, annual_income, risk_level, risk_history[] | customer_number unique; user_id unique (sparse); email; phone; risk_level; text(full_name, email, customer_number) |
| `accounts` | Bank accounts | customer_id, account_number (7310########), type SAVINGS/CURRENT, account_type SAVINGS/CURRENT, balance, held_amount, status ACTIVE/FROZEN/CLOSED | account_number unique; customer_id; status |
| `transactions` | Every money movement | reference (TXN…), type, amount, account_id, counterparty_account_id, status COMPLETED/ON_HOLD/REJECTED/FAILED, balance_after, risk{score, level, breakdown, inputs, rule_hits, ml}, hold{reason, since, decision, decided_by…}, idempotency_key | reference unique; (customer_id, created_at); (account_id, created_at); (counterparty_account_id, created_at); status; risk.level; idempotency_key unique-partial |
| `beneficiaries` | Saved payees | customer_id, nickname, account_number | (customer_id, account_number) unique |
| `aml_rules` | Configurable rules | code, rule_type, parameters, severity, score_weight, enabled, version, history[] | code unique; rule_type |
| `location_risk` | Country risk table | country, name, risk_score, category | country unique |
| `aml_alerts` | Alerts and case workflow | alert_number (ALT-######), transaction_id, customer_id, severity, status, risk_score, rule_hits, ml, assigned_to, sla_due_at, history[], comments[] | alert_number unique; (status, severity, created_at); customer_id; transaction_id; assigned_to |
| `audit_logs` | Append-only audit trail | action, actor_email, actor_role, entity_type, entity_id, details, ip, created_at | created_at; actor_id; (entity_type, entity_id); action |
| `notifications` | In-app notifications | user_id, kind, title, body, read | (user_id, read, created_at) |
| `revoked_tokens` | Logged-out JWT ids | jti, expires_at | jti unique; **TTL** on expires_at |
| `password_resets` | Hashed reset tokens | token_hash, user_id, expires_at, used | token_hash unique; **TTL** |
| `login_events` | Login history | user_id, success, ip, user_agent | (user_id, created_at) |
| `ai_reports` | AI drafts + review | kind, status DRAFT/APPROVED/REJECTED, content, sources, prompt_version, model, reviewed_by, archive | alert_id; created_at |
| `ai_chats` | Assistant history | user_id, question, answer, sources, warnings | (user_id, created_at) |
| `etl_runs` | ETL & Spark runs | source, status, stats, steps, files, rejected_preview | started_at |
| `imported_transactions` | Clean rows from ETL | etl_run_id, source_txn_id, … , screening_flags | source_txn_id unique; etl_run_id |
| `analytics_daily`, `analytics_customer_monthly` | ETL/Spark aggregates | (date, source) / (customer_ref, month) | unique compound keys |
| `ml_predictions` | Prediction log | model, inputs, output, user, created_at | created_at; model |
| `report_files` | Archive of approved AI report PDFs | kind, ref_id, title, stored{backend, key/uri}, created_by, created_at | — |
| `system_settings` | Thresholds (hold, alert, ML) | key, value, updated_by, updated_at | key unique |

## 4.2 Validators (JSON Schema, `validationLevel: moderate`)
- `users`: required email, password_hash, role, full_name, is_active, created_at; role ∈ {CUSTOMER, EMPLOYEE, COMPLIANCE_OFFICER, ADMIN}.
- `accounts`: required account_number, customer_id, account_type, balance, status, currency; balance ≥ 0; status ∈ {ACTIVE, FROZEN, CLOSED}; account_type ∈ {SAVINGS, CURRENT}.
- `transactions`: amount ≥ 0.01; type ∈ {DEPOSIT, WITHDRAWAL, TRANSFER, PAYMENT}; status ∈ {COMPLETED, ON_HOLD, REJECTED, FAILED}.
- `aml_alerts`: status ∈ {OPEN, UNDER_REVIEW, ESCALATED, CLEARED, CONFIRMED_SUSPICIOUS}; severity ∈ {LOW…CRITICAL}; risk_score 0–100.
- `aml_rules`: required code, name, rule_type, enabled, severity, parameters.
The API validates first (Pydantic); validators are a second line of defence against bad writes from scripts.

## 4.3 Relationships
```
users 1─1 customers 1─* accounts 1─* transactions *─0..1 aml_alerts
customers 1─* beneficiaries        aml_rules ─(rule_hits)→ transactions/alerts
users 1─* notifications, ai_chats, login_events      etl_runs 1─* imported_transactions
```
References are stored as `ObjectId`; denormalised display fields (customer_name, account_number) are copied onto alerts/transactions to avoid joins in hot list views.

## 4.4 Consistency rules
- Debit uses `update_one({_id, $expr: {$gte: [{$subtract: ["$balance", "$held_amount"]}, amount]}}, {$inc: …})` inside the session — a concurrent overdraft fails rather than going negative.
- Held transactions increase `held_amount`; release posts and un-reserves, rejection only un-reserves.
- Idempotency key: partial unique index means a retried request returns the original transaction.
- Users are never hard-deleted (audit integrity).

## 4.5 Backups
Local: `mongodump --uri "$MONGODB_URI" --out backup/`. AWS: EBS snapshot of the data volume (Data Lifecycle Manager daily) — documented in `09-aws-deployment.md`.
