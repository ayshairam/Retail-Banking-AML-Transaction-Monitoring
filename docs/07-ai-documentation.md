# 7. Generative AI Documentation

## 7.1 Platform
- **Local LLM via Ollama** (`OLLAMA_BASE_URL`, default model `llama3.2:3b`, temperature 0.2, timeout 120 s). No customer data is sent to any external AI service and no API key is needed.
- Code: `backend/app/services/ai/` — `prompts.py` (versioned templates, `PROMPT_VERSION = "2026.11.1"`), `retrieval.py` (role-scoped database retrieval), `rag.py` (TF-IDF search over `backend/knowledge/aml_policy.md` and `customer_faq.md`), `grounding.py` (hallucination check), `ollama_client.py`, `ai_service.py`.
- Every AI output is stored with prompt version, model name, latency, sources, technique tags and grounding result.

> **Status in the build environment:** the sandbox could not download an Ollama model, so live AI generation was **not** exercised here. The API correctly returns HTTP 503 `AI_UNAVAILABLE` with the real connection error, the retrieved data and the prompt that would have been sent, and the UI shows that state. No AI output in this repository or its tests is fabricated. To enable: see §7.8.

## 7.2 Features
| # | Feature | Endpoint | Users | Prompt techniques |
|---|---|---|---|---|
| 1 | AI assistant (chat) | `POST /api/ai/chat` | Customers & staff (separate personas) | Role-based system prompt, context-based (retrieved DATA + POLICY), RAG, guardrails |
| 2a | Alert investigation report | `POST /api/ai/alerts/{id}/investigation-report` | Staff | Role-based, context-based, structured output (7 fixed sections) |
| 2b | Period compliance report | `POST /api/ai/reports/period` | Compliance | Role-based, context-based; stats computed in DB, attached separately |
| 3a | Customer spending insights | `POST /api/ai/insights` | Customers | **Zero-shot**, context-based |
| 3b | Request-for-information letter | `POST /api/ai/alerts/{id}/rfi-letter` | Staff | **Few-shot** (2 examples), role-based, automatic tipping-off check |
| 4 | Prompt-engineering lab | `GET/POST /api/ai/prompt-lab/{alert_id}` | Staff | Runs the same task with zero-shot, few-shot, role-based and context-based prompts side by side |
| — | Review workflow | `GET /api/ai/reports`, `PUT /api/ai/reports/{id}/review` | Compliance | Approve / reject / edit; download PDF/Markdown; archive PDF to S3 or local storage |

## 7.3 Prompt design
**Guardrails (appended to every system prompt):** use only facts in DATA/POLICY; otherwise say "I don't have that information in SentinelBank's records"; never invent customers, amounts, dates, alert numbers or references; quote amounts exactly; cite tags like `[D1]`, `[P2]`.

**Role-based:** staff persona = "SentinelBank AI's compliance assistant … never make final decisions"; customer persona = friendly banking assistant that **never mentions AML monitoring, risk scores or alerts** (a pending payment is "undergoing a routine review") and never asks for passwords/OTPs.

**Context-based / RAG:** a regex intent router picks retrievals: alert (`ALT-######`), transaction (`TXN…`), customer (`SBC######`), account (`7310########`), alert queue/SLA, top-risk customers, rule performance, held transactions, KPIs; for customers only their own accounts, spending (this vs last month by category) and recent transactions. Policy passages come from TF-IDF search of the knowledge base. Each block is tagged `[D#]`/`[P#]` and returned to the UI as sources.

**Structured output:** the investigation report must have exactly: Executive summary, Customer profile, Activity under review, Red-flag indicators, Mitigating factors, Recommended next steps, Draft disposition (CLEAR / CONTINUE MONITORING / REQUEST INFORMATION / ESCALATE FOR STR, "final decision rests with the compliance officer").

**Few-shot (RFI letter):** two example request/letter pairs teach a neutral tone. After generation the text is scanned for banned terms (`suspicious, money laundering, investigation, alert, aml, fraud`); any hit is shown as a failed tipping-off check that blocks approval until edited.

**Zero-shot (insights):** single instruction with three numbered outputs and fixed headings, temperature 0.4.

**Prompt lab:** task "Explain in 3 bullet points why this transaction was flagged and what an analyst should check first", run four ways (zero-shot, few-shot with two worked examples, role-based "senior AML investigator with 15 years' experience", context-based with full tagged data). Shows each prompt, answer, latency and grounding result so students can compare techniques on real alerts.

## 7.4 Hallucination control
`grounding.check()` extracts every alert number, transaction reference and ₹ amount from the model's answer and verifies each appears in the retrieved data. Unverified items are listed as warnings in the UI next to the answer. Reports are saved as `DRAFT`; nothing AI-generated is sent to customers or treated as a decision without human approval.

## 7.5 Responsible AI
| Principle | Implementation |
|---|---|
| Human oversight | Reports/letters are drafts; approve/reject/edit recorded with reviewer and time; disposition is a recommendation only |
| Transparency | Answers show sources, prompt version, model and grounding warnings; UI labels AI content |
| Privacy | Local LLM; role-scoped retrieval (a customer cannot retrieve another customer's data); no passwords/OTPs; chat history per user |
| No tipping-off | Customer persona forbids AML terms; RFI letters checked automatically |
| Fairness | Model is given only transaction facts; no protected attributes in retrieval; reviewers instructed to judge on evidence |
| Honesty about failure | When the LLM is down the API says so (503) instead of returning canned text |
| Accountability | Every AI generation, review and prompt-lab run is audit-logged |
| Limitations | Small local model can still misread numbers or omit facts; grounding check covers IDs and amounts only, not reasoning quality |

## 7.6 Evaluation plan (to run once Ollama is available)
For 10 seeded alerts: run the prompt lab; score each technique 1–5 on factual accuracy (grounding warnings = 0?), completeness (all red flags mentioned), actionability, tone; record latency. Record results in the Final Report. **These results were not produced in the build environment and must not be invented.**

## 7.7 Data used by AI
Live MongoDB data (alerts, transactions, customers, KPIs) and the two knowledge files. Synthetic demo data only.

## 7.8 Enabling the AI features (manual steps)
1. Install Ollama: https://ollama.com/download (macOS/Windows installer, or Linux `curl -fsSL https://ollama.com/install.sh | sh`).
2. `ollama serve` (if not already running as a service).
3. `ollama pull llama3.2:3b` (≈2 GB; 8 GB RAM recommended). Any other chat model works — set `OLLAMA_MODEL`.
4. Set `OLLAMA_BASE_URL=http://localhost:11434` in `backend/.env` (Docker Compose uses `http://ollama:11434`; run `docker compose exec ollama ollama pull llama3.2:3b` once).
5. Restart the API; `GET /api/ai/status` should report `available: true` and the model. The header pill in the staff portal turns green.
