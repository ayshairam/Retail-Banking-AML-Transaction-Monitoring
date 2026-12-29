import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlarmClock, ArrowRight, Briefcase, CheckCircle2, Flag, Gauge, PauseCircle, Radar, ScanSearch, Share2, ShieldAlert, Siren, Timer, Users,
} from "lucide-react";
import { Donut, SEVERITY_COLORS, TrendArea, TrendLine } from "../../components/charts";
import {
  Badge, Button, Card, CardHeader, DataTable, ErrorState, Progress, RiskBadge, Segmented, Skeleton, StatusBadge, SyntheticTag, cx,
} from "../../components/ui";
import { Analytics, Intel } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { useAuth } from "../../context/AuthContext";
import { compactMoney, money, number, pct, timeAgo, titleCase } from "../../utils/format";

function HeroStat({ label, value, sub, icon: Icon, tone }) {
  return (
    <div className="rounded-xl bg-ground/50 backdrop-blur border border-white/10 p-4">
      <div className="flex items-center justify-between"><p className="text-[12px] text-white/60">{label}</p><Icon size={16} className={tone || "text-brand-400"} /></div>
      <p className="mt-2 text-[26px] font-display font-extrabold num leading-none">{value}</p>
      {sub && <p className="mt-1.5 text-[11.5px] text-white/50">{sub}</p>}
    </div>
  );
}

const SHORTCUTS = [
  ["/compliance/queue", "Work the suspicious queue", ScanSearch],
  ["/compliance/monitoring", "Live transaction monitoring", Radar],
  ["/compliance/network", "Explore transaction networks", Share2],
  ["/compliance/cases", "Manage investigation cases", Briefcase],
];

