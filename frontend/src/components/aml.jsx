/* AML-specific display components shared by the staff portal. */
import { Badge, ScoreBar, cx } from "./ui";
import { pct, titleCase } from "../utils/format";

export const ALERT_STATUSES = ["OPEN", "UNDER_REVIEW", "ESCALATED", "CLEARED", "CONFIRMED_SUSPICIOUS"];
export const SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
export const TRANSITIONS = {
  OPEN: ["UNDER_REVIEW", "ESCALATED", "CLEARED", "CONFIRMED_SUSPICIOUS"],
  UNDER_REVIEW: ["ESCALATED", "CLEARED", "CONFIRMED_SUSPICIOUS"],
  ESCALATED: ["UNDER_REVIEW", "CLEARED", "CONFIRMED_SUSPICIOUS"],
  CLEARED: [], CONFIRMED_SUSPICIOUS: [],
};
export const FINAL = ["CLEARED", "CONFIRMED_SUSPICIOUS"];
export const COMPONENTS = [
  ["amount", "Amount", 20], ["velocity", "Velocity", 15], ["geography", "Geography", 15], ["customer", "Customer profile", 10],
  ["behaviour", "Behaviour", 10], ["rules", "Rules triggered", 20], ["ml", "ML model", 10],
];
const REASON_LABEL = { RULES: "Rule hit", ML_MODEL: "ML model", RISK_SCORE: "Risk score", HOLD: "Held" };

export function RiskBreakdown({ breakdown }) {
  if (!breakdown) return null;
  return (
    <div className="space-y-2.5">
      {COMPONENTS.map(([k, label, max]) => (
        <div key={k}>
          <div className="flex justify-between text-[12.5px]"><span className="text-ink/80">{label}</span><span className="num font-semibold">{breakdown[k] ?? 0}<span className="text-muted font-normal">/{max}</span></span></div>
          <div className="mt-1"><ScoreBar value={breakdown[k] ?? 0} max={max} tone="bg-gold" /></div>
        </div>
      ))}
    </div>
  );
}

export function ReasonChips({ reasons }) {
  return <div className="flex flex-wrap gap-1">{(reasons || []).map((r) => <Badge key={r} tone={r === "ML_MODEL" ? "brand" : "neutral"}>{REASON_LABEL[r] || titleCase(r)}</Badge>)}</div>;
}

export function MLVerdict({ ml }) {
  if (!ml) return <p className="text-[13px] text-muted">No ML score recorded.</p>;
  if (!ml.available) return <p className="text-[13px] text-muted">ML model was unavailable when this was scored{ml.reason ? `: ${ml.reason}` : ""}. Rules still applied.</p>;
  const p = ml.probability_suspicious;
  return (
    <div>
      <div className="flex items-baseline justify-between"><span className="text-[12.5px] text-muted">Probability suspicious</span><span className={cx("num text-[20px] font-bold", p >= 0.85 ? "text-risk-600" : p >= 0.5 ? "text-warn-700" : "text-ok-700")}>{pct(p)}</span></div>
      <div className="mt-1.5"><ScoreBar value={p * 100} /></div>
      <p className="text-[12px] text-muted mt-2">{ml.algorithm} · {ml.model} v{ml.version} · predicted {titleCase(ml.predicted_label)}</p>
    </div>
  );
}

export function RuleHits({ rules }) {
  if (!rules?.length) return <p className="text-[13px] text-muted">No rule was triggered. The alert came from the risk score or ML model.</p>;
  return (
    <ul className="space-y-2.5">
      {rules.map((r) => (
        <li key={r.code} className="rounded-xl border border-line p-3">
          <div className="flex flex-wrap items-center gap-2"><span className="font-semibold text-[13.5px]">{r.name}</span><Badge tone={r.severity === "HIGH" || r.severity === "CRITICAL" ? "risk" : "warn"}>{titleCase(r.severity)}</Badge>
            <span className="text-[11.5px] text-muted num ml-auto">{r.code} · v{r.rule_version} · +{r.score_weight}</span></div>
          <p className="text-[13px] text-ink/80 mt-1">{r.reason}</p>
        </li>
      ))}
    </ul>
  );
}
