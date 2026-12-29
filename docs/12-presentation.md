# 12. Final Presentation Outline (15 minutes + live demo)

| # | Slide | Content | Speaker |
|---|---|---|---|
| 1 | Title | SentinelBank AI — Detect. Analyse. Protect. Team names | All |
| 2 | Problem | Money moves before screening; opaque scores; repetitive case writing | |
| 3 | Solution | Bank + pre-posting AML + compliance workspace + ML + GenAI | |
| 4 | Users & roles | Customer, Employee, Compliance officer, Admin; permission matrix | |
| 5 | Architecture | Diagram from `03` §3.1 | |
| 6 | Transaction lifecycle | Validate → rules → score → ML → hold/post in one DB transaction | |
| 7 | AML engine | 8 rule types, 7 components, thresholds, holds, workflow, no tipping-off | |
| 8 | Data | Synthetic generator, typologies, dirty-data injection, EDA highlights | |
| 9 | Data engineering | Pandas ETL numbers; PySpark 1.12M rows in ~95 s | |
| 10 | ML | 3 models, algorithm comparison tables, why F1/PR-AUC not accuracy | |
| 11 | GenAI | 4 features, prompt techniques, RAG, grounding, human review | |
| 12 | Responsible AI & security | Human-in-the-loop, privacy (local LLM), RBAC, JWT revocation, audit | |
| 13 | Cloud | AWS architecture, IAM least privilege, CloudWatch alarms, budget | |
| 14 | Testing | 38 + 12 + 2 automated tests, crawl, workflows, defects fixed | |
| 15 | Limitations & future work | Synthetic data, AI/AWS evidence status, graph analytics, streaming | |
| 16 | Contributions & Q&A | Who built what | All |

## Live demo script (maps to the guide's 19-item checklist)
1. **Login** as customer (Aysha Iram) → dashboard. *(1, 4)*
2. Transfer money → receipt; show beneficiary saved; download statement. *(3 CRUD)*
3. Log in as compliance → overview KPIs; alert queue; open the held alert → rule evidence, score breakdown, ML probability → release with reason. *(2, 4)*
4. Show an analyst account cannot open Admin → role-based access. *(2)*
5. Admin → edit an AML rule parameter (version increments) → audit trail shows it. *(3)*
6. Data & ETL → upload `data/samples` CSV → run details: duplicates, reformatting, rejected rows. *(5, 6, 7)*
7. PySpark tab → show completed run on 1.12M rows (start a run beforehand; it takes ~1.5 min). *(8)*
8. ML Models → metrics and comparison, confusion matrix; Predict tab → live prediction. *(9, 10, 11)*
9. AI assistant: "Summarise ALT-xxxxxx"; Draft investigation report; RFI letter; Prompt lab. *(12, 13, 14)* — requires Ollama running.
10. AWS console: EC2 instance, S3 objects under `sentinelbank/etl/`, Lambda validation output, CloudWatch logs + alarms, Budget. *(15, 16, 17)* — requires deployment.
11. Architecture slide walkthrough. *(18)* · Contributions slide. *(19)*

**Backup plan:** if Ollama or AWS is unavailable on the day, show the honest unavailable state and the prepared screenshots, and say so — do not present mock-ups as live.