export default function Overview() {
  const { user } = useAuth();
  const nav = useNavigate();
  const [days, setDays] = useState(30);
  const ov = useAsync(() => Analytics.compliance(days), [days]);
  const cc = useAsync(() => Intel.commandCentre(days), [days]);
  if (ov.error) return <ErrorState error={ov.error} onRetry={ov.reload} />;
  const data = ov.data;
  const c = cc.data;
  const k = data?.kpis;
  const sev = data ? Object.entries(data.open_alerts_by_severity).map(([name, value]) => ({ name, value, label: titleCase(name) })) : [];
  const riskLevels = data ? ["LOW", "MEDIUM", "HIGH", "CRITICAL"].map((l) => ({ name: l, label: titleCase(l), value: data.transaction_risk_levels[l] || 0 })) : [];

  return (
    <>
      <section className="rounded-[22px] panel-steel border border-white/10 text-ink p-6 md:p-8 relative overflow-hidden shadow-glass">
        <span className="absolute inset-0 bg-[radial-gradient(50%_80%_at_90%_0%,rgba(214,179,106,0.14),transparent_70%)]" aria-hidden="true" />
        <span className="absolute inset-x-8 top-0 gold-rule" aria-hidden="true" />
        <div className="relative flex flex-col md:flex-row md:items-end md:justify-between gap-4">
          <div>
            <p className="eyebrow">AML command centre</p>
            <h1 className="font-serif text-ink text-[34px] md:text-[42px] font-semibold mt-2 leading-[1.05]">Financial crime <span className="italic text-gold-grad">intelligence</span></h1>
            <p className="text-white/60 text-[13.5px] mt-1">Welcome, {user.full_name.split(" ")[0]}. Every figure is a live aggregation of the demo database.</p>
          </div>
          <div className="flex items-center gap-2">
            <SyntheticTag />
            <Segmented value={days} onChange={setDays} options={[7, 30, 90, 180].map((d) => ({ value: d, label: `${d}d` }))} className="bg-surface" />
          </div>
        </div>
        {!c || !k ? <div className="relative grid gap-3 grid-cols-2 lg:grid-cols-6 mt-6">{[...Array(6)].map((_, i) => <Skeleton key={i} className="h-24 bg-white/10" />)}</div> : (
          <div className="relative grid gap-3 grid-cols-2 lg:grid-cols-6 mt-6">
            <HeroStat label="Transactions monitored" value={number(c.totals.transactions_monitored)} sub={`${number(k.transactions)} in last ${days}d`} icon={Gauge} />
            <HeroStat label="Suspicious transactions" value={number(c.totals.suspicious_transactions)} sub={`${pct(k.flag_rate, 2)} flag rate (window)`} icon={Flag} tone="text-warn" />
            <HeroStat label="Active alerts" value={number(c.totals.active_alerts)} sub={`${k.overdue_alerts} past SLA`} icon={Siren} tone="text-risk" />
            <HeroStat label="High-risk customers" value={number(c.totals.high_risk_customers)} sub={`of ${number(k.customers)} customers`} icon={Users} />
            <HeroStat label="Held for investigation" value={number(c.totals.held_transactions)} sub="Awaiting compliance decision" icon={PauseCircle} />
            <HeroStat label="Resolved" value={number(c.totals.confirmed_suspicious + c.totals.cleared)} sub={`${c.totals.confirmed_suspicious} confirmed · ${c.totals.cleared} cleared`} icon={CheckCircle2} tone="text-ok" />
          </div>
        )}
      </section>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 mt-5">
        {SHORTCUTS.map(([to, label, I]) => (
          <Link key={to} to={to} className="card card-hover px-4 py-3 flex items-center gap-3">
            <span className="h-9 w-9 rounded-lg bg-gold/10 text-gold-light border border-gold/30 grid place-items-center"><I size={17} /></span>
            <span className="text-[13.5px] font-semibold flex-1">{label}</span><ArrowRight size={15} className="text-muted" />
          </Link>
        ))}
      </div>

      {(!data || !c) ? <Skeleton className="h-80 mt-5" /> : (<>
        <div className="grid gap-5 lg:grid-cols-[1.6fr_1fr] mt-5">
          <Card>
            <CardHeader title="Risk trend" subtitle={`Average transaction risk score and high-risk transactions per day, last ${days} days`} />
            <div className="px-3 pb-4"><TrendLine data={c.risk_trend} x="date" height={240}
              series={[{ key: "avg_risk", name: "Avg risk score", color: "#D6B36A" }, { key: "high_risk", name: "High/critical txns", color: "#F0524F" }, { key: "flagged", name: "Flagged", color: "#7FA6CF" }]} /></div>
          </Card>
          <Card>
            <CardHeader title="Investigation SLA" subtitle="Open alerts against their SLA deadline" />
            <div className="px-5 pb-5 space-y-4">
              <div className="grid grid-cols-3 gap-2 text-center">
                {[["Within SLA", c.sla.open_within_sla, "text-ok-700"], ["Due in 24h", c.sla.due_24h, "text-warn-700"], ["Overdue", c.sla.overdue, "text-risk-600"]].map(([l, v, t]) => (
                  <div key={l} className="rounded-xl bg-canvas py-3"><p className={cx("text-[22px] font-display font-bold num", t)}>{v}</p><p className="text-[11.5px] text-muted">{l}</p></div>
                ))}
              </div>
              <div>
                <div className="flex justify-between text-[12.5px]"><span>Closed within SLA</span><span className="num font-semibold">{c.sla.closed_within_sla_rate != null ? pct(c.sla.closed_within_sla_rate, 0) : "—"}</span></div>
                <Progress value={c.sla.closed_within_sla_rate || 0} className="mt-1.5" tone="bg-ok" />
                <p className="text-[11.5px] text-muted mt-1.5">{c.sla.closed_within_sla} of {c.sla.closed} closed alerts · avg {c.sla.avg_resolution_hours ?? "—"} h to close</p>
              </div>
              <div className="rounded-xl border border-line p-3">
                <p className="text-[12.5px] font-semibold flex items-center gap-1.5"><Briefcase size={14} />Cases</p>
                <div className="flex flex-wrap gap-1.5 mt-2">
                  {Object.keys(c.cases.by_status).length ? Object.entries(c.cases.by_status).map(([s, n]) => <StatusBadge key={s} status={s} label={`${titleCase(s)} · ${n}`} />) : <span className="text-[12.5px] text-muted">No cases opened yet.</span>}
                  {c.cases.overdue > 0 && <Badge tone="risk">{c.cases.overdue} overdue</Badge>}
                </div>
              </div>
            </div>
          </Card>
        </div>

        <div className="grid gap-5 lg:grid-cols-3 mt-5">
          <Card>
            <CardHeader title="Transaction risk distribution" subtitle={`Risk level of transactions, last ${days} days`} />
            <div className="px-5 pb-5"><Donut data={riskLevels} colors={SEVERITY_COLORS} center="screened" height={160} /></div>
          </Card>
          <Card>
            <CardHeader title="Open alerts by severity" />
            <div className="px-5 pb-5">{sev.length ? <Donut data={sev} colors={SEVERITY_COLORS} center="open" height={160} /> : <p className="text-muted text-[13px]">No open alerts.</p>}</div>
          </Card>
          <Card>
            <CardHeader title="Alerts raised per day" subtitle={`Last ${days} days`} />
            <div className="px-3 pb-4"><TrendArea data={data.alerts_trend} series={[{ key: "count", name: "Alerts", color: "#F0524F" }]} height={180} /></div>
          </Card>
        </div>

        <Card className="mt-5">
          <CardHeader title="AML rule performance" subtitle={`Alerts per rule in the last ${days} days. Precision = confirmed ÷ (confirmed + cleared) for closed alerts.`}
            action={<Link to="/admin/rules" className="link text-[13px]">Manage rules</Link>} />
          <DataTable dense rows={c.rule_performance} rowKey="code" columns={[
            { key: "name", label: "Rule", render: (r) => <span><span className="font-medium">{r.name}</span> <span className="text-[11.5px] text-muted num">{r.code}</span></span> },
            { key: "enabled", label: "State", render: (r) => <Badge tone={r.enabled ? "ok" : "neutral"}>{r.enabled ? "Enabled" : "Disabled"}</Badge> },
            { key: "alerts", label: "Alerts", align: "right" },
            { key: "open", label: "Open", align: "right" },
            { key: "confirmed", label: "Confirmed", align: "right" },
            { key: "cleared", label: "Cleared", align: "right" },
            { key: "avg_score", label: "Avg score", align: "right", render: (r) => r.avg_score ?? "—" },
            { key: "precision", label: "Precision", render: (r) => r.precision == null ? <span className="text-muted text-[12px]">no closed alerts</span> : (
              <div className="flex items-center gap-2 min-w-[120px]"><Progress value={r.precision} className="flex-1" tone={r.precision >= 0.5 ? "bg-ok" : "bg-warn"} /><span className="num text-[12px]">{pct(r.precision, 0)}</span></div>) },
          ]} />
        </Card>

        <div className="grid gap-5 lg:grid-cols-[1.6fr_1fr] mt-5">
          <Card>
            <CardHeader title="Priority alerts" subtitle="Open alerts, highest risk first" action={<Link to="/compliance/queue"><Button size="sm" variant="secondary">Open queue</Button></Link>} />
            <DataTable dense rows={data.priority_alerts} onRowClick={(a) => nav(`/compliance/alerts/${a.id}`)} columns={[
              { key: "alert_number", label: "Alert", render: (a) => <span className="num font-medium">{a.alert_number}</span> },
              { key: "customer_name", label: "Customer" },
              { key: "amount", label: "Amount", align: "right", render: (a) => money(a.amount, 0) },
              { key: "risk", label: "Risk", render: (a) => <RiskBadge level={a.severity} score={a.risk_score} /> },
              { key: "status", label: "Status", render: (a) => <StatusBadge status={a.status} /> },
              { key: "sla", label: "SLA", render: (a) => new Date(a.sla_due_at) < new Date() ? <Badge tone="risk"><AlarmClock size={11} />Overdue</Badge> : <span className="text-muted text-[12px] inline-flex items-center gap-1"><Timer size={12} />{timeAgo(a.created_at)}</span> },
            ]} />
          </Card>
          <Card>
            <CardHeader title="Highest-risk customers" subtitle="Open alerts and flagged exposure" />
            <ul className="divide-y divide-line border-t border-line">
              {data.top_risk_customers.map((cu) => (
                <li key={cu.customer_id} className="flex items-center gap-3 px-5 py-3">
                  <span className="h-9 w-9 shrink-0 rounded-full bg-risk-50 text-risk-600 grid place-items-center"><ShieldAlert size={16} /></span>
                  <Link to={`/compliance/customers/${cu.customer_id}/risk`} className="min-w-0 flex-1 hover:underline"><p className="font-medium text-[13.5px] truncate">{cu.name}</p><p className="text-[12px] text-muted">{cu.customer_number} · {cu.open_alerts} open · max {cu.max_score}</p></Link>
                  <div className="text-right"><p className="num font-semibold text-[13px]">{compactMoney(cu.exposure)}</p>
                    <Link to={`/compliance/network?customer=${cu.customer_id}`} className="text-[11.5px] link">Network</Link></div>
                </li>
              ))}
              {!data.top_risk_customers.length && <li className="px-5 py-6 text-muted text-[13px]">No customers with open alerts.</li>}
            </ul>
          </Card>
        </div>
      </>)}
    </>
  );
}
