# 15. Improvements, round 2 (1 December 2026)

Independent academic demonstration, not affiliated with or endorsed by Commonwealth Bank of Australia. All data is synthetic.

This round implemented seven improvements in the order the team prioritised them, renamed the demo personas, and replaced the landing-page hero with the team's building photograph. Nothing existing was removed: authentication, JWT, password hashing, RBAC, transaction validation, the AML engine, trained models, data and environment configuration are unchanged except where described below.

## Demo personas
| Role | Name | Login |
|---|---|---|
| Admin | Dinesh Gupta | admin@cba.demo |
| Compliance officer | Vilas Sangre | compliance@cba.demo |
| Analyst 1 | Pooja Agarwal | analyst@cba.demo |
| Analyst 2 | Rumee | analyst2@cba.demo |
| Customer 1 | Aysha Iram | aysha.demo@cba.demo |
| Customer 2 | Monika M | monika.demo@cba.demo |

The password is whatever you pass as `SEED_DEMO_PASSWORD` when seeding; it is not stored in the repository.

## 1. Docker/Spark ETL integration
- **Problem:** the backend image had no Java, so the PySpark job could not run in Docker. Failures were silent, and a run left "RUNNING" after a restart stayed that way forever.
- **Image:** multi-stage build that copies the Java 21 runtime from `eclipse-temurin:21-jre` and installs `requirements-spark.txt` (PySpark 4.3.0). `INSTALL_SPARK=false` builds a slim image. The datasets are mounted read-only at `/data`. Spark output goes to the writable `api-storage` volume, owned by the non-root app user.
- **`spark_service`:**
  - Pre-flight check: PySpark installed, Java found, output folder writable, dataset folder present. `GET /api/data/spark/status` returns a list of problems, and starting a job when something is missing returns 503 `SPARK_UNAVAILABLE` with the reason.
  - Only offers CSVs that have the transaction columns, so customer files are skipped, and refuses others with `SPARK_BAD_DATASET`.
  - One job at a time, with a timeout (`SPARK_TIMEOUT_SECONDS`).
  - Interrupted runs are marked FAILED.
  - The failing exception is shown in the error.
  - A daily summary preview is returned.
- **Data & ETL page:** shows readiness, the problems, the failure reason and a daily volume chart.
- **Verified:** in the full compose stack the job processed 110,609 raw rows, kept 108,661 valid, rejected or deduplicated 1,948 and flagged 224, running as the non-root user.

## 2. ML evaluation metrics
- **`ml/evaluate_models.py`:** re-scores the saved models on the same customer-grouped test split used in training (seed 42) and writes `evaluation.json`. The headline numbers reproduce `metrics.json` exactly: ROC-AUC 0.9485, PR-AUC 0.8189, F1 0.8345, regressor R² 0.3469, silhouette 0.2844.
- **What `evaluation.json` contains:**
  - ROC and PR curves, a threshold table (0.1 to 0.9), calibration, Brier score and log loss.
  - Confusion matrix, and performance by transaction type and channel.
  - Regressor: MAE, RMSE, R², error by income band and predicted-vs-actual points.
  - Segmentation: silhouette per cluster.
- **`GET /api/ml/evaluation`** adds two things:
  - **Live feedback:** analysts' closed alerts compared with the ML score. It is marked "not yet reliable" below 30 closed alerts; there are 7 today.
  - **Drift:** PSI and mean shift per feature between the training baseline and recent transactions. It currently shows a large shift (PSI about 1.0) because the seeded demo data was generated differently from the training data. This is reported as found, not hidden.
- **Where to see it:** ML workspace, "Evaluation & monitoring" tab.

## 3. Human approval for AI-generated reports
- **Workflow:** DRAFT → PENDING_REVIEW → APPROVED (locked) / REJECTED / CHANGES_REQUESTED → edit → resubmit.
- **Edits:** every edit is versioned with a reason.
- **Four-eyes rule:** the person who generated, edited or submitted a report cannot approve it (`FOUR_EYES_REQUIRED`).
- **Grounding:** if the grounding check flagged unverified values, approval needs a written justification of at least 20 characters.
- **Approval:** stores a SHA-256 of the approved text and locks the report.
- **Downloads and archiving:** downloads of unapproved reports are stamped "DRAFT - NOT APPROVED", and only approved reports can be archived.
- **Audit:** every step is audited and written to the alert's history.
- **Endpoints:** `PUT /api/ai/reports/{id}/content`, `POST /api/ai/reports/{id}/submit`, `PUT /api/ai/reports/{id}/review` (APPROVED / REJECTED / CHANGES_REQUESTED).

