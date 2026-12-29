/* CBA platform design system primitives: luxury black, metallic gold emphasis, neon-lime primary actions. */
import { forwardRef, useEffect, useRef } from "react";
import clsx from "clsx";
import { AlertTriangle, ChevronLeft, ChevronRight, Inbox, Loader2, X, FlaskConical, ArrowDown, ArrowUp } from "lucide-react";
import { titleCase } from "../../utils/format";

export const cx = clsx;

/* ---------------------------------------------------------------- Button */
const variants = {
  // lime = the signature primary action; gold = premium secondary emphasis
  primary: "bg-lime text-ground font-semibold hover:bg-lime-300 active:bg-lime-600 hover:shadow-lime",
  accent: "bg-lime text-ground font-semibold hover:bg-lime-300 active:bg-lime-600 hover:shadow-lime",
  gold: "bg-gradient-to-b from-gold-light to-gold text-ground font-semibold hover:brightness-110",
  navy: "bg-navy-700 text-ink border border-white/10 hover:bg-navy-600",
  secondary: "bg-surface-2 text-ink border border-line hover:border-white/25 hover:bg-surface-3",
  ghost: "text-ink/75 hover:bg-white/[0.05] hover:text-ink",
  "outline-light": "bg-white/[0.03] text-ink border border-white/25 hover:border-white/50 hover:bg-white/[0.07] backdrop-blur-sm",
  danger: "bg-risk text-white font-semibold hover:bg-risk-600",
  "danger-outline": "border border-risk/50 text-risk-600 bg-transparent hover:bg-risk-50",
};
const sizes = { sm: "h-8 px-3 text-[13px] gap-1.5", md: "h-10 px-4 text-[14px] gap-2", lg: "h-12 px-6 text-[15px] gap-2" };

export const Button = forwardRef(function Button({ variant = "primary", size = "md", loading, icon: Icon, className, children, disabled, ...rest }, ref) {
  return (
    <button ref={ref} disabled={disabled || loading}
      className={cx("inline-flex items-center justify-center rounded-full font-medium tracking-[0.01em] transition-[background-color,box-shadow,transform,border-color,filter] duration-200 active:scale-[0.98] disabled:opacity-45 disabled:cursor-not-allowed disabled:shadow-none whitespace-nowrap",
        variants[variant], sizes[size], className)} {...rest}>
      {loading ? <Loader2 size={16} className="animate-spin" /> : Icon ? <Icon size={size === "sm" ? 15 : 17} /> : null}
      {children}
    </button>
  );
});

/* ---------------------------------------------------------------- Form fields */
export function Field({ label, error, hint, children, htmlFor, className, required }) {
  return (
    <div className={className}>
      {label && <label htmlFor={htmlFor} className="label">{label}{required && <span className="text-risk"> *</span>}</label>}
      {children}
      {error ? <p className="mt-1 text-[12.5px] text-risk-600" role="alert">{error}</p> : hint ? <p className="mt-1 text-[12px] text-muted">{hint}</p> : null}
    </div>
  );
}

export const Input = forwardRef(function Input({ className, invalid, prefix, ...rest }, ref) {
  if (prefix) {
    return (
      <div className="relative">
        <span className="absolute left-3 top-1/2 -translate-y-1/2 text-muted text-[14px]">{prefix}</span>
        <input ref={ref} className={cx("input pl-7", invalid && "input-error", className)} aria-invalid={invalid || undefined} {...rest} />
      </div>
    );
  }
  return <input ref={ref} className={cx("input", invalid && "input-error", className)} aria-invalid={invalid || undefined} {...rest} />;
});

export const Select = forwardRef(function Select({ className, invalid, children, ...rest }, ref) {
  return <select ref={ref} className={cx("input pr-8 appearance-none bg-[url('data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%2212%22 height=%2212%22 viewBox=%220 0 24 24%22 fill=%22none%22 stroke=%22%23A3A3A0%22 stroke-width=%222%22><path d=%22M6 9l6 6 6-6%22/></svg>')] bg-no-repeat bg-[right_0.7rem_center]", invalid && "input-error", className)} {...rest}>{children}</select>;
});

export const Textarea = forwardRef(function Textarea({ className, invalid, ...rest }, ref) {
  return <textarea ref={ref} className={cx("input h-auto py-2 min-h-[88px]", invalid && "input-error", className)} {...rest} />;
});

/* ---------------------------------------------------------------- Layout bits */
export function Card({ className, children, ...rest }) {
  return <div className={cx("card", className)} {...rest}>{children}</div>;
}

