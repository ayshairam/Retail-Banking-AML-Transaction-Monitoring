import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Briefcase, BrainCircuit, Globe2, Share2, Siren, Users, Wallet } from "lucide-react";
import { Bars, SERIES, TrendLine } from "../../components/charts";
import { Badge, Button, Card, CardHeader, DataTable, EmptyState, ErrorState, KV, Notice, PageHeader, Progress, RiskBadge, Skeleton, Stat, StatusBadge, SyntheticTag } from "../../components/ui";
import { Customers } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { date, dateTime, money, number, pct, timeAgo, titleCase } from "../../utils/format";

const monthLabel = (m) => new Date(`${m}-01T00:00:00`).toLocaleDateString("en-AU", { month: "short", year: "2-digit" });
const GEO_TONE = { HIGH_RISK: "risk", INCREASED_MONITORING: "warn", STANDARD: "ok", UNRATED: "neutral" };

export default function CustomerRiskProfile() {
  const { id } = useParams();
  const nav = useNavigate();
  const { data, loading, error, reload } = useAsync(() => Customers.riskProfile(id), [id]);
  const det = useAsync(() => Customers.get(id), [id]);
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading) return <Skeleton className="h-96" />;
  const d = det.data;
  const { customer: c, monthly_flows: flows, expected_outflow: eo, segment: seg } = data;
  const trend = data.risk_score_trend.map((p) => ({ ...p, date: p.at.slice(0, 10) }));
  const openAlerts = Object.entries(data.alerts_by_status).filter(([s]) => !["CLEARED", "CONFIRMED_SUSPICIOUS"].includes(s)).reduce((a, [, n]) => a + n, 0);
  return (
    <>
      <PageHeader back={<Link to={`/compliance/customers/${c.id}`} className="link text-[13px] inline-flex items-center gap-1 mb-2"><ArrowLeft size={14} />{c.full_name}</Link>}
        eyebrow="Customer 360 · risk intelligence" title={<span className="flex items-center gap-3">{c.full_name}<RiskBadge level={c.risk_level} /></span>}
        subtitle={`${c.customer_number} · ${c.occupation} · declared income ${money(c.annual_income, 0)} · customer since ${date(c.created_at)}`}
        actions={<><SyntheticTag /><Link to={`/compliance/network?customer=${c.id}`}><Button variant="navy" icon={Share2}>Network graph</Button></Link><Link to={`/compliance/customers/${c.id}`}><Button variant="secondary">Manage customer</Button></Link></>} />
      <div className="grid gap-4 grid-cols-2 lg:grid-cols-4">
        <Stat label="Open alerts" value={number(openAlerts)} sub={Object.entries(data.alerts_by_status).map(([s, n]) => `${n} ${titleCase(s).toLowerCase()}`).join(" · ") || "No alerts"} tone={openAlerts ? "risk" : "ok"} />
        <Stat label="Countries transacted" value={data.countries_transacted.length} sub={data.countries_transacted.join(", ") || "—"} />
        <Stat label="Expected monthly outflow" value={eo.available ? money(eo.predicted_monthly_outflow, 0) : "—"} sub={eo.available ? `Regression model · MAE ±${money(eo.test_mae, 0)}` : "Model unavailable"} icon={BrainCircuit} tone="brand" />
        <Stat label="Behaviour segment" value={seg.available ? <span className="text-[17px] whitespace-normal leading-tight">{seg.segment}</span> : "—"} sub={seg.available ? `KMeans cluster ${seg.cluster}` : "Model unavailable"} icon={Users} />
      </div>
      {eo.available && eo.projected_vs_expected_ratio != null && eo.projected_vs_expected_ratio > 1.5 && (
        <Notice tone="warn" className="mt-4" title="Spending is running ahead of the model's expectation">
          Month-to-date outflow is {money(eo.actual_month_to_date, 0)}. Projected to month-end that is {eo.projected_vs_expected_ratio}× the expected {money(eo.predicted_monthly_outflow, 0)}. This is a prompt to look closer, not evidence on its own.
        </Notice>
      )}
      <div className="grid gap-5 lg:grid-cols-3 mt-5">
        <Card className="p-5">
          <h3 className="font-semibold mb-3">Customer details</h3>
          <KV cols={1} items={[["Risk classification", <span className="flex items-center gap-2"><RiskBadge level={c.risk_level} /><span className="text-[12px] text-muted">{c.risk_level_reason}</span></span>],
            ["KYC", <StatusBadge status={c.kyc_status} />], ["PEP", c.pep ? <Badge tone="risk">Politically exposed</Badge> : "No"], ["Home country", c.country],
            ["Email", d?.customer?.email], ["Phone", d?.customer?.phone], ["City", d?.customer?.city], ["Last login", d?.login?.last_login_at ? timeAgo(d.login.last_login_at) : "—"]]} />
        </Card>
        <Card>
          <CardHeader title={<span className="flex items-center gap-2"><Wallet size={16} />Account summary</span>} />
          <ul className="px-5 pb-5 space-y-2.5">
            {det.loading ? <Skeleton className="h-24" /> : (d?.accounts || []).map((a) => (
              <li key={a.id}><Link to={`/compliance/accounts/${a.id}`} className="flex items-center justify-between rounded-xl border border-line px-3 py-2.5 hover:bg-canvas">
                <span><span className="block num font-semibold text-[13px]">{a.account_number}</span><span className="text-[11.5px] text-muted">{titleCase(a.account_type)} · opened {date(a.opened_at || a.created_at)}</span></span>
                <span className="text-right"><span className="block num font-semibold">{money(a.balance, 0)}</span><StatusBadge status={a.status} /></span>
              </Link></li>
            ))}
          </ul>
          {data.beneficiaries?.length > 0 && <div className="px-5 pb-5"><p className="text-[12px] font-semibold text-muted uppercase tracking-wide mb-1.5">Saved beneficiaries</p>
            <ul className="space-y-1">{data.beneficiaries.map((b) => <li key={b.id} className="text-[12.5px] flex justify-between"><span>{b.nickname}</span><span className="num text-muted">{b.account_number}</span></li>)}</ul></div>}
        </Card>
        <Card>
          <CardHeader title={<span className="flex items-center gap-2"><BrainCircuit size={16} />ML predictions</span>} subtitle="RandomForest risk classifier across this customer's transactions" />
          <div className="px-5 pb-5">
            {data.ml_summary ? (<>
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl bg-canvas p-3"><p className="text-[11.5px] text-muted">Avg P(suspicious)</p><p className="num font-bold text-[18px]">{pct(data.ml_summary.avg_probability)}</p></div>
                <div className="rounded-xl bg-canvas p-3"><p className="text-[11.5px] text-muted">Max P(suspicious)</p><p className="num font-bold text-[18px]">{pct(data.ml_summary.max_probability)}</p></div>
              </div>
              <div className="mt-3"><div className="flex justify-between text-[12.5px]"><span>Predicted suspicious</span><span className="num font-semibold">{data.ml_summary.predicted_suspicious} of {data.ml_summary.transactions_scored}</span></div>
                <Progress value={data.ml_summary.predicted_suspicious / (data.ml_summary.transactions_scored || 1)} className="mt-1.5" tone="bg-risk" /></div>
            </>) : <p className="text-[13px] text-muted">No ML-scored transactions.</p>}
            <p className="text-[11.5px] text-muted mt-3">Threshold 0.5. Model trained on synthetic data; use as one signal among many.</p>
          </div>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr] mt-5">
        <Card>
          <CardHeader title={<span className="flex items-center gap-2"><Globe2 size={16} />Geographic risk indicators</span>} subtitle="Countries in the last 400 days with the admin-configured location risk" />
          <DataTable dense rows={data.geographic_risk || []} rowKey="country" empty={<p className="px-5 pb-5 text-[13px] text-muted">No completed transactions.</p>} columns={[
            { key: "country", label: "Country", render: (r) => <span><span className="font-semibold">{r.country}</span> <span className="text-muted text-[12px]">{r.country_name}</span></span> },
            { key: "category", label: "Location risk", render: (r) => <Badge tone={GEO_TONE[r.category] || "neutral"}>{titleCase(r.category)}{r.location_risk_score != null ? ` · ${r.location_risk_score}` : ""}</Badge> },
            { key: "transactions", label: "Txns", align: "right" },
            { key: "volume", label: "Volume", align: "right", render: (r) => money(r.volume, 0) },
          ]} />
        </Card>
        <Card>
          <CardHeader title={<span className="flex items-center gap-2"><Briefcase size={16} />Investigation history</span>} subtitle="Cases and alerts for this customer" />
          <ul className="px-5 pb-3 space-y-2">
            {(data.cases || []).map((k) => <li key={k.id}><Link to={`/compliance/cases/${k.id}`} className="flex items-center gap-2 text-[13px] rounded-lg border border-line px-3 py-2 hover:bg-canvas"><Briefcase size={14} /><span className="num font-semibold">{k.case_number}</span><span className="truncate flex-1 text-muted">{k.title}</span><StatusBadge status={k.status} /></Link></li>)}
            {!data.cases?.length && <li className="text-[12.5px] text-muted">No cases.</li>}
          </ul>
          <ul className="divide-y divide-line border-t border-line max-h-64 overflow-y-auto">
            {(d?.alerts || []).map((a) => (
              <li key={a.id}><button onClick={() => nav(`/compliance/alerts/${a.id}`)} className="w-full text-left flex items-center gap-2 px-5 py-2.5 hover:bg-canvas/60 text-[13px]">
                <Siren size={14} className="text-muted" /><span className="num font-semibold">{a.alert_number}</span><span className="text-muted text-[12px] flex-1">{dateTime(a.created_at)}</span><RiskBadge level={a.severity} score={a.risk_score} /><StatusBadge status={a.status} />
              </button></li>
            ))}
            {d && !d.alerts.length && <li className="px-5 py-3 text-[12.5px] text-muted">No alerts.</li>}
          </ul>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-2 mt-5">
        <Card>
          <CardHeader title="Monthly money in and out" subtitle="Completed transactions, last 13 months" />
          <div className="px-3 pb-4">{flows.length ? <Bars data={flows.map((f) => ({ ...f, label: monthLabel(f.month) }))} x="label" money series={[{ key: "inflow", name: "Money in", color: SERIES[0] }, { key: "outflow", name: "Money out", color: SERIES[1] }]} /> : <EmptyState title="No completed transactions" />}</div>
        </Card>
        <Card>
          <CardHeader title="Risk score of each transaction" subtitle="0–100 composite score over time" />
          <div className="px-3 pb-4">{trend.length ? <TrendLine data={trend} x="date" yDomain={[0, 100]} series={[{ key: "score", name: "Risk score", color: SERIES[3] }]} /> : <EmptyState title="No scored transactions" />}</div>
        </Card>
      </div>
      <div className="grid gap-5 lg:grid-cols-3 mt-5">
        <Card>
          <CardHeader title="Rules triggered" subtitle="All time, by rule" />
          <ul className="px-5 pb-5 space-y-2">{data.rule_hits.length ? data.rule_hits.map((r) => <li key={r.rule} className="flex justify-between text-[13px]"><span>{r.rule}</span><Badge>{r.count}</Badge></li>) : <li className="text-[13px] text-muted">No rule hits.</li>}</ul>
        </Card>
        <Card>
          <CardHeader title="Transactions by risk level" />
          <ul className="px-5 pb-5 space-y-2">{data.transaction_risk_distribution.map((r) => <li key={r.level} className="flex items-center justify-between text-[13px]"><RiskBadge level={r.level} /><span className="num">{number(r.count)} · avg {r.avg_score}</span></li>)}</ul>
        </Card>
        <Card className="p-5">
          <h3 className="font-semibold mb-3">Model inputs</h3>
          {seg.available && <><p className="text-[12.5px] text-muted mb-1">{seg.description}</p>
            <KV cols={1} items={Object.entries(seg.features).map(([k, v]) => [k, <span className="num">{Number(v.toFixed?.(3) ?? v)}</span>])} /></>}
          {!seg.available && <p className="text-[13px] text-muted">{seg.reason || "Segmentation model not available."}</p>}
          <p className="text-[11.5px] text-muted mt-4">Models trained on labelled synthetic data. Outputs support, never replace, investigator judgement.</p>
        </Card>
      </div>
      <p className="text-[12px] text-muted mt-4">KYC {titleCase(c.kyc_status)} · <StatusBadge status={c.kyc_status} /> · rating reason: {c.risk_level_reason}</p>
    </>
  );
}