## 4. Evidence and document uploads
- **Upload:** `POST /api/cases/{id}/evidence/upload` (multipart).
- **Allowed files:** PDF, PNG, JPEG, DOCX, XLSX, CSV, TXT and EML. Up to 10 MB each and 50 per case.
- **Checks on upload:**
  - The file signature must match the extension, so a renamed .exe is refused.
  - Text formats must be UTF-8.
  - File names are sanitised.
  - Duplicate files in the same case are refused.
- **Storage:** files go to S3 or local storage under `evidence/<case>/`, with the SHA-256 recorded and a timeline event added.
- **Download:** `GET /api/cases/{id}/evidence/{eid}/download` re-checks the hash before serving the file. On a mismatch it returns 409 `INTEGRITY_CHECK_FAILED` and writes an audit record. Responses are sent as attachments with `nosniff`.
- **Case page:** has an "Upload document" dialog and download buttons that show the hash.

## 5. Audit and security controls
- **Tamper-evident audit log:**
  - Each record has a sequence number and a SHA-256 hash over its content plus the previous hash.
  - The chain head advances with a compare-and-set, and a unique index on the sequence number guards against forks.
  - `GET /api/admin/security/audit-verify` walks the chain and reports the first modified, missing or re-ordered record.
  - The admin overview has a "Verify audit chain" button.
- **Server-side sessions:** every sign-in creates a session record.
  - 30 minutes of inactivity signs the session out (`SESSION_IDLE_MINUTES`).
  - Admins can see active sessions and revoke one, or "sign out everywhere" for a user.
  - Users can sign out their other sessions from Security settings.
- **Access-denied auditing:** refused privileged requests are recorded as `ACCESS_DENIED` (throttled).
- **Customer record views:** viewing a customer's record or risk profile is audited as `CUSTOMER_RECORD_VIEWED` (throttled per user and customer).
- **Headers:** CSP `default-src 'none'; frame-ancestors 'none'` on API responses, Permissions-Policy, COOP, and HSTS in production. nginx sends CSP and Permissions-Policy for the app.
- **Rate limits:** AI chat 20/min, report generation 6/min, evidence uploads 20/min per user.

## 6. AWS deployment of selected services
- **Contents:** a CloudFormation stack (`infra/aws/cloudformation/cba-demo.yaml`), `infra/aws/deploy.sh`, `docker-compose.aws.yml` and a rewritten EC2 script.
- **Services:**
  - EC2 running the compose stack, with IMDSv2, an encrypted volume and auto-recover.
  - ECR for the images, which are built on your machine.
  - S3 (private, encrypted, versioned, TLS-only).
  - SSM Parameter Store, with the JWT secret as a SecureString created by the script.
  - A least-privilege IAM instance role with Session Manager instead of SSH.
  - CloudWatch Logs through the `awslogs` driver, with metric filters and alarms for 5xx, failed sign-ins, ACCESS_DENIED, CPU and status checks.
  - SNS and an AWS Budget.
- **Access rule:** the app is reachable only from `AllowedCidr` (your IP), and the template and script both refuse `0.0.0.0/0`.
- **Status: not deployed.** There is no AWS account in the build environment. The template passes `cfn-lint`, the scripts pass `bash -n`, and the compose override renders. See [09-aws-deployment.md](09-aws-deployment.md).

## 7. Streaming transaction processing
- **Processor (`app/streaming`):** a background thread in the API reads a MongoDB change stream on `transactions`, using the replica set the platform already requires.
  - The resume token is persisted, so a restart continues where it left off.
  - If the collection is dropped (for example by `seed_demo --reset`), the stream reopens.
- **Per-minute windows:** count, volume, flagged and held transactions, and risk mix. Stored in `stream_windows`.
- **Cross-customer detectors** that the per-transaction rules cannot see:
  - **FAN_IN:** 4 or more different senders to one account within 30 minutes.
  - **BURST:** 6 or more outgoing transactions from one account within 10 minutes.
  - Signals are leads for an analyst, stored in `stream_signals` and reviewable. Nothing is blocked automatically.
- **Push to the browser:** `GET /api/stream/events` uses Server-Sent Events with the Bearer token sent in a header, and nginx has unbuffered proxying for it. The Live monitoring page shows a "Live" badge, a per-minute chart and detector signals, and falls back to polling if the connection drops.
- **Demo traffic:** `python -m scripts.simulate_activity --fan-in --burst` signs in as synthetic customers and posts `[SIM]` transactions through the real API, so every event is genuine engine output on synthetic data.

