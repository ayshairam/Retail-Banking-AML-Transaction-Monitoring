import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Gauge, ShieldAlert } from "lucide-react";
import { SEVERITIES } from "../../components/aml";
import { Badge, Button, Card, CardHeader, DataTable, ErrorState, Field, KV, Modal, Notice, PageHeader, RiskBadge, Select, Skeleton, StatusBadge, SyntheticTag, Textarea } from "../../components/ui";
import { Customers } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { date, dateTime, money, titleCase } from "../../utils/format";

export default function CustomerDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const toast = useToast();
  const { isCompliance } = useAuth();
  const { data, loading, error, reload } = useAsync(() => Customers.get(id), [id]);
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState({});
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading) return <Skeleton className="h-96" />;
  const { customer: c, accounts, recent_transactions: txns, alerts, login } = data;
  const save = async () => {
    setBusy(true); setErr(null);
    try { await Customers.setRisk(c.id, { risk_level: form.level, reason: form.reason.trim() }); toast.success("Customer risk level updated."); setModal(false); reload(); }
    catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <>
      <PageHeader back={<Link to="/compliance/customers" className="link text-[13px] inline-flex items-center gap-1 mb-2"><ArrowLeft size={14} />Customers</Link>}
        eyebrow={c.customer_number} title={<span className="flex flex-wrap items-center gap-3">{c.full_name}<RiskBadge level={c.risk_level} />{c.pep && <Badge tone="warn">PEP</Badge>}</span>}
        subtitle={`Risk rating reason: ${c.risk_level_reason || "—"}`}
        actions={<>{c.is_synthetic && <SyntheticTag />}<Link to={`/compliance/customers/${c.id}/risk`}><Button variant="secondary" icon={Gauge}>Risk profile</Button></Link>
          {isCompliance && <Button icon={ShieldAlert} onClick={() => { setErr(null); setForm({ level: c.risk_level, reason: "" }); setModal(true); }}>Change risk level</Button>}</>} />
      <div className="grid gap-5 xl:grid-cols-[1fr_1.6fr]">
        <div className="space-y-5">
          <Card className="p-5">
            <h3 className="font-semibold mb-4">KYC profile</h3>
            <KV items={[["Email", c.email], ["Phone", c.phone], ["Date of birth", date(c.date_of_birth)], ["Occupation", c.occupation], ["Declared income", money(c.annual_income, 0)],
              ["KYC status", <StatusBadge status={c.kyc_status} />], ["Address", `${c.address}, ${c.city}`], ["Country", c.country], ["Known countries", (c.known_countries || []).join(", ")],
              ["Customer since", date(c.created_at)], ["Online login", login ? (login.is_active ? `Active · last ${dateTime(login.last_login_at)}` : "Disabled") : "No online access"]]} />
          </Card>
          <Card>
            <CardHeader title="Accounts" />
            <ul className="divide-y divide-line border-t border-line">
              {accounts.map((a) => (
                <li key={a.id}><Link to={`/compliance/accounts/${a.id}`} className="flex items-center justify-between px-5 py-3 hover:bg-canvas/60">
                  <div><p className="num font-medium">{a.account_number}</p><p className="text-[12px] text-muted">{titleCase(a.account_type)} · opened {date(a.created_at)}</p></div>
                  <div className="text-right"><p className="num font-semibold">{money(a.balance, 0)}</p><StatusBadge status={a.status} /></div>
                </Link></li>
              ))}
            </ul>
          </Card>
        </div>
        <div className="space-y-5">
          <Card>
            <CardHeader title="Alerts" subtitle={`${alerts.length} most recent`} />
            <DataTable dense rows={alerts} onRowClick={(a) => nav(`/compliance/alerts/${a.id}`)} empty={<p className="px-5 pb-5 text-[13px] text-muted">No alerts for this customer.</p>} columns={[
              { key: "alert_number", label: "Alert", render: (a) => <span className="num font-medium">{a.alert_number}</span> },
              { key: "rules", label: "Rules", render: (a) => <span className="text-[12.5px] line-clamp-1 max-w-[220px]">{a.triggered_rules.map((r) => r.name).join(", ") || "Model / score"}</span> },
              { key: "amount", label: "Amount", align: "right", render: (a) => money(a.amount, 0) },
              { key: "risk", label: "Risk", render: (a) => <RiskBadge level={a.severity} score={a.risk_score} /> },
              { key: "status", label: "Status", render: (a) => <StatusBadge status={a.status} /> },
              { key: "created_at", label: "Raised", render: (a) => date(a.created_at) },
            ]} />
          </Card>
          <Card>
            <CardHeader title="Recent transactions" action={<Link to={`/compliance/transactions?q=${accounts[0]?.account_number || ""}`} className="link text-[13px]">Explore all</Link>} />
            <DataTable dense rows={txns} onRowClick={(t) => nav(`/compliance/transactions/${t.id}`)} columns={[
              { key: "created_at", label: "Date", render: (t) => <span className="text-[12.5px] whitespace-nowrap">{dateTime(t.created_at)}</span> },
              { key: "type", label: "Type", render: (t) => titleCase(t.type) },
              { key: "cp", label: "Counterparty", render: (t) => <span className="text-[12.5px]">{t.counterparty_account_number || t.payee?.name || "—"}</span> },
              { key: "amount", label: "Amount", align: "right", render: (t) => money(t.amount, 0) },
              { key: "risk", label: "Risk", render: (t) => t.risk ? <RiskBadge level={t.risk.level} score={t.risk.score} /> : "—" },
              { key: "status", label: "Status", render: (t) => <StatusBadge status={t.status} /> },
            ]} />
          </Card>
        </div>
      </div>
      <Modal open={modal} onClose={() => setModal(false)} title="Change customer risk level"
        footer={<><Button variant="secondary" onClick={() => setModal(false)}>Cancel</Button><Button loading={busy} disabled={(form.reason || "").trim().length < 5 || form.level === c.risk_level} onClick={save}>Save</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <div className="space-y-4">
          <Field label="Risk level" htmlFor="rl"><Select id="rl" value={form.level} onChange={(e) => setForm({ ...form, level: e.target.value })}>{[...SEVERITIES].reverse().map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select></Field>
          <Field label="Reason" htmlFor="rr" hint="Recorded in the audit trail"><Textarea id="rr" rows={3} value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></Field>
          <Notice>Customer risk level feeds the "customer" component of every future risk score.</Notice>
        </div>
      </Modal>
    </>
  );
}
