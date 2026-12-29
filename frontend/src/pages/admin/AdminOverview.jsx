import { useState } from "react";
import { Link } from "react-router-dom";
import { Fingerprint, LogOut, ShieldAlert, Bot, BrainCircuit, Database, KeyRound, Lock, ScrollText, ServerCog, ShieldCheck, SlidersHorizontal, UserPlus, Users, Workflow } from "lucide-react";
import { Badge, Button, Card, CardHeader, DataTable, ErrorState, Notice, PageHeader, Skeleton, Stat, StatusBadge, cx } from "../../components/ui";
import { Health, Intel, Security } from "../../api/services";
import { apiError } from "../../api/client";
import { useToast } from "../../context/ToastContext";
import useAsync from "../../hooks/useAsync";
import { dateTime, number, timeAgo, titleCase } from "../../utils/format";

const ROLES = ["CUSTOMER", "EMPLOYEE", "COMPLIANCE_OFFICER", "ADMIN"];
const LINKS = [
  ["/admin/users", "Users & roles", UserPlus], ["/admin/rules", "AML rules", SlidersHorizontal], ["/admin/locations", "Geographic risk", ShieldCheck],
  ["/admin/settings", "System settings", ServerCog], ["/admin/audit", "Audit trail", ScrollText], ["/compliance/data", "Data pipelines", Database], ["/compliance/ml", "Model registry", BrainCircuit],
];

