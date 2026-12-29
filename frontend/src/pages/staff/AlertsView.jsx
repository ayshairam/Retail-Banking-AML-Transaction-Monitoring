/* Shared alert list used by "AML alerts" (all) and "Suspicious queue" (open work). */
import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Download, Search } from "lucide-react";
import { ALERT_STATUSES, ReasonChips, SEVERITIES } from "../../components/aml";
import { Button, Card, DataTable, ErrorState, Input, PageHeader, Pagination, RiskBadge, Select, Skeleton, StatusBadge, SyntheticTag, Tabs, cx } from "../../components/ui";
import { Aml } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { dateTime, money, timeAgo, titleCase } from "../../utils/format";

const PAGE = 20;
function Sla({ a }) {
  if (["CLEARED", "CONFIRMED_SUSPICIOUS"].includes(a.status)) return <span className="text-muted text-[12px]">Closed</span>;
  const ms = new Date(a.sla_due_at) - Date.now();
  const h = Math.round(ms / 36e5);
  return <span className={cx("text-[12px] font-medium num", ms < 0 ? "text-risk-600" : h < 12 ? "text-warn-700" : "text-muted")} title={dateTime(a.sla_due_at)}>{ms < 0 ? `${Math.abs(h)}h overdue` : `${h}h left`}</span>;
}

export default function AlertsView({ mode }) {
  const queue = mode === "queue";
  const nav = useNavigate();
  const toast = useToast();
  const [sp, setSp] = useSearchParams();
  const f = Object.fromEntries(sp.entries());
  const [q, setQ] = useState(f.q || "");
  const rules = useAsync(() => Aml.rules(), []);
  const params = useMemo(() => {
    const p = { sort: queue ? "sla" : "newest", ...f, page: Number(f.page || 1), page_size: PAGE };
    if (queue && !f.status) p.status = "OPEN,UNDER_REVIEW,ESCALATED";
    return p;
  }, [sp, queue]); // eslint-disable-line
  const { data, loading, error, reload } = useAsync(() => Aml.alerts(params), [params]);
  const set = (k, v) => { const n = new URLSearchParams(sp); v ? n.set(k, v) : n.delete(k); if (k !== "page") n.delete("page"); setSp(n); };
  const exportCsv = async () => { try { await Aml.exportCsv({ status: f.status, severity: f.severity }); } catch (e) { toast.error(apiError(e).message); } };

  const columns = [
    { key: "alert_number", label: "Alert", render: (a) => <div><p className="num font-semibold">{a.alert_number}</p><p className="text-[11.5px] text-muted">{timeAgo(a.created_at)}</p></div> },
    { key: "customer", label: "Customer", render: (a) => <div className="min-w-[150px]"><p className="font-medium">{a.customer_name}</p><p className="text-[11.5px] text-muted num">{a.account_number}</p></div> },
    { key: "amount", label: "Transaction", render: (a) => <div><p className="num font-semibold">{money(a.amount, 0)}</p><p className="text-[11.5px] text-muted">{titleCase(a.transaction_type)}{a.transaction_on_hold ? " · held" : ""}</p></div> },
    { key: "why", label: "Why flagged", render: (a) => <div className="max-w-[260px]"><p className="text-[12.5px] line-clamp-1">{a.triggered_rules.map((r) => r.name).join(", ") || "Model / score only"}</p><div className="mt-1"><ReasonChips reasons={a.alert_reasons} /></div></div> },
    { key: "risk", label: "Risk", render: (a) => <RiskBadge level={a.severity} score={a.risk_score} /> },
    { key: "status", label: "Status", render: (a) => <StatusBadge status={a.status} /> },
    { key: "owner", label: "Owner", render: (a) => <span className="text-[12.5px]">{a.assigned_to_name || <span className="text-muted">Unassigned</span>}</span> },
    { key: "sla", label: "SLA", render: (a) => <Sla a={a} /> },
  ];
  return (
    <>
      <PageHeader eyebrow={queue ? "Monitoring" : "AML alerts"} title={queue ? "Suspicious transaction queue" : "AML alert monitoring"}
        subtitle={queue ? "Open, under-review and escalated alerts ordered by SLA deadline. Pick one up and work it to a decision." : "Every alert raised by the rule engine, risk score or ML model."}
        actions={<><SyntheticTag /><Button variant="secondary" icon={Download} onClick={exportCsv}>Export CSV</Button></>} />
      <Card>
        {queue && <Tabs className="px-3" value={f.assigned || ""} onChange={(v) => set("assigned", v)} tabs={[{ value: "", label: "All open" }, { value: "unassigned", label: "Unassigned" }, { value: "me", label: "Assigned to me" }]} />}
        <form className="flex flex-wrap gap-2 p-4 border-b border-line" onSubmit={(e) => { e.preventDefault(); set("q", q.trim()); }}>
          <div className="relative flex-1 min-w-[200px]"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <Input className="pl-9" placeholder="Alert no., customer, account or reference" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search alerts" /></div>
          {!queue && <Select className="w-auto" value={f.status || ""} onChange={(e) => set("status", e.target.value)} aria-label="Status"><option value="">All statuses</option>{ALERT_STATUSES.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>}
          <Select className="w-auto" value={f.severity || ""} onChange={(e) => set("severity", e.target.value)} aria-label="Severity"><option value="">All severities</option>{SEVERITIES.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>
          <Select className="w-auto" value={f.rule_code || ""} onChange={(e) => set("rule_code", e.target.value)} aria-label="Rule"><option value="">All rules</option>{(rules.data || []).map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}</Select>
          <Input type="date" className="w-auto" value={(f.date_from || "").slice(0, 10)} onChange={(e) => set("date_from", e.target.value ? `${e.target.value}T00:00:00Z` : "")} aria-label="Raised from" title="Raised from" />
          <Input type="date" className="w-auto" value={(f.date_to || "").slice(0, 10)} onChange={(e) => set("date_to", e.target.value ? `${e.target.value}T23:59:59Z` : "")} aria-label="Raised to" title="Raised to" />
          <Select className="w-auto" value={f.sort || (queue ? "sla" : "newest")} onChange={(e) => set("sort", e.target.value)} aria-label="Sort">
            <option value="newest">Newest first</option><option value="oldest">Oldest first</option><option value="risk">Highest risk</option><option value="sla">SLA due soonest</option><option value="amount">Largest amount</option></Select>
          <Button type="submit" variant="secondary">Search</Button>
          {sp.toString() && <Button type="button" variant="ghost" onClick={() => { setQ(""); setSp({}); }}>Clear</Button>}
        </form>
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading && !data ? <Skeleton className="h-80 m-4" /> : (
          <>
            <DataTable columns={columns} rows={data.items} onRowClick={(a) => nav(`/compliance/alerts/${a.id}`)} />
            <Pagination page={data.page} pages={data.pages} total={data.total} pageSize={PAGE} onChange={(p) => set("page", String(p))} />
          </>
        )}
      </Card>
    </>
  );
}
