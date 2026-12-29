/* Banking display helpers shared by customer and staff pages. */
import { ArrowDownLeft, ArrowUpRight, Wallet } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge, StatusBadge, SyntheticTag, cx } from "./ui";
import { money, dateTime, titleCase } from "../utils/format";

export const TXN_TYPES = ["DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT"];
export const TXN_STATUSES = ["COMPLETED", "ON_HOLD", "REJECTED"];

export function counterpartyLabel(t) {
  if (t.type === "PAYMENT") return t.payee?.name ? `${t.payee.name} · ${titleCase(t.payee.category)}` : "Bill payment";
  if (t.type === "TRANSFER") return t.direction === "CREDIT" ? `From ${t.account_number}` : `To ${t.counterparty_account_number || "—"}`;
  if (t.type === "DEPOSIT") return t.description || "Cash / cheque deposit";
  return t.description || "Withdrawal";
}

export function Amount({ t, className }) {
  const credit = t.direction === "CREDIT";
  return <span className={cx("num font-semibold", credit ? "text-ok-700" : "text-ink", t.status === "REJECTED" && "line-through opacity-60", className)}>{credit ? "+" : "−"}{money(t.amount)}</span>;
}

export function DirectionIcon({ t }) {
  const credit = t.direction === "CREDIT";
  return (
    <span className={cx("h-9 w-9 rounded-lg grid place-items-center shrink-0", credit ? "bg-ok-50 text-ok-700" : "bg-white/[0.05] text-ink/80")}>
      {credit ? <ArrowDownLeft size={17} /> : <ArrowUpRight size={17} />}
    </span>
  );
}

export function TxnRow({ t, to }) {
  return (
    <Link to={to} className="flex items-center gap-3 px-5 py-3 hover:bg-canvas/60 transition-colors">
      <DirectionIcon t={t} />
      <div className="min-w-0 flex-1">
        <p className="text-[13.5px] font-medium truncate">{counterpartyLabel(t)}</p>
        <p className="text-[12px] text-muted">{titleCase(t.type)} · {dateTime(t.created_at)}</p>
      </div>
      <div className="text-right">
        <Amount t={t} />
        {t.status !== "COMPLETED" && <div className="mt-0.5"><StatusBadge status={t.status} label={t.status === "ON_HOLD" ? "Pending review" : undefined} /></div>}
      </div>
    </Link>
  );
}

export function AccountCard({ a, to, compact }) {
  return (
    <Link to={to} className="group block rounded-2xl overflow-hidden border border-white/10 shadow-card hover:border-gold/30 hover:shadow-lift transition-shadow">
      <div className="relative bg-[linear-gradient(140deg,#1E2025_0%,#0E0F12_60%,#1A222D_100%)] text-ink p-5">
        <span className="absolute inset-0 bg-[radial-gradient(60%_90%_at_100%_0%,rgba(214,179,106,0.14),transparent_70%)]" aria-hidden="true" />
        <div className="relative flex items-start justify-between">
          <span className="h-9 w-9 rounded-lg bg-[linear-gradient(145deg,#F4E5C2,#D6B36A_45%,#8F6E2F)] text-ground grid place-items-center"><Wallet size={17} /></span>
          <div className="flex gap-1.5">{a.is_synthetic && <SyntheticTag />}<StatusBadge status={a.status} /></div>
        </div>
        <p className="relative mt-4 text-[12px] text-white/60">{a.account_type === "CURRENT" ? "Everyday account" : "Savings account"}</p>
        <p className="relative num text-[13px] tracking-[0.12em] text-white/85">{a.account_number?.replace(/(\d{4})(?=\d)/g, "$1 ")}</p>
        <p className={cx("relative mt-3 font-display font-bold num", compact ? "text-[22px]" : "text-[26px]")}>{money(a.balance)}</p>
        {a.held_amount > 0 && <Badge tone="warn" className="relative mt-2">{money(a.held_amount)} pending review</Badge>}
      </div>
      <div className="bg-surface px-5 py-2.5 flex items-center justify-between text-[12.5px]">
        <span className="text-muted">Available {money(a.balance - (a.held_amount || 0))}</span>
        <span className="font-semibold group-hover:underline decoration-brand-500 decoration-2 underline-offset-2">View</span>
      </div>
    </Link>
  );
}