export function CardHeader({ title, subtitle, action, className }) {
  return (
    <div className={cx("flex items-start justify-between gap-4 px-5 pt-4 pb-3", className)}>
      <div className="min-w-0">
        <h3 className="text-[14.5px] font-semibold tracking-tight">{title}</h3>
        {subtitle && <p className="text-[12.5px] text-muted mt-0.5">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions, eyebrow, back }) {
  return (
    <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-4 mb-7 pb-6 border-b border-line/80 animate-fade-in">
      <div className="min-w-0">
        {back}
        {eyebrow && <p className="eyebrow mb-1">{eyebrow}</p>}
        <h1 className="text-[32px] md:text-[40px] leading-[1.05] font-serif font-semibold text-ink">{title}</h1>
        {subtitle && <p className="text-muted mt-2 max-w-2xl text-[13.5px]">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Stat({ label, value, sub, icon: Icon, tone = "default", className }) {
  const tones = { default: "text-ink/80 bg-white/[0.04] border-white/10", brand: "text-gold-light bg-gold/10 border-gold/25", navy: "text-[#B9CBE0] bg-navy-700 border-white/10",
    risk: "text-risk-600 bg-risk-50 border-risk/30", warn: "text-warn-700 bg-warn-50 border-warn/30", ok: "text-ok-700 bg-ok-50 border-ok/30" };
  return (
    <Card className={cx("stat-card p-4 card-hover", className)}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] uppercase tracking-[0.14em] text-muted font-semibold">{label}</p>
          <p className="mt-2.5 text-[26px] font-display font-semibold num leading-none truncate tracking-tight">{value}</p>
          {sub && <p className="mt-2 text-[12px] text-muted">{sub}</p>}
        </div>
        {Icon && <span className={cx("h-9 w-9 shrink-0 rounded-full border grid place-items-center", tones[tone])}><Icon size={16} /></span>}
      </div>
    </Card>
  );
}

/* ---------------------------------------------------------------- Badges */
const badgeTones = {
  neutral: "bg-white/[0.04] text-ink/80 border-white/10",
  brand: "bg-brand-50 text-brand-800 border-gold/30",
  gold: "bg-brand-50 text-brand-800 border-gold/30",
  lime: "bg-lime-900 text-lime border-lime/30",
  ok: "bg-ok-50 text-ok-700 border-ok/30",
  warn: "bg-warn-50 text-warn-700 border-warn/35",
  high: "bg-high-50 text-high-600 border-high/40",
  risk: "bg-risk-50 text-risk-600 border-risk/40",
  navy: "bg-navy-700 text-[#C9D6E6] border-white/10",
  charcoal: "bg-charcoal-600 text-ink border-white/10",
  critical: "bg-[#D92D2A] text-white border-[#FF5A55] shadow-[0_0_0_3px_rgba(240,82,79,0.18)]",
};
export function Badge({ tone = "neutral", children, className, dot }) {
  return (
    <span className={cx("inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11.5px] font-semibold whitespace-nowrap", badgeTones[tone], className)}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}

// Risk is never restyled for the theme: low = green, medium = amber, high = orange-red, critical = solid red.
const LEVEL_TONE = { LOW: "ok", MEDIUM: "warn", HIGH: "high", CRITICAL: "critical" };
export const RiskBadge = ({ level, score }) => (
  <Badge tone={LEVEL_TONE[level] || "neutral"} dot>{titleCase(level)}{score != null && <span className="num opacity-80">· {score}</span>}</Badge>
);
const STATUS_TONE = {
  OPEN: "risk", UNDER_REVIEW: "warn", ESCALATED: "high", INVESTIGATING: "warn", PENDING_DECISION: "brand", CLEARED: "ok", CONFIRMED_SUSPICIOUS: "risk",
  COMPLETED: "ok", ON_HOLD: "warn", REJECTED: "risk", FAILED: "risk", ACTIVE: "ok", FROZEN: "risk", CLOSED: "neutral",
  VERIFIED: "ok", PENDING: "warn", DRAFT: "warn", APPROVED: "ok", PENDING_REVIEW: "brand", CHANGES_REQUESTED: "warn", RUNNING: "brand",
};
export const StatusBadge = ({ status, label }) => <Badge tone={STATUS_TONE[status] || "neutral"}>{label || titleCase(status)}</Badge>;

export const SyntheticTag = ({ className }) => (
  <span title="Synthetic demo data generated for this academic project" className={cx("inline-flex items-center gap-1 rounded-full bg-gold/10 border border-gold/30 px-2 py-0.5 text-[10px] font-semibold tracking-[0.12em] text-gold-light", className)}>
    <FlaskConical size={11} /> SYNTHETIC
  </span>
);

/* ---------------------------------------------------------------- States */
export function Spinner({ label = "Loading…", className }) {
  return <div className={cx("flex items-center justify-center gap-2 py-12 text-muted", className)} role="status"><Loader2 size={18} className="animate-spin" /> {label}</div>;
}

export function Skeleton({ className }) {
  return <div className={cx("relative overflow-hidden rounded-lg bg-canvas", className)}><div className="absolute inset-0 -translate-x-full animate-[shimmer_1.4s_infinite] bg-gradient-to-r from-transparent via-white/[0.06] to-transparent" /></div>;
}

export function EmptyState({ icon: Icon = Inbox, title, message, action, className }) {
  return (
    <div className={cx("flex flex-col items-center text-center py-12 px-6", className)}>
      <span className="h-12 w-12 rounded-full border border-gold/25 bg-gold/[0.06] grid place-items-center text-gold-light mb-4"><Icon size={19} /></span>
      <p className="font-serif text-[20px] font-semibold">{title}</p>
      {message && <p className="text-muted text-[13px] mt-1 max-w-sm">{message}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry, className }) {
  return (
    <div className={cx("flex items-start gap-3 rounded-xl border border-risk/25 bg-risk-50 p-4 text-[13.5px]", className)} role="alert">
      <AlertTriangle size={18} className="text-risk-600 mt-0.5 shrink-0" />
      <div className="flex-1">
        <p className="font-semibold text-risk-600">{error?.message || "Something went wrong."}</p>
        {Array.isArray(error?.details) && <ul className="mt-1 text-ink/80 list-disc pl-4">{error.details.map((d, i) => <li key={i}>{d.field ? `${d.field}: ` : ""}{d.message}</li>)}</ul>}
      </div>
      {onRetry && <Button size="sm" variant="secondary" onClick={onRetry}>Retry</Button>}
    </div>
  );
}

export function Notice({ tone = "info", title, children, icon: Icon, className }) {
  const t = { info: "bg-surface-2 border-line", warn: "bg-warn-50 border-warn/30 [&_p.font-semibold]:text-warn-700", risk: "bg-risk-50 border-risk/35 [&_p.font-semibold]:text-risk-600",
    ok: "bg-ok-50 border-ok/30 [&_p.font-semibold]:text-ok-700", brand: "bg-brand-50 border-gold/25 [&_p.font-semibold]:text-gold-light" };
  return (
    <div className={cx("flex gap-3 rounded-xl border p-3.5 text-[13px]", t[tone], className)}>
      {Icon && <Icon size={17} className="shrink-0 mt-0.5 opacity-80" />}
      <div>{title && <p className="font-semibold mb-0.5">{title}</p>}<div className="text-ink/80">{children}</div></div>
    </div>
  );
}

/* ---------------------------------------------------------------- Table + pagination */
export function DataTable({ columns, rows, onRowClick, sort, onSort, empty, rowKey = "id", dense }) {
  if (!rows?.length) return empty || <EmptyState title="No records found" message="Try adjusting your filters." />;
  return (
    <div className="overflow-x-auto">
      <table className="table-base">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} className={cx(c.align === "right" && "text-right", c.className)} aria-sort={sort?.key === c.key ? (sort.dir === "asc" ? "ascending" : "descending") : undefined}>
                {c.sortable && onSort ? (
                  <button className="inline-flex items-center gap-1 hover:text-ink uppercase" onClick={() => onSort(c.key)}>
                    {c.label}{sort?.key === c.key && (sort.dir === "asc" ? <ArrowUp size={12} /> : <ArrowDown size={12} />)}
                  </button>
                ) : c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r[rowKey] ?? i} className={cx(onRowClick && "clickable")} onClick={onRowClick ? () => onRowClick(r) : undefined}
              tabIndex={onRowClick ? 0 : undefined} onKeyDown={onRowClick ? (e) => e.key === "Enter" && onRowClick(r) : undefined}>
              {columns.map((c) => <td key={c.key} className={cx(c.align === "right" && "text-right num", dense && "py-2", c.tdClass)}>{c.render ? c.render(r) : r[c.key]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Pagination({ page, pages, total, onChange, pageSize }) {
  if (!total) return null;
  const from = (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, total);
  return (
    <div className="flex items-center justify-between gap-3 px-4 py-3 text-[12.5px] text-muted border-t border-line">
      <span className="num">{from}–{to} of {total.toLocaleString("en-IN")}</span>
      <div className="flex items-center gap-1">
        <Button size="sm" variant="ghost" icon={ChevronLeft} disabled={page <= 1} onClick={() => onChange(page - 1)} aria-label="Previous page" />
        <span className="px-2 num">Page {page} of {pages}</span>
        <Button size="sm" variant="ghost" icon={ChevronRight} disabled={page >= pages} onClick={() => onChange(page + 1)} aria-label="Next page" />
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------- Modal */
export function Modal({ open, onClose, title, children, footer, size = "md" }) {
  const ref = useRef(null);
  // Callers usually pass an inline onClose, which is a new function on every render. Keep the latest one in a
  // ref so this effect runs only when the dialog opens or closes. (Depending on onClose re-ran the effect on
  // every keystroke inside the dialog and moved focus back to the dialog container.)
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => e.key === "Escape" && closeRef.current?.();
    document.addEventListener("keydown", onKey);
    if (!ref.current?.contains(document.activeElement)) ref.current?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);
  if (!open) return null;
  const w = { sm: "max-w-md", md: "max-w-lg", lg: "max-w-2xl", xl: "max-w-4xl" }[size];
  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className="absolute inset-0 bg-black/70 backdrop-blur-[6px]" onClick={onClose} />
      <div ref={ref} tabIndex={-1} className={cx("relative w-full bg-surface border border-white/10 rounded-t-2xl sm:rounded-2xl shadow-glass animate-slide-up max-h-[90vh] flex flex-col outline-none", w)}>
        <div className="flex items-center justify-between px-6 py-4 border-b border-line">
          <h2 className="font-serif text-[23px] font-semibold leading-tight">{title}</h2>
          <button onClick={onClose} className="h-8 w-8 grid place-items-center rounded-full text-muted hover:text-ink hover:bg-white/[0.06] transition-colors" aria-label="Close"><X size={17} /></button>
        </div>
        <div className="px-6 py-5 overflow-y-auto">{children}</div>
        {footer && <div className="px-6 py-4 border-t border-line flex flex-wrap justify-end gap-2 bg-surface-2/60 rounded-b-2xl">{footer}</div>}
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------- Tabs */
export function Tabs({ tabs, value, onChange, className }) {
  return (
    <div className={cx("flex gap-1 border-b border-line overflow-x-auto", className)} role="tablist">
      {tabs.map((t) => (
        <button key={t.value} role="tab" aria-selected={value === t.value} onClick={() => onChange(t.value)}
          className={cx("px-3.5 py-3 text-[13px] font-medium border-b -mb-px whitespace-nowrap transition-colors",
            value === t.value ? "border-gold text-ink" : "border-transparent text-muted hover:text-ink")}>
          {t.label}{t.count != null && <span className={cx("ml-1.5 rounded-full px-1.5 text-[10.5px] num", value === t.value ? "bg-gold/15 text-gold-light" : "bg-white/[0.06]")}>{t.count}</span>}
        </button>
      ))}
    </div>
  );
}

/* ---------------------------------------------------------------- Key/value list */
export function KV({ items, cols = 2 }) {
  return (
    <dl className={cx("grid gap-x-6 gap-y-3", cols === 3 ? "sm:grid-cols-3" : cols === 1 ? "" : "sm:grid-cols-2")}>
      {items.filter(Boolean).map(([k, v]) => (
        <div key={k} className="min-w-0">
          <dt className="text-[11px] uppercase tracking-[0.1em] text-muted">{k}</dt>
          <dd className="text-[13.5px] font-medium mt-0.5 break-words">{v ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

/* ---------------------------------------------------------------- Score bar */
export function ScoreBar({ value, max = 100, tone }) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  const color = tone || (pct > 75 ? "bg-risk" : pct > 55 ? "bg-high" : pct > 30 ? "bg-warn" : "bg-ok");
  return <div className="h-1.5 w-full rounded-full bg-white/[0.07] overflow-hidden"><div className={cx("h-full rounded-full", color)} style={{ width: `${pct}%` }} /></div>;
}

/* ---------------------------------------------------------------- Minimal safe Markdown (AI output) */
function inline(text) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\[(?:D|P)\d+\])/g);
  return parts.map((p, i) => {
    if (/^\*\*.+\*\*$/.test(p)) return <strong key={i}>{p.slice(2, -2)}</strong>;
    if (/^`.+`$/.test(p)) return <code key={i} className="rounded bg-white/[0.06] px-1 text-[12.5px] text-gold-light">{p.slice(1, -1)}</code>;
    if (/^\[(D|P)\d+\]$/.test(p)) return <span key={i} className="mx-0.5 rounded bg-brand-50 px-1 text-[11px] font-semibold text-brand-800">{p.slice(1, -1)}</span>;
    return p;
  });
}
export function Markdown({ text, className }) {
  const lines = (text || "").split("\n");
  const out = [];
  let list = null;
  let table = null;
  const flush = () => {
    if (list) { out.push(list.ordered ? <ol key={out.length}>{list.items}</ol> : <ul key={out.length}>{list.items}</ul>); list = null; }
    if (table) { out.push(<table key={out.length}><tbody>{table.map((r, i) => <tr key={i}>{r.map((c, j) => i === 0 ? <th key={j}>{inline(c)}</th> : <td key={j}>{inline(c)}</td>)}</tr>)}</tbody></table>); table = null; }
  };
  lines.forEach((raw, i) => {
    const line = raw.trimEnd();
    if (/^\|/.test(line.trim())) {
      if (/^\|[\s:|-]+\|$/.test(line.trim())) return;
      if (list) flush();
      table = table || [];
      table.push(line.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim()));
      return;
    }
    if (table) flush();
    const ul = /^\s*[-*•]\s+(.*)/.exec(line);
    const ol = /^\s*\d+[.)]\s+(.*)/.exec(line);
    if (ul || ol) {
      const ordered = !!ol;
      if (!list || list.ordered !== ordered) { flush(); list = { ordered, items: [] }; }
      list.items.push(<li key={i}>{inline((ul || ol)[1])}</li>);
      return;
    }
    flush();
    if (/^#{1,2}\s/.test(line)) out.push(<h2 key={i}>{inline(line.replace(/^#+\s/, ""))}</h2>);
    else if (/^#{3,}\s/.test(line)) out.push(<h3 key={i}>{inline(line.replace(/^#+\s/, ""))}</h3>);
    else if (line.trim()) out.push(<p key={i}>{inline(line)}</p>);
  });
  flush();
  return <div className={cx("prose-ai text-[13.5px] leading-relaxed", className)}>{out}</div>;
}

/* ---------------------------------------------------------------- CBA additions */
export function Disclaimer({ className, light }) {
  return (
    <p className={cx("text-[11.5px] leading-snug", light ? "text-white/60" : "text-muted", className)}>
      Independent academic demonstration project. Not affiliated with or endorsed by Commonwealth Bank of Australia. All data is synthetic.
    </p>
  );
}

export function LiveDot({ on = true, label }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-[12px] font-medium text-muted">
      <span className={cx("h-2 w-2 rounded-full", on ? "bg-lime shadow-[0_0_10px_rgba(198,255,0,.7)] animate-pulse-dot" : "bg-white/20")} />{label}
    </span>
  );
}

export function SectionTitle({ title, subtitle, action, className }) {
  return (
    <div className={cx("flex items-end justify-between gap-3 mb-3", className)}>
      <div><h2 className="font-serif text-[22px] font-semibold leading-tight">{title}</h2>{subtitle && <p className="text-[12.5px] text-muted mt-0.5">{subtitle}</p>}</div>
      {action}
    </div>
  );
}

export function Progress({ value, className, tone = "bg-gradient-to-r from-gold-deep via-gold to-gold-light" }) {
  const pct = Math.max(0, Math.min(100, (value || 0) * 100));
  return <div className={cx("h-2 rounded-full bg-white/[0.07] overflow-hidden", className)} role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}><div className={cx("h-full rounded-full transition-[width] duration-700", tone)} style={{ width: `${pct}%` }} /></div>;
}

export function Segmented({ options, value, onChange, className }) {
  return (
    <div className={cx("inline-flex rounded-full border border-line bg-surface-2 p-0.5", className)} role="group">
      {options.map((o) => (
        <button key={o.value} type="button" onClick={() => onChange(o.value)} aria-pressed={value === o.value}
          className={cx("px-3.5 h-8 rounded-full text-[12.5px] font-medium transition-colors", value === o.value ? "bg-ink text-ground" : "text-muted hover:text-ink")}>{o.label}</button>
      ))}
    </div>
  );
}