export default function AdminOverview() {
  const { data, loading, error, reload } = useAsync(() => Intel.adminOverview(), []);
  const health = useAsync(() => Health.get(), []);
  if (error) return <ErrorState error={error} onRetry={reload} />;
  const d = data;
  return (
    <>
      <PageHeader eyebrow="Administration portal" title="Platform administration"
        subtitle="Users, permissions, security controls, data pipelines and models in one place. Every figure is read live from the API." />
      <div className="grid gap-3 grid-cols-2 md:grid-cols-4 xl:grid-cols-7 mb-5">
        {LINKS.map(([to, l, I]) => (
          <Link key={to} to={to} className="card card-hover p-3.5 flex flex-col gap-2"><span className="h-8 w-8 rounded-lg bg-gold/10 text-gold-light border border-gold/30 grid place-items-center"><I size={16} /></span><span className="text-[13px] font-semibold">{l}</span></Link>
        ))}
      </div>
      {loading ? <div className="grid gap-4 md:grid-cols-4">{[0, 1, 2, 3].map((k) => <Skeleton key={k} className="h-28" />)}</div> : (<>
        <div className="grid gap-4 grid-cols-2 lg:grid-cols-4">
          <Stat label="Users" value={number(Object.values(d.users_by_role).reduce((a, b) => a + b, 0))} sub={ROLES.map((r) => `${d.users_by_role[r] || 0} ${titleCase(r).toLowerCase()}`).join(" · ")} icon={Users} />
          <Stat label="Sign-ins (24h)" value={number(d.logins_24h)} sub={`${d.failed_logins_24h} failed attempts`} icon={KeyRound} tone={d.failed_logins_24h ? "warn" : "ok"} />
          <Stat label="Locked / disabled" value={`${d.locked_users} / ${d.inactive_users}`} sub="Lockout after repeated failures" icon={Lock} tone={d.locked_users ? "risk" : "default"} />
          <Stat label="AML rules enabled" value={`${d.rules.enabled} / ${d.rules.total}`} sub="Versioned, editable without code" icon={SlidersHorizontal} tone="brand" />
        </div>

        <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr] mt-5">
          <Card>
            <CardHeader title="Role-based permissions" subtitle="The server-side permission matrix (app/core/roles.py). The UI hides what a role can't do; the API enforces it." />
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead><tr><th>Permission</th>{["EMPLOYEE", "COMPLIANCE_OFFICER", "ADMIN"].map((r) => <th key={r} className="text-center">{titleCase(r)}</th>)}</tr></thead>
                <tbody>
                  {Object.entries(d.permissions).map(([perm, roles]) => (
                    <tr key={perm}><td className="num text-[12.5px]">{perm}</td>
                      {["EMPLOYEE", "COMPLIANCE_OFFICER", "ADMIN"].map((r) => <td key={r} className="text-center">{roles.includes(r) ? <span className="inline-block h-2.5 w-2.5 rounded-full bg-ok" aria-label="allowed" /> : <span className="inline-block h-2.5 w-2.5 rounded-full bg-line" aria-label="not allowed" />}</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="px-5 py-3 text-[12px] text-muted">Customers can only reach their own records through /me, /accounts and /transactions; staff endpoints return 403 for them.</p>
          </Card>
          <div className="space-y-5">
            <Card className="p-5">
              <h3 className="font-semibold mb-3 flex items-center gap-2"><ServerCog size={16} />Service health</h3>
              {health.loading ? <Skeleton className="h-24" /> : health.data ? (
                <ul className="space-y-2 text-[13px]">
                  <li className="flex justify-between"><span>MongoDB</span><Badge tone={health.data.database?.connected ? "ok" : "risk"}>{health.data.database?.connected ? "Connected" : "Down"}</Badge></li>
                  <li className="flex justify-between"><span>Multi-document transactions</span><Badge tone={health.data.database?.transactions_supported ? "ok" : "warn"}>{health.data.database?.transactions_supported ? "Supported" : "Not supported"}</Badge></li>
                  {Object.entries(d.ml).map(([k, v]) => <li key={k} className="flex justify-between gap-2"><span className="truncate">{titleCase(k)}</span><Badge tone={v.available ? "ok" : "risk"}>{v.available ? `${v.selected_algorithm || "loaded"} · v${v.version || "?"}` : "Missing"}</Badge></li>)}
                  <li className="flex justify-between"><span className="flex items-center gap-1.5"><Bot size={14} />Ollama ({d.ai.model})</span><Badge tone={d.ai.model_available ? "ok" : d.ai.reachable ? "warn" : "neutral"}>{d.ai.model_available ? "Ready" : d.ai.reachable ? "Model not pulled" : "Not running"}</Badge></li>
                </ul>
              ) : <p className="text-[13px] text-muted">Health check unavailable.</p>}
            </Card>
            <Card className="p-5">
              <h3 className="font-semibold mb-3 flex items-center gap-2"><Database size={16} />Collections</h3>
              <ul className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-[12.5px]">
                {Object.entries(d.collections).map(([k, v]) => <li key={k} className="flex justify-between"><span className="num text-muted">{k}</span><span className="num font-semibold">{number(v)}</span></li>)}
              </ul>
            </Card>
          </div>
        </div>

        <SecurityControls c={d.security_controls} />

        <div className="grid gap-5 lg:grid-cols-2 mt-5">
          <Card>
            <CardHeader title="Security & configuration events" subtitle="Latest audited user, password, rule, location and settings changes" action={<Link to="/admin/audit" className="link text-[13px]">Full audit trail</Link>} />
            <DataTable dense rows={d.security_events} empty={<p className="px-5 pb-5 text-[13px] text-muted">No security events recorded yet.</p>} columns={[
              { key: "created_at", label: "When", render: (r) => <span className="text-[12.5px] whitespace-nowrap" title={dateTime(r.created_at)}>{timeAgo(r.created_at)}</span> },
              { key: "action", label: "Action", render: (r) => <Badge tone={/LOCKED|FROZEN|DEACTIVATED|DELETED/.test(r.action) ? "risk" : "neutral"}>{titleCase(r.action)}</Badge> },
              { key: "actor_email", label: "Actor", render: (r) => <span className="text-[12.5px]">{r.actor_email}</span> },
            ]} />
          </Card>
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><Workflow size={16} />Data pipeline monitoring</span>} subtitle="Recent ETL runs (Pandas uploads and PySpark jobs)" action={<Link to="/compliance/data" className="link text-[13px]">Data & ETL</Link>} />
            <div className="px-5 pb-2 flex flex-wrap gap-1.5">{Object.entries(d.etl_status).map(([s, n]) => <StatusBadge key={s} status={s} label={`${titleCase(s)} · ${n}`} />)}</div>
            <DataTable dense rows={d.etl_runs} empty={<p className="px-5 pb-5 text-[13px] text-muted">No ETL runs yet. Upload a CSV from Data & ETL to start one.</p>} columns={[
              { key: "started_at", label: "Started", render: (r) => <span className="text-[12.5px]">{dateTime(r.started_at)}</span> },
              { key: "source", label: "Engine", render: (r) => <Badge tone={r.source === "PYSPARK" ? "navy" : "brand"}>{r.source === "PYSPARK" ? "PySpark" : "Pandas"}</Badge> },
              { key: "status", label: "Status", render: (r) => <StatusBadge status={r.status} /> },
              { key: "rows", label: "Valid / rejected", align: "right", render: (r) => r.stats ? `${number(r.stats.rows_valid)} / ${number(r.stats.rows_rejected)}` : r.spark_report ? `${number(r.spark_report.rows_valid)} / ${number(r.spark_report.rows_rejected_or_duplicate)}` : "—" },
            ]} />
          </Card>
        </div>
        <p className={cx("text-[12px] text-muted mt-5")}>Admin-only page. Compliance officers can view rules, geographic risk and the audit trail but cannot change users or system settings.</p>
      </>)}
    </>
  );
}

function SecurityControls({ c }) {
  const toast = useToast();
  const [verify, setVerify] = useState(null);
  const [busy, setBusy] = useState(false);
  const sessions = useAsync(() => Security.sessions(), []);
  const run = async () => {
    setBusy(true);
    try { setVerify(await Security.verifyAudit()); } catch (e) { toast.error(apiError(e).message); } finally { setBusy(false); }
  };
  const revoke = async (s) => {
    try { await Security.revokeSession(s.jti); toast.success(`Session for ${s.email} revoked.`); sessions.reload(); } catch (e) { toast.error(apiError(e).message); }
  };
  if (!c) return null;
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_1.3fr] mt-5">
      <Card className="p-5">
        <h3 className="font-semibold mb-1 flex items-center gap-2"><Fingerprint size={16} />Tamper-evident audit trail</h3>
        <p className="text-[12.5px] text-muted mb-3">Each audit record stores a SHA-256 hash of its content and of the previous record. Editing, deleting or re-ordering any record breaks the chain.</p>
        <div className="flex flex-wrap items-center gap-3">
          <Button size="sm" variant="accent" loading={busy} onClick={run}>Verify chain now</Button>
          <span className="text-[12.5px] text-muted num">{number(c.audit_chain_head)} chained records</span>
        </div>
        {verify && (verify.valid
          ? <Notice tone="ok" className="mt-3" title="Chain intact">Checked {number(verify.checked)} records in order; every hash matches.{verify.legacy_unchained ? ` ${number(verify.legacy_unchained)} older records were written before hashing was enabled and are not covered.` : ""}</Notice>
          : <Notice tone="risk" className="mt-3" title="Chain broken">Record #{verify.first_problem.seq}: {verify.first_problem.problem}</Notice>)}
        <h3 className="font-semibold mt-5 mb-2 flex items-center gap-2"><ShieldAlert size={16} />Controls, last 24 hours</h3>
        <ul className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-[12.5px]">
          {[["Active sessions", c.active_sessions], ["Idle sign-outs", c.idle_timeouts_24h], ["Access denied", c.access_denied_24h], ["Customer records viewed", c.record_views_24h],
            ["Evidence downloads", c.evidence_downloads_24h], ["AI reports awaiting approval", c.reports_pending_approval]].map(([k, v]) => (
            <li key={k} className="flex justify-between"><span className="text-muted">{k}</span><span className="num font-semibold">{number(v)}</span></li>
          ))}
        </ul>
        <p className="text-[12px] text-muted mt-3">Sessions end after {c.session_idle_minutes} minutes without activity. Refused privileged requests and staff views of customer records are written to the audit trail.</p>
      </Card>
      <Card>
        <CardHeader title="Active sessions" subtitle="Revoking a session signs that device out immediately" />
        <DataTable dense rowKey="jti" rows={sessions.data || []} empty={<p className="px-5 pb-5 text-[13px] text-muted">No active sessions.</p>} columns={[
          { key: "email", label: "User", render: (s) => <div><p className="text-[12.5px] font-medium">{s.email}</p><p className="text-[11.5px] text-muted">{titleCase(s.role)}</p></div> },
          { key: "ip", label: "IP", render: (s) => <span className="num text-[12px]">{s.ip || "—"}</span> },
          { key: "last_seen_at", label: "Last active", render: (s) => <span className="text-[12px]" title={dateTime(s.last_seen_at)}>{timeAgo(s.last_seen_at)}</span> },
          { key: "x", label: "", align: "right", render: (s) => <Button size="sm" variant="ghost" icon={LogOut} aria-label={`Revoke session for ${s.email}`} onClick={() => revoke(s)} /> },
        ]} />
      </Card>
    </div>
  );
}