## Ollama ("not reachable at http://host.docker.internal:11434")
- **Cause:** the API container expects Ollama on your computer, and either it isn't running or the model isn't downloaded.
- **Option A, Ollama on your computer:**
  1. Open the Ollama app, or run `ollama serve`.
  2. Run `ollama pull llama3.2:3b`.
  3. Check that http://localhost:11434 says "Ollama is running".
- **Option B, Ollama in Docker:** run `OLLAMA_BASE_URL=http://ollama:11434 docker compose --profile ollama up -d`, then `docker compose exec ollama ollama pull llama3.2:3b`.
- **Check:** `docker compose exec backend python -m scripts.check_ollama` prints what is wrong and what to do. The AI pages show the same instructions.

## New collections
`user_sessions` (TTL), `audit_chain_state`, `stream_windows` (TTL), `stream_signals`, `stream_state`. Indexes are created at start-up.

## Verification
- **Backend:** 65 pytest tests pass, 19 of them new for this round:
  - Spark pre-flight and dataset filtering.
  - ML evaluation matches the saved metrics.
  - The full approval workflow, including four-eyes, locking and archiving.
  - Grounding justification.
  - Evidence type, size, duplicate and integrity checks.
  - Audit chain tamper detection.
  - Idle timeout, revocation and sign-out-everywhere.
  - Access-denied audit and security headers.
  - Stream detectors, the live processor, and recovery after a collection drop.
- **Frontend:** 12 vitest tests pass, and the Vite build succeeds.
- **Lambda validator:** 2 tests pass.
- **Full Docker stack** (mongo, backend, frontend, built from these Dockerfiles):
  - Health check passed and seeding worked.
  - The PySpark job completed.
  - A deposit appeared on the SSE stream through nginx.
  - Evidence upload and download passed the hash check.
  - The audit chain verified valid over 1,925 records.
- **Bugs found and fixed by that run:**
  - The Spark page defaulted to the customers CSV.
  - The live stream stopped after `seed_demo --reset`.
- **Not run:** the Ollama container, and anything on AWS.

## Landing page
The hero uses the team's building photograph (`frontend/public/images/cba-landing-hero.png`) under a dark gradient, with a fixed outlined "Sign in" button. The photograph shows the real bank's signage. The app's own logo stays the original geometric mark, and the disclaimer stays on the sign-in screens and in the footer. Do not host the landing or sign-in pages publicly.

## Fixes, 2 December 2026
**Typing lost focus after every keystroke (all dialogs).**
- **Cause:** the shared `Modal` component re-ran its "focus the dialog" effect whenever its `onClose` prop changed. Every page passes an inline `onClose={() => ...}`, which is a new function on each render, and each keystroke re-renders the page. So after every character, focus jumped from the field to the dialog container.
- **Fix:** the effect now runs only when the dialog opens or closes, keeps the latest `onClose` in a ref, and never takes focus away from a field inside the dialog. There is no refocusing workaround.
- **Checked:** continuous typing and deleting in a real browser across the review dialog, case dialogs, staff users, AML rules, countries, every search and filter field, the AI assistant, Customer 360, security settings and the customer payment, transfer and profile forms. A regression test (`src/test/modal-focus.test.jsx`) fails on the old component and passes on the new one.

**Approve/Reject in "Review AI draft" did nothing.**
- **Cause 1:** the reviewer-notes box was affected by the focus bug above. Notes could not reach the required 5 characters, so Approve and Reject stayed disabled.
- **Cause 2:** in round 2 the backend accepted a decision only after a separate "Submit for approval" step, while the dialog was offered on drafts.
- **Fix:** a second compliance officer or an admin can now approve, reject or request changes on a draft directly. Submitting first is still available but optional. The rest of the workflow is unchanged:
  - Reviewer notes are required, with a live hint in the dialog.
  - The four-eyes rule still applies: the author's Review button is disabled, with an explanation.
  - Reviewer identity, role and time are stored, and the original AI text stays in `content`. Edits go to `content_reviewed` and `versions`.
  - Approved and rejected reports are locked.
  - The status change is an atomic compare-and-set, so a double click or two reviewers at once can't record two decisions (`ALREADY_REVIEWED`).
  - All three buttons are disabled while a decision is being saved.
  - On success, the dialog closes, a toast confirms, and the page and list show the new status.
- **Tests:** 5 new backend tests (approve with edits and persistence, reject, empty notes, authorization including four-eyes and admin, concurrent review) and a browser run of approve and reject as the admin on a report generated by the compliance officer.
- **Demo tip:** with one compliance officer persona, generate reports as Vilas Sangre (`compliance@cba.demo`) and review them as Dinesh Gupta (`admin@cba.demo`), or the other way round.
