import { Link } from "react-router-dom";
import { AlertTriangle, BrainCircuit, CalendarClock, Lightbulb, PiggyBank, Scale, Sparkles, TrendingDown, TrendingUp } from "lucide-react";
import { Bars, SERIES, TrendLine } from "../../components/charts";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, Notice, PageHeader, Progress, Skeleton, Stat, cx } from "../../components/ui";
import { Me } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { date, money, pct } from "../../utils/format";
import { monthLabel } from "./Dashboard";

export default function Insights() {
  const { data: i, loading, error, reload } = useAsync(() => Me.insights(), []);
  if (error) return <ErrorState error={error} onRetry={reload} />;
  return (
    <>
      <PageHeader eyebrow="Smart financial insights" title="Your money, explained"
        subtitle="Every figure on this page is calculated from your own completed transactions. Nothing is estimated unless it is labelled as a forecast."
        actions={<Link to="/app/assistant"><Button variant="primary" icon={Sparkles}>Ask the AI assistant</Button></Link>} />
      {loading ? <div className="grid gap-4 md:grid-cols-4">{[0, 1, 2, 3].map((k) => <Skeleton key={k} className="h-28" />)}</div> : (<>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <Stat label="Average monthly income" value={i.cash_flow.avg_monthly_inflow != null ? money(i.cash_flow.avg_monthly_inflow, 0) : "—"} sub={`Last ${i.cash_flow.months_considered.length} full months`} icon={TrendingUp} tone="ok" />
          <Stat label="Average monthly spending" value={i.cash_flow.avg_monthly_outflow != null ? money(i.cash_flow.avg_monthly_outflow, 0) : "—"} sub="Excludes transfers between your accounts" icon={TrendingDown} />
          <Stat label="Savings rate" value={i.cash_flow.savings_rate != null ? pct(i.cash_flow.savings_rate, 0) : "—"} sub={i.cash_flow.trend ? `Net cash flow ${i.cash_flow.trend} vs previous month` : "Needs two full months"} icon={Scale} tone="brand" />
          <Stat label={`Forecast spend · ${i.prediction.month ? monthLabel(i.prediction.month) : "this month"}`} value={i.prediction.available ? money(i.prediction.predicted_outflow, 0) : "Not available"}
            sub={i.prediction.available ? `${money(i.prediction.actual_month_to_date, 0)} spent so far` : i.prediction.reason} icon={BrainCircuit} tone="navy" />
        </div>

        {i.highlights.length > 0 && (
          <Card className="mt-5 p-5 border-brand-500/40 bg-brand-50/40">
            <p className="font-semibold flex items-center gap-2"><Lightbulb size={17} className="text-brand-700" />Key takeaways</p>
            <ul className="mt-2 grid gap-2 md:grid-cols-3">{i.highlights.map((h) => <li key={h} className="text-[13.5px] border-l-2 border-brand-500 pl-3">{h}</li>)}</ul>
          </Card>
        )}

        <div className="grid gap-5 lg:grid-cols-2 mt-5">
          <Card>
            <CardHeader title="Cash-flow trend" subtitle="Money in, money out and net per month" />
            <div className="px-3 pb-4">
              {i.monthly.length ? <TrendLine data={i.monthly.map((m) => ({ ...m, label: monthLabel(m.month) }))} x="label" money height={250}
                series={[{ key: "inflow", name: "Money in", color: SERIES[0] }, { key: "outflow", name: "Money out", color: SERIES[1] }, { key: "net", name: "Net", color: SERIES[2] }]} /> : <EmptyState title="No activity yet" />}
            </div>
          </Card>
          <Card>
            <CardHeader title="Month-to-date vs last month" subtitle={`Day ${i.comparison.day_of_month} of ${monthLabel(i.comparison.current_month)} compared with all of ${monthLabel(i.comparison.previous_month)}`} />
            <div className="px-5 pb-5 space-y-5">
              {[["Spending", i.comparison.current_outflow, i.comparison.previous_outflow], ["Income", i.comparison.current_inflow, i.comparison.previous_inflow]].map(([l, cur, prev]) => (
                <div key={l}>
                  <div className="flex justify-between text-[13px]"><span className="font-semibold">{l}</span><span className="num">{money(cur, 0)} <span className="text-muted">of {money(prev, 0)} last month</span></span></div>
                  <Progress value={prev ? cur / prev : 0} className="mt-2 h-2.5" tone={l === "Spending" ? "bg-[#7FA6CF]" : "bg-gold"} />
                </div>
              ))}
              {i.comparison.change_pct != null && (
                <Notice tone={i.comparison.change_pct > 0 ? "warn" : "ok"}>
                  You have spent {pct(Math.abs(i.comparison.change_pct), 0)} {i.comparison.change_pct > 0 ? "more" : "less"} so far this month than in all of last month.
                </Notice>
              )}
            </div>
          </Card>
        </div>

        <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr] mt-5">
          <Card>
            <CardHeader title="Highest spending categories" subtitle="Last 90 days" />
            <div className="px-3 pb-4">
              {i.categories.length ? <Bars horizontal data={i.categories.slice(0, 8).map((c) => ({ ...c, name: c.label }))} x="name" money height={Math.max(180, i.categories.slice(0, 8).length * 38)}
                series={[{ key: "amount", name: "Spent", color: SERIES[0] }]} /> : <EmptyState title="No spending yet" />}
            </div>
          </Card>
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><PiggyBank size={16} />Savings opportunities</span>} subtitle="Categories where your latest month was above your own recent average" />
            <ul className="px-5 pb-5 space-y-3">
              {i.opportunities.length ? i.opportunities.map((o) => (
                <li key={o.category} className="rounded-xl border border-line p-3.5">
                  <div className="flex items-center justify-between gap-2"><p className="font-semibold text-[13.5px]">{o.category}</p><Badge tone="brand">save ~{money(o.potential_saving, 0)}</Badge></div>
                  <p className="text-[12.5px] text-muted mt-1">{o.explanation}</p>
                </li>
              )) : <li className="text-[13px] text-muted">No category is running above your recent average. Nice work.</li>}
            </ul>
          </Card>
        </div>

        <div className="grid gap-5 lg:grid-cols-2 mt-5">
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><AlertTriangle size={16} className="text-warn-700" />Unusual expenses</span>} subtitle="Payments far above your typical amount (robust z-score > 3.5 and over 2x the category average)" />
            <ul className="divide-y divide-line border-t border-line">
              {i.unusual.length ? i.unusual.map((u) => (
                <li key={u.id}><Link to={`/app/transactions/${u.id}`} className="flex items-center gap-3 px-5 py-3 hover:bg-canvas/60">
                  <span className="h-9 w-9 rounded-lg bg-warn-50 text-warn-700 grid place-items-center text-[11px] font-bold num">{u.times_typical}x</span>
                  <div className="min-w-0 flex-1"><p className="text-[13.5px] font-medium truncate">{u.description || u.category}</p><p className="text-[12px] text-muted">{u.category} · {date(u.date)} · {u.explanation}</p></div>
                  <span className="num font-semibold">{money(u.amount, 0)}</span>
                </Link></li>
              )) : <li className="px-5 py-4 text-[13px] text-muted">Nothing unusual in the last six months.</li>}
            </ul>
          </Card>
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><CalendarClock size={16} />Regular payments</span>} subtitle="Payees you paid in at least three different months" />
            <ul className="divide-y divide-line border-t border-line">
              {i.recurring.length ? i.recurring.map((r) => (
                <li key={r.payee} className="flex items-center gap-3 px-5 py-3">
                  <div className="min-w-0 flex-1"><p className="text-[13.5px] font-medium truncate">{r.payee}</p><p className="text-[12px] text-muted">{r.category} · seen in {r.months_seen} months · around day {r.typical_day}</p></div>
                  <div className="text-right"><p className="num font-semibold text-[13px]">~{money(r.typical_amount, 0)}</p><p className={cx("text-[11.5px]", r.paid_this_month ? "text-ok-700" : "text-warn-700")}>{r.paid_this_month ? "Paid this month" : "Due (expected)"}</p></div>
                </li>
              )) : <li className="px-5 py-4 text-[13px] text-muted">No regular payments detected yet.</li>}
            </ul>
          </Card>
        </div>
        <p className="mt-5 text-[12px] text-muted">Analysed {i.transactions_analysed} completed transactions since {date(i.window_start)}. The spending forecast comes from the project's LinearRegression model trained on synthetic data; treat it as a guide, not advice.</p>
      </>)}
    </>
  );
}
