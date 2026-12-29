import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Briefcase, CheckSquare, FileSearch, Mail, MessageSquare, PauseCircle, Share2, UserCheck, Workflow, ScrollText } from "lucide-react";
import AIUnavailable, { isAiUnavailable } from "../../components/AIUnavailable";
import { FINAL, MLVerdict, ReasonChips, RiskBreakdown, RuleHits, TRANSITIONS } from "../../components/aml";
import { Badge, Button, Card, CardHeader, DataTable, ErrorState, Field, KV, Modal, Notice, PageHeader, RiskBadge, Select, Skeleton, StatusBadge, SyntheticTag, Textarea } from "../../components/ui";
import { AI, Aml, Cases, Txns } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { dateTime, money, timeAgo, titleCase } from "../../utils/format";

const STATUS_HELP = {
  UNDER_REVIEW: "You are actively investigating this alert.",
  ESCALATED: "Send to a compliance officer for a decision.",
  CLEARED: "False positive: activity is explained. Closes the alert (compliance officers only).",
  CONFIRMED_SUSPICIOUS: "Activity is suspicious. Closes the alert and raises the customer to HIGH risk (compliance officers only).",
};

export default function AlertDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const toast = useToast();
  const { user, isCompliance } = useAuth();
  const { data, loading, error, reload } = useAsync(() => Aml.alert(id), [id]);
  const staff = useAsync(() => Aml.assignees(), []);
  const [modal, setModal] = useState(null);
  const [form, setForm] = useState({});
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(null);
  const [aiErr, setAiErr] = useState(null);

  const run = async (key, fn, msg, after) => {
    setErr(null); setBusy(key);
    try { const r = await fn(); if (msg) toast.success(msg); setModal(null); await reload(); after?.(r); }
    catch (e) { const ae = apiError(e); if (key.startsWith("ai")) setAiErr(ae); else if (modal) setErr(ae); else toast.error(ae.message); }
    finally { setBusy(null); }
  };
  const openModal = (m, init = {}) => { setErr(null); setForm(init); setModal(m); };

  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading) return <Skeleton className="h-96" />;
  const { alert: a, transaction: t, customer: c, account, recent_transactions: recent, related_alerts: related, ai_reports: reports,
    case: linkedCase, audit = [], suggested_steps: steps = [], related_accounts: relatedAccounts = [] } = data;
  const top = Object.entries(a.risk_breakdown || {}).sort((x, y) => y[1] - x[1]).filter(([, v]) => v > 0).slice(0, 3);
  const closed = FINAL.includes(a.status);
  const options = TRANSITIONS[a.status].filter((s) => isCompliance || !FINAL.includes(s));
  const held = t?.status === "ON_HOLD";

  return (
    <>
      <PageHeader back={<Link to="/compliance/alerts" className="link text-[13px] inline-flex items-center gap-1 mb-2"><ArrowLeft size={14} />Alerts</Link>}
        eyebrow={`AML investigation workspace · raised ${timeAgo(a.created_at)}`} title={<span className="flex flex-wrap items-center gap-3"><span className="num">{a.alert_number}</span><RiskBadge level={a.severity} score={a.risk_score} /><StatusBadge status={a.status} /></span>}
        subtitle={a.summary}
        actions={<>{a.is_synthetic && <SyntheticTag />}
          {!closed && a.assigned_to !== user.id && <Button variant="secondary" icon={UserCheck} loading={busy === "assign"} onClick={() => run("assign", () => Aml.assign(a.id), "Alert assigned to you.")}>Assign to me</Button>}
          {!closed && <Button variant="secondary" icon={Workflow} onClick={() => openModal("assign", { assignee: a.assigned_to || "" })}>Reassign</Button>}
          {!closed && options.length > 0 && <Button icon={Workflow} onClick={() => openModal("status", { status: options[0], note: "" })}>Update status</Button>}
        </>} />

      {held && (
        <Notice tone="warn" icon={PauseCircle} className="mb-5" title={`Transaction ${t.reference} is on hold (${money(t.amount)})`}>
          {t.hold?.reason} The funds are reserved on the customer's account until a compliance officer releases or rejects it. The alert can't be closed while the hold is pending.
          {isCompliance ? (
            <div className="flex gap-2 mt-3">
              <Button size="sm" variant="accent" onClick={() => openModal("hold", { decision: "RELEASE", reason: "" })}>Release payment</Button>
              <Button size="sm" variant="danger-outline" onClick={() => openModal("hold", { decision: "REJECT", reason: "" })}>Reject payment</Button>
            </div>
          ) : <p className="mt-2 text-[12.5px]">Only compliance officers can decide holds. Escalate this alert if a decision is needed.</p>}
        </Notice>
      )}

      <div className="grid gap-5 xl:grid-cols-[1.5fr_1fr]">
        <div className="space-y-5">
          <Card>
            <CardHeader title="Why this alert was raised" action={<ReasonChips reasons={a.alert_reasons} />} />
            <div className="px-5 pb-5"><RuleHits rules={a.triggered_rules} /></div>
          </Card>
          <Card className="border-brand-500/40">
            <CardHeader title={<span className="flex items-center gap-2"><CheckSquare size={16} />Suggested next steps</span>} subtitle="Fixed investigation playbook for the rules that fired (not AI-generated)" />
            <ol className="px-5 pb-5 space-y-2">
              {steps.map((s, i) => (
                <li key={i} className="flex gap-3 text-[13px]"><span className="h-6 w-6 shrink-0 rounded-full bg-brand-500 text-charcoal grid place-items-center text-[11px] font-bold num">{i + 1}</span>
                  <span><span className="text-[11.5px] font-semibold uppercase tracking-wide text-muted">{s.rule}</span><br />{s.step}</span></li>
              ))}
            </ol>
          </Card>
          <Card>
            <CardHeader title="Flagged transaction" action={t && <Link to={`/compliance/transactions/${t.id}`} className="link text-[13px]">Open</Link>} />
            <div className="px-5 pb-5">
              <KV cols={3} items={[["Reference", <span className="num">{a.transaction_reference}</span>], ["Type", titleCase(a.transaction_type)], ["Amount", <span className="num font-semibold">{money(a.amount)}</span>],
                ["Status", t ? <StatusBadge status={t.status} /> : "—"], ["Date", dateTime(t?.created_at)], ["Channel", titleCase(t?.channel)],
                ["Country", t?.location_country], ["Counterparty", t?.counterparty_account_number || t?.payee?.name || "—"], ["Avg amount (90d)", money(t?.risk?.inputs?.avg_amount_90d, 0)]]} />
            </div>
          </Card>
          <Card>
            <CardHeader title="Customer's recent activity" subtitle="Up to 15 transactions before and including the flagged one" />
            <DataTable dense rows={recent} onRowClick={(r) => nav(`/compliance/transactions/${r.id}`)} columns={[
              { key: "created_at", label: "Date", render: (r) => <span className="text-[12.5px] whitespace-nowrap">{dateTime(r.created_at)}</span> },
              { key: "type", label: "Type", render: (r) => titleCase(r.type) },
              { key: "amount", label: "Amount", align: "right", render: (r) => money(r.amount, 0) },
              { key: "country", label: "Ctry", render: (r) => r.location_country },
              { key: "risk", label: "Risk", render: (r) => r.risk ? <RiskBadge level={r.risk.level} score={r.risk.score} /> : "—" },
              { key: "status", label: "Status", render: (r) => <span className="flex items-center gap-1"><StatusBadge status={r.status} />{r.id === a.transaction_id && <Badge tone="navy">flagged</Badge>}</span> },
            ]} />
          </Card>
          <Card>
            <CardHeader title="Related accounts" subtitle="Counterparties of this account by transfer volume (all time)"
              action={<Link to={`/compliance/network?customer=${c.id}`} className="link text-[13px] inline-flex items-center gap-1"><Share2 size={13} />Network view</Link>} />
            <DataTable dense rows={relatedAccounts} rowKey="account_number" empty={<p className="px-5 pb-5 text-[13px] text-muted">No transfer counterparties.</p>} columns={[
              { key: "account_number", label: "Account", render: (r) => <span className="num">{r.account_number}</span> },
              { key: "customer_name", label: "Holder", render: (r) => r.customer_id ? <Link to={`/compliance/customers/${r.customer_id}/risk`} className="link">{r.customer_name || "—"}</Link> : "—" },
              { key: "risk_level", label: "Risk", render: (r) => r.risk_level ? <RiskBadge level={r.risk_level} /> : "—" },
              { key: "transfers", label: "Transfers", align: "right" },
              { key: "total", label: "Volume", align: "right", render: (r) => money(r.total, 0) },
              { key: "flagged", label: "Flagged", align: "right", render: (r) => r.flagged ? <Badge tone="risk">{r.flagged}</Badge> : 0 },
            ]} />
          </Card>
          <Card>
            <CardHeader title="Investigation notes" subtitle="Visible to staff only" />
            <div className="px-5 pb-5">
              <ul className="space-y-3 mb-4">
                {(a.comments || []).map((m, i) => <li key={i} className="rounded-xl bg-canvas p-3"><p className="text-[13px]">{m.text}</p><p className="text-[11.5px] text-muted mt-1">{m.by_name || m.by} · {dateTime(m.at)}</p></li>)}
                {!a.comments?.length && <li className="text-[13px] text-muted">No notes yet.</li>}
              </ul>
              <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); const text = (form.comment || "").trim(); if (text.length >= 2) run("comment", () => Aml.comment(a.id, text), "Note added.", () => setForm({})); }}>
                <Textarea rows={2} placeholder="Add a note for the case file…" value={form.comment || ""} onChange={(e) => setForm({ ...form, comment: e.target.value })} aria-label="New note" maxLength={2000} />
                <Button type="submit" icon={MessageSquare} loading={busy === "comment"} disabled={(form.comment || "").trim().length < 2}>Add</Button>
              </form>
            </div>
          </Card>
        </div>

        <div className="space-y-5">
          <Card className="p-5 panel-steel-soft border-white/10">
            <div className="flex items-center justify-between gap-3">
              <div><p className="text-[11.5px] uppercase tracking-[0.12em] text-white/50 font-semibold">Case management</p>
                {linkedCase ? <p className="mt-1 font-semibold">{linkedCase.case_number} · <span className="text-white/70 font-normal">{titleCase(linkedCase.status)}</span></p>
                  : <p className="mt-1 text-[13px] text-white/75">Not part of a case yet.</p>}</div>
              <Briefcase className="text-brand-400 shrink-0" size={22} />
            </div>
            {linkedCase ? <Link to={`/compliance/cases/${linkedCase.id}`}><Button variant="accent" size="sm" className="mt-3 w-full">Open case</Button></Link>
              : <Button variant="accent" size="sm" className="mt-3 w-full" loading={busy === "case"}
                  onClick={() => run("case", () => Cases.create({ alert_ids: [a.id] }), "Case opened from this alert.", (r) => nav(`/compliance/cases/${r.case.id}`))}>Open a case from this alert</Button>}
          </Card>
          <Card className="p-5">
            <div className="flex items-baseline justify-between"><h3 className="font-semibold">Risk score</h3><span className="num text-[26px] font-bold">{a.risk_score}<span className="text-muted text-[14px] font-medium">/100</span></span></div>
            <p className="text-[12px] text-muted mb-3">Sum of seven weighted components (see AML policy).</p>
            {top.length > 0 && <p className="text-[12.5px] rounded-lg bg-canvas px-3 py-2 mb-4"><span className="font-semibold">Explanation: </span>the score is driven mostly by {top.map(([k, v]) => `${titleCase(k)} (+${v})`).join(", ")}{a.ml?.available ? `; the ML model estimates a ${Math.round(a.ml.probability_suspicious * 100)}% probability of suspicious activity` : ""}.</p>}
            <RiskBreakdown breakdown={a.risk_breakdown} />
          </Card>
          <Card className="p-5"><h3 className="font-semibold mb-3">ML model opinion</h3><MLVerdict ml={a.ml} /></Card>
          <Card className="p-5">
            <div className="flex items-start justify-between"><h3 className="font-semibold">Customer</h3><RiskBadge level={c.risk_level} /></div>
            <Link to={`/compliance/customers/${c.id}`} className="link font-medium">{c.full_name}</Link>
            <div className="mt-3"><KV items={[["Customer no.", c.customer_number], ["Occupation", c.occupation], ["Declared income", money(c.annual_income, 0)], ["KYC", titleCase(c.kyc_status)],
              ["Account", account ? <Link to={`/compliance/accounts/${account.id}`} className="link num">{account.account_number}</Link> : "—"], ["Balance", money(account?.balance, 0)]]} /></div>
            <Link to={`/compliance/customers/${c.id}/risk`}><Button size="sm" variant="secondary" className="mt-4 w-full">Customer risk profile</Button></Link>
          </Card>
          <Card className="p-5">
            <h3 className="font-semibold">AI assistance</h3>
            <p className="text-[12.5px] text-muted mt-1">Drafts are generated by the local LLM from this alert's data, saved for human review and never sent automatically.</p>
            <div className="grid gap-2 mt-3">
              <Button variant="secondary" icon={FileSearch} loading={busy === "ai-report"} onClick={() => { setAiErr(null); run("ai-report", () => AI.investigation(a.id), "Investigation report drafted.", (r) => nav(`/compliance/reports/${r.id}`)); }}>Draft investigation report</Button>
              <Button variant="secondary" icon={Mail} onClick={() => openModal("rfi", { documents: "source of funds and purpose of the transaction" })}>Draft customer RFI letter</Button>
            </div>
            {aiErr && (isAiUnavailable(aiErr) ? <AIUnavailable error={aiErr} className="mt-3" /> : <ErrorState error={aiErr} className="mt-3" />)}
            {reports?.length > 0 && <ul className="mt-4 space-y-1.5">{reports.map((r) => <li key={r.id}><Link to={`/compliance/reports/${r.id}`} className="link text-[13px]">{titleCase(r.kind)}</Link> <StatusBadge status={r.review_status} /> <span className="text-[11.5px] text-muted">{timeAgo(r.created_at)}</span></li>)}</ul>}
          </Card>
          <Card className="p-5">
            <h3 className="font-semibold mb-2">Other alerts for this customer</h3>
            {related?.length ? <ul className="space-y-2">{related.map((r) => <li key={r.id} className="flex items-center gap-2 text-[13px]"><Link to={`/compliance/alerts/${r.id}`} className="link num">{r.alert_number}</Link><RiskBadge level={r.severity} score={r.risk_score} /><StatusBadge status={r.status} /></li>)}</ul> : <p className="text-[13px] text-muted">None.</p>}
          </Card>
          <Card className="p-5">
            <h3 className="font-semibold mb-3">Timeline</h3>
            <ol className="relative border-l border-line ml-1.5 space-y-3">
              {[...(a.history || [])].reverse().map((h, i) => <li key={i} className="pl-4"><span className="absolute -left-[5px] mt-1.5 h-2.5 w-2.5 rounded-full bg-brand-500" /><p className="text-[13px] font-medium">{titleCase(h.action)}</p>{h.note && <p className="text-[12.5px] text-ink/80">{h.note}</p>}<p className="text-[11.5px] text-muted">{h.by} · {dateTime(h.at)}</p></li>)}
            </ol>
            <p className="text-[12px] text-muted mt-4">SLA due {dateTime(a.sla_due_at)} · owner {a.assigned_to_name || "unassigned"}</p>
          </Card>
          <Card className="p-5">
            <h3 className="font-semibold mb-3 flex items-center gap-2"><ScrollText size={16} />Audit history</h3>
            {audit.length ? <ul className="space-y-2 max-h-72 overflow-y-auto">{audit.map((e) => <li key={e.id} className="text-[12.5px] border-b border-line/70 pb-2"><span className="font-semibold">{titleCase(e.action)}</span> · {e.actor_email}<br /><span className="text-muted">{dateTime(e.created_at)}</span></li>)}</ul>
              : <p className="text-[13px] text-muted">No audited actions yet.</p>}
          </Card>
        </div>
      </div>

      <Modal open={modal === "status"} onClose={() => setModal(null)} title="Update alert status"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy === "status"} disabled={(form.note || "").trim().length < 5} onClick={() => run("status", () => Aml.setStatus(a.id, { status: form.status, note: form.note.trim() }), "Alert updated.")}>Save</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <div className="space-y-4">
          <Field label="New status" htmlFor="ns"><Select id="ns" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>{options.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select></Field>
          <p className="text-[12.5px] text-muted -mt-2">{STATUS_HELP[form.status]}</p>
          <Field label="Rationale (kept in the audit trail)" htmlFor="nt" hint="At least 5 characters"><Textarea id="nt" rows={4} value={form.note || ""} onChange={(e) => setForm({ ...form, note: e.target.value })} /></Field>
          {!isCompliance && <Notice>Only compliance officers can clear or confirm alerts. Escalate if you think the alert should be closed.</Notice>}
        </div>
      </Modal>
      <Modal open={modal === "assign"} onClose={() => setModal(null)} title="Assign alert"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy === "assign2"} disabled={!form.assignee} onClick={() => run("assign2", () => Aml.assign(a.id, form.assignee), "Alert reassigned.")}>Assign</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <Field label="Investigator" htmlFor="as"><Select id="as" value={form.assignee || ""} onChange={(e) => setForm({ ...form, assignee: e.target.value })}>
          <option value="">Choose…</option>{(staff.data || []).map((s) => <option key={s.id} value={s.id}>{s.full_name} · {titleCase(s.role)}</option>)}</Select></Field>
      </Modal>
      <Modal open={modal === "hold"} onClose={() => setModal(null)} title={form.decision === "RELEASE" ? "Release held payment" : "Reject held payment"}
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button variant={form.decision === "RELEASE" ? "accent" : "danger"} loading={busy === "hold"} disabled={(form.reason || "").trim().length < 5}
          onClick={() => run("hold", () => Txns.holdDecision(t.id, { decision: form.decision, reason: form.reason.trim() }), form.decision === "RELEASE" ? "Payment released and posted." : "Payment rejected; funds returned to available balance.")}>{form.decision === "RELEASE" ? "Release" : "Reject"}</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <p className="text-[13.5px] mb-3">{form.decision === "RELEASE" ? `Post ${money(t?.amount)} now. The customer is notified that the payment completed.` : `Cancel the ${money(t?.amount)} payment and release the reserved funds. The customer is told the payment could not be completed (no reason is disclosed).`}</p>
        <Field label="Reason (internal)" htmlFor="hr"><Textarea id="hr" rows={3} value={form.reason || ""} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></Field>
      </Modal>
      <Modal open={modal === "rfi"} onClose={() => setModal(null)} title="Draft request-for-information letter"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy === "ai-rfi"} disabled={(form.documents || "").trim().length < 5}
          onClick={() => { setAiErr(null); setModal(null); run("ai-rfi", () => AI.rfi(a.id, form.documents.trim()), "Letter drafted for review.", (r) => nav(`/compliance/reports/${r.id}`)); }}>Generate draft</Button></>}>
        <p className="text-[13px] text-muted mb-3">The letter asks the customer for documents without revealing that an alert exists (no tipping-off). The draft is checked for banned terms and must be approved before use.</p>
        <Field label="Documents to request" htmlFor="docs"><Textarea id="docs" rows={2} value={form.documents || ""} onChange={(e) => setForm({ ...form, documents: e.target.value })} maxLength={300} /></Field>
      </Modal>
    </>
  );
}
