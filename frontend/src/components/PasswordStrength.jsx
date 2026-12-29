import { CheckCircle2, Circle } from "lucide-react";
import { cx } from "./ui";

export const PASSWORD_RULES = {
  required: "Choose a password",
  validate: (v) => (v.length >= 10 && /[A-Z]/.test(v) && /[a-z]/.test(v) && /\d/.test(v) && /[^A-Za-z0-9]/.test(v))
    || "At least 10 characters with upper and lower case letters, a number and a symbol",
};

export function passwordScore(v = "") {
  const checks = [v.length >= 10, /[A-Z]/.test(v) && /[a-z]/.test(v), /\d/.test(v), /[^A-Za-z0-9]/.test(v)];
  let score = checks.filter(Boolean).length;
  if (score === 4 && v.length >= 14) score = 5;
  return { score, checks };
}

const LABELS = ["Too weak", "Weak", "Fair", "Good", "Strong", "Very strong"];
const COLORS = ["bg-line", "bg-risk", "bg-warn", "bg-warn", "bg-ok", "bg-ok"];

/* Strength meter mirrors the backend rule (10+ chars, mixed case, digit, symbol). */
export function PasswordStrength({ value = "" }) {
  const { score, checks } = passwordScore(value);
  const items = [["10+ characters", checks[0]], ["Upper & lower case", checks[1]], ["A number", checks[2]], ["A symbol", checks[3]]];
  return (
    <div className="mt-2" aria-live="polite">
      <div className="flex gap-1" aria-hidden="true">
        {[1, 2, 3, 4, 5].map((i) => <span key={i} className={cx("h-1.5 flex-1 rounded-full transition-colors", score >= i ? COLORS[score] : "bg-line")} />)}
      </div>
      <p className="mt-1 text-[11.5px] font-semibold text-muted">Password strength: <span className={score >= 4 ? "text-ok-700" : score >= 2 ? "text-warn-700" : "text-risk-600"}>{value ? LABELS[score] : "—"}</span></p>
      <ul className="mt-1.5 grid grid-cols-2 gap-1 text-[12px]">
        {items.map(([l, ok]) => <li key={l} className={cx("flex items-center gap-1.5", ok ? "text-ok-700" : "text-muted")}>{ok ? <CheckCircle2 size={13} /> : <Circle size={13} />}{l}</li>)}
      </ul>
    </div>
  );
}
