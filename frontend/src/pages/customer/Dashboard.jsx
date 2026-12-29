import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowDownToLine, ArrowUpFromLine, Bell, CalendarClock, Lightbulb, PiggyBank, Plus, Receipt, Send, Sparkles, Target, Trash2, TrendingDown, TrendingUp,
} from "lucide-react";
import { Bars, Donut, SERIES } from "../../components/charts";
import { AccountCard, TxnRow } from "../../components/banking";
import {
  Button, Card, CardHeader, EmptyState, ErrorState, Field, Input, Modal, Notice, Progress, Select, Skeleton, SyntheticTag, cx,
} from "../../components/ui";
import { Me } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { compactMoney, date, money, timeAgo } from "../../utils/format";

const ACTIONS = [
  { to: "/app/transfer", label: "Transfer", icon: Send },
  { to: "/app/pay", label: "Pay bills", icon: Receipt },
  { to: "/app/deposit", label: "Deposit", icon: ArrowDownToLine },
  { to: "/app/withdraw", label: "Withdraw", icon: ArrowUpFromLine },
];
export const monthLabel = (m) => new Date(`${m}-01T00:00:00`).toLocaleDateString("en-AU", { month: "short", year: "2-digit" });
const greeting = () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"; };

function GoalModal({ open, onClose, accounts, onSaved }) {
  const toast = useToast();
  const [form, setForm] = useState({ name: "", target_amount: "", account_id: "", target_date: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const save = async () => {
    setBusy(true); setErr(null);
    try {
      await Me.addGoal({ name: form.name, target_amount: Number(form.target_amount), account_id: form.account_id || accounts[0]?.id, target_date: form.target_date || null });
      toast.success("Savings goal added.");
      setForm({ name: "", target_amount: "", account_id: "", target_date: "" });
      onSaved(); onClose();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open={open} onClose={onClose} title="New savings goal" size="sm"
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button variant="accent" loading={busy} onClick={save} disabled={form.name.length < 2 || !(Number(form.target_amount) > 0)}>Save goal</Button></>}>
      {err && <ErrorState error={err} className="mb-3" />}
      <div className="space-y-3">
        <Field label="Goal name" htmlFor="gname"><Input id="gname" value={form.name} maxLength={60} placeholder="e.g. Holiday fund" onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
        <Field label="Target amount" htmlFor="gamt"><Input id="gamt" type="number" min="1" value={form.target_amount} onChange={(e) => setForm({ ...form, target_amount: e.target.value })} /></Field>
        <Field label="Track against account" htmlFor="gacc" hint="Progress is that account's current balance against the target.">
          <Select id="gacc" value={form.account_id} onChange={(e) => setForm({ ...form, account_id: e.target.value })}>
            {accounts.map((a) => <option key={a.id} value={a.id}>{a.account_type === "CURRENT" ? "Everyday" : "Savings"} · {a.account_number.slice(-4)}</option>)}
          </Select>
        </Field>
        <Field label="Target date (optional)" htmlFor="gdate"><Input id="gdate" type="date" value={form.target_date} onChange={(e) => setForm({ ...form, target_date: e.target.value })} /></Field>
      </div>
    </Modal>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const toast = useToast();
  const dash = useAsync(() => Me.dashboard(), []);
  const ins = useAsync(() => Me.insights(), []);
  const notes = useAsync(() => Me.notifications({ page_size: 4 }), []);
  const [goalOpen, setGoalOpen] = useState(false);
  const first = user?.full_name?.split(" ")[0];
  if (dash.error) return <ErrorState error={dash.error} onRetry={dash.reload} />;
  const data = dash.data;
  const i = ins.data;
  const held = data ? data.total_balance - data.available_balance : 0;
  const cmp = i?.comparison;

  const removeGoal = async (g) => {
    try { await Me.deleteGoal(g.id); toast.success("Goal removed."); ins.reload(); } catch (e) { toast.error(apiError(e).message); }
  };

  return (
    <>
      {/* Hero */}
      <section className="rounded-[22px] border border-white/10 bg-[linear-gradient(135deg,#17191D_0%,#0C0D0F_55%,#1A222D_100%)] text-ink overflow-hidden relative shadow-glass">
        <span className="absolute inset-0 bg-[radial-gradient(55%_90%_at_85%_10%,rgba(214,179,106,0.16),transparent_70%)]" aria-hidden="true" />
        <span className="absolute inset-x-8 top-0 gold-rule" aria-hidden="true" />
        <div className="relative p-6 md:p-8 grid gap-6 lg:grid-cols-[1.2fr_1fr] items-end">
          <div>
            <p className="text-white/60 text-[13px]">{new Date().toLocaleDateString("en-AU", { weekday: "long", day: "numeric", month: "long" })}</p>
            <h1 className="font-serif text-ink text-[34px] md:text-[42px] font-semibold mt-1 leading-[1.05]">{greeting()}{first ? <>, <span className="italic text-gold-grad">{first}</span></> : ""}</h1>
            <div className="mt-5">
              <p className="eyebrow">Total balance</p>
              {dash.loading ? <Skeleton className="h-10 w-56 mt-2 bg-white/10" /> : (
                <p className="text-[38px] md:text-[44px] font-display font-extrabold num leading-tight">{money(data.total_balance)}</p>
              )}
              {data && <p className="text-white/60 text-[13px] mt-1">Available {money(data.available_balance)} across {data.accounts.length} account{data.accounts.length === 1 ? "" : "s"}</p>}
            </div>
          </div>
          <div className="grid grid-cols-4 gap-2">
            {ACTIONS.map(({ to, label, icon: I }) => (
              <Link key={to} to={to} className="group flex flex-col items-center gap-2 rounded-xl bg-white/[0.06] hover:bg-white/[0.12] border border-white/10 px-2 py-3.5 transition-colors">
                <span className="h-10 w-10 rounded-full bg-[linear-gradient(145deg,#F4E5C2,#D6B36A_45%,#8F6E2F)] text-ground shadow-[0_6px_18px_-6px_rgba(214,179,106,0.6)] grid place-items-center group-hover:scale-105 transition-transform"><I size={18} /></span>
                <span className="text-[12px] font-medium">{label}</span>
              </Link>
            ))}
          </div>
        </div>
      </section>
      {held > 0.005 && <Notice tone="warn" className="mt-4" title="Some funds are pending review">{money(held)} is reserved while a recent transaction is reviewed. It is not lost, and you will be notified when the review completes.</Notice>}

      {/* Accounts */}
      <div className="flex items-center justify-between mt-7 mb-3">
        <h2 className="text-[16px] font-semibold">Your accounts</h2>
        <div className="flex items-center gap-2">{data?.accounts?.some((a) => a.is_synthetic) && <SyntheticTag />}<Link to="/app/accounts" className="link text-[13px]">Manage accounts</Link></div>
      </div>
      {dash.loading ? <div className="grid gap-4 md:grid-cols-3">{[0, 1, 2].map((k) => <Skeleton key={k} className="h-44" />)}</div> : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{data.accounts.map((a) => <AccountCard key={a.id} a={a} to={`/app/accounts/${a.id}`} compact />)}</div>
      )}

      {/* Income / expense + insights */}
      <div className="grid gap-5 lg:grid-cols-3 mt-6">
        <Card className="p-5">
          <p className="eyebrow">This month so far</p>
          {ins.loading ? <Skeleton className="h-24 mt-3" /> : cmp ? (
            <div className="mt-3 space-y-4">
              <div className="flex items-center gap-3">
                <span className="h-10 w-10 rounded-lg bg-ok-50 text-ok-700 grid place-items-center"><TrendingUp size={18} /></span>
                <div className="flex-1"><p className="text-[12.5px] text-muted">Money in</p><p className="text-[20px] font-display font-bold num">{money(cmp.current_inflow)}</p></div>
                <p className="text-[12px] text-muted text-right">Last month<br /><span className="num font-semibold text-ink">{compactMoney(cmp.previous_inflow)}</span></p>
              </div>
              <div className="flex items-center gap-3">
                <span className="h-10 w-10 rounded-lg bg-white/[0.05] text-ink/80 grid place-items-center"><TrendingDown size={18} /></span>
                <div className="flex-1"><p className="text-[12.5px] text-muted">Money out</p><p className="text-[20px] font-display font-bold num">{money(cmp.current_outflow)}</p></div>
                <p className="text-[12px] text-muted text-right">Last month<br /><span className="num font-semibold text-ink">{compactMoney(cmp.previous_outflow)}</span></p>
              </div>
              <p className="text-[12px] text-muted">Day {cmp.day_of_month} of {monthLabel(cmp.current_month)}. Excludes transfers between your own accounts.</p>
            </div>
          ) : <EmptyState title="No activity yet" />}
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title="Monthly financial activity" subtitle="Completed transactions, last 6 months" action={<Link to="/app/insights" className="link text-[13px]">Insights</Link>} />
          <div className="px-3 pb-4">
            {ins.loading ? <Skeleton className="h-[230px] mx-2" /> : i?.monthly?.length ? (
              <Bars data={i.monthly.map((m) => ({ ...m, label: monthLabel(m.month) }))} x="label" money height={230}
                series={[{ key: "inflow", name: "Money in", color: SERIES[0] }, { key: "outflow", name: "Money out", color: SERIES[1] }]} />
            ) : <EmptyState title="No activity yet" message="Make a deposit to get started." />}
          </div>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-3 mt-5">
        <Card>
          <CardHeader title="Spending categories" subtitle="Last 90 days" />
          <div className="px-5 pb-5">
            {ins.loading ? <Skeleton className="h-44" /> : i?.categories?.length ? (
              <Donut height={150} data={i.categories.slice(0, 5).map((c) => ({ name: c.category, label: c.label, value: Math.round(c.amount) }))} center="spent" format={compactMoney} />
            ) : <EmptyState title="No spending yet" />}
          </div>
        </Card>
        <Card className="border-brand-500/40">
          <CardHeader title={<span className="flex items-center gap-2"><Lightbulb size={16} className="text-brand-700" />Smart insights</span>} subtitle="From your own transactions"
            action={<Link to="/app/insights" className="link text-[13px]">See all</Link>} />
          <div className="px-5 pb-5 space-y-3">
            {ins.loading ? <Skeleton className="h-40" /> : ins.error ? <ErrorState error={ins.error} /> : (<>
              {i.highlights.length ? i.highlights.map((h) => <p key={h} className="text-[13px] border-l-2 border-brand-500 pl-3">{h}</p>) : <p className="text-[13px] text-muted">Insights appear once you have some activity.</p>}
              {i.prediction.available && (
                <div className="rounded-xl bg-canvas p-3.5">
                  <p className="text-[12px] text-muted">Predicted spending for {monthLabel(i.prediction.month)}</p>
                  <p className="text-[20px] font-display font-bold num">{money(i.prediction.predicted_outflow, 0)}</p>
                  <Progress value={i.prediction.actual_month_to_date / (i.prediction.predicted_outflow || 1)} className="mt-2" />
                  <p className="text-[11.5px] text-muted mt-1.5">{money(i.prediction.actual_month_to_date, 0)} spent so far · ML forecast (LinearRegression)</p>
                </div>
              )}
            </>)}
          </div>
        </Card>
        <Card>
          <CardHeader title={<span className="flex items-center gap-2"><Target size={16} />Savings goals</span>} subtitle="Progress uses live account balances"
            action={data && <Button size="sm" variant="secondary" icon={Plus} onClick={() => setGoalOpen(true)}>New</Button>} />
          <div className="px-5 pb-5 space-y-4">
            {ins.loading ? <Skeleton className="h-32" /> : i?.goals?.length ? i.goals.map((g) => (
              <div key={g.id}>
                <div className="flex items-center justify-between gap-2 text-[13px]">
                  <span className="font-semibold truncate">{g.name}</span>
                  <span className="flex items-center gap-2 shrink-0"><span className="num text-muted">{Math.round(g.progress * 100)}%</span>
                    <button onClick={() => removeGoal(g)} className="text-muted hover:text-risk-600" aria-label={`Remove ${g.name}`}><Trash2 size={14} /></button></span>
                </div>
                <Progress value={g.progress} className="mt-1.5" tone={g.progress >= 1 ? "bg-ok" : "bg-brand-500"} />
                <p className="text-[11.5px] text-muted mt-1 num">{money(g.saved, 0)} of {money(g.target_amount, 0)} · account {g.account_number?.slice(-4)}{g.target_date ? ` · by ${date(g.target_date)}` : ""}</p>
              </div>
            )) : <EmptyState icon={PiggyBank} title="No goals yet" message="Set a target and watch your balance work towards it." className="py-6" />}
          </div>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.5fr_1fr] mt-5">
        <Card>
          <CardHeader title="Recent transactions" action={<Link to="/app/transactions" className="link text-[13px]">View all</Link>} />
          <div className="divide-y divide-line border-t border-line">
            {dash.loading ? <Skeleton className="h-64 m-5" /> : data.recent_transactions.length ? data.recent_transactions.map((t) => <TxnRow key={t.id} t={t} to={`/app/transactions/${t.id}`} />)
              : <EmptyState title="No transactions yet" />}
          </div>
        </Card>
        <div className="space-y-5">
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><CalendarClock size={16} />Upcoming payments</span>} subtitle="Expected from your regular payees (inferred from history, not scheduled)" />
            <ul className="px-5 pb-4 divide-y divide-line">
              {ins.loading ? <Skeleton className="h-28" /> : i?.recurring?.length ? i.recurring.slice(0, 4).map((r) => (
                <li key={r.payee} className="py-2.5 flex items-center gap-3">
                  <span className={cx("h-9 w-9 rounded-lg grid place-items-center text-[11px] font-bold num", r.paid_this_month ? "bg-ok-50 text-ok-700" : "bg-brand-50 text-brand-800")}>{r.typical_day}</span>
                  <div className="min-w-0 flex-1"><p className="text-[13.5px] font-medium truncate">{r.payee}</p><p className="text-[11.5px] text-muted">{r.category} · usually around day {r.typical_day}</p></div>
                  <div className="text-right"><p className="num text-[13px] font-semibold">~{money(r.typical_amount, 0)}</p><p className={cx("text-[11px]", r.paid_this_month ? "text-ok-700" : "text-warn-700")}>{r.paid_this_month ? "Paid this month" : "Not yet this month"}</p></div>
                </li>
              )) : <li className="py-3 text-[13px] text-muted">No regular payments detected yet (needs 3+ months with the same payee).</li>}
            </ul>
          </Card>
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><Bell size={16} />Notifications</span>} action={<Link to="/app/notifications" className="link text-[13px]">All</Link>} />
            <ul className="px-5 pb-4 space-y-3">
              {notes.loading ? <Skeleton className="h-20" /> : notes.data?.items?.length ? notes.data.items.map((n) => (
                <li key={n.id} className="flex gap-2.5"><span className={cx("mt-1.5 h-2 w-2 rounded-full shrink-0", n.read ? "bg-line" : "bg-brand-500")} />
                  <div className="min-w-0"><p className="text-[13px] font-medium truncate">{n.title}</p><p className="text-[11.5px] text-muted">{timeAgo(n.created_at)}</p></div></li>
              )) : <li className="text-[13px] text-muted">You're all caught up.</li>}
            </ul>
          </Card>
          <Link to="/app/assistant" className="card card-hover p-4 flex items-center gap-3">
            <span className="h-10 w-10 rounded-xl bg-gold/10 text-gold-light border border-gold/30 grid place-items-center"><Sparkles size={18} /></span>
            <div className="flex-1"><p className="font-semibold text-[14px]">Ask the CBA AI assistant</p><p className="text-[12.5px] text-muted">Summaries, unusual spending and savings ideas from your data.</p></div>
          </Link>
        </div>
      </div>
      {data && <GoalModal open={goalOpen} onClose={() => setGoalOpen(false)} accounts={data.accounts} onSaved={ins.reload} />}
    </>
  );
}
