import { SlidersHorizontal, Gauge, BrainCircuit, Sparkles, Siren, Database, BarChart3, ScrollText, Wallet } from "lucide-react";
import InfoPage from "./InfoPage";

const F = [
  [Wallet, "Digital banking", ["Savings and current accounts", "Deposits, withdrawals, transfers and bill payments", "Beneficiaries, daily limits and idempotent payments", "PDF and CSV statements", "In-app notifications and security history"]],
  [SlidersHorizontal, "Configurable AML rules", ["Eight rule types with validated parameters", "Enable, disable and tune thresholds from the UI", "Version history and mandatory change reasons", "Location risk table maintained by administrators"]],
  [Gauge, "Explainable risk scoring", ["0–100 score from seven weighted components", "Per-transaction breakdown stored for audit", "Hold-for-review threshold configurable at runtime"]],
  [BrainCircuit, "Machine learning", ["Suspicious-transaction classifier (4 algorithms compared)", "Next-month outflow forecast (regression)", "K-Means customer segmentation", "Isolation Forest anomaly experiment", "Metrics, confusion matrix and EDA charts in the app"]],
  [Sparkles, "Generative AI (local Ollama LLM)", ["Compliance and customer chat assistants grounded in live data", "Investigation reports and period reports", "No-tipping-off information request letters", "Prompt lab comparing zero-shot, few-shot, role and context prompting", "Hallucination check that flags unverifiable numbers"]],
  [Siren, "Alert investigation", ["Severity, SLA and assignment", "Comments, escalation and dispositions", "Held transaction release or rejection", "Customer risk profile and related alerts"]],
  [Database, "Data engineering", ["CSV and Excel upload with validation and rejection reports", "Pandas ETL with cleaning, enrichment and batch screening", "PySpark job for large datasets", "Raw, processed and rejected files stored on S3"]],
  [BarChart3, "Analytics", ["Compliance overview and risk analytics dashboards", "MongoDB aggregation pipelines, no hard-coded figures", "CSV exports of alerts and transactions"]],
  [ScrollText, "Governance", ["Append-only audit trail", "Role-based access control on every API", "Human review status on every AI output"]],
];

export default function Features() {
  return (
    <InfoPage eyebrow="Platform" title="Everything needed from transaction to audit trail"
      intro="One application covers the complete journey: customer transaction, AML evaluation, risk scoring, ML prediction, alerting, investigation, AI-assisted reporting and audit.">
      <div className="grid gap-5 sm:grid-cols-2">
        {F.map(([Icon, t, items]) => (
          <div key={t} className="rounded-2xl border border-white/[0.08] bg-surface p-6 card-hover">
            <div className="flex items-center gap-3"><span className="h-10 w-10 rounded-full border border-gold/30 bg-gold/[0.08] text-gold-light grid place-items-center"><Icon size={17} strokeWidth={1.6} /></span><h3 className="font-serif font-semibold text-[23px]">{t}</h3></div>
            <ul className="mt-3 space-y-1.5 text-[14px] text-ink/80">{items.map((i) => <li key={i} className="flex gap-2"><span className="text-gold">—</span>{i}</li>)}</ul>
          </div>
        ))}
      </div>
    </InfoPage>
  );
}
