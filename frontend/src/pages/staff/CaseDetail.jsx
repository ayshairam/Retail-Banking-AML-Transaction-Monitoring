import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Download, FileText, Flag, ShieldCheck, Upload, Gavel, Link2, MessageSquare, Paperclip, ScrollText, Share2, UserCheck, Workflow } from "lucide-react";
import {
  Badge, Button, Card, CardHeader, DataTable, ErrorState, Field, Input, KV, Modal, Notice, PageHeader, RiskBadge, Select, Skeleton, StatusBadge, SyntheticTag, Tabs, Textarea, cx,
} from "../../components/ui";
import { Aml, Cases } from "../../api/services";
import { apiError, download } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { dateTime, money, timeAgo, titleCase } from "../../utils/format";
import { PRIORITIES } from "./Cases";

const NEXT = { OPEN: ["INVESTIGATING", "ESCALATED", "PENDING_DECISION"], INVESTIGATING: ["ESCALATED", "PENDING_DECISION"], ESCALATED: ["INVESTIGATING", "PENDING_DECISION"], PENDING_DECISION: ["INVESTIGATING", "ESCALATED"], CLOSED: [] };
const OUTCOMES = [
  ["NO_FURTHER_ACTION", "No further action: activity explained"],
  ["SUSPICIOUS_MATTER_REPORTED", "Suspicious matter reported to the regulator"],
  ["ACCOUNT_RESTRICTED", "Account restricted"],
  ["CUSTOMER_EXITED", "Customer relationship exited"],
  ["REFERRED_EXTERNALLY", "Referred to law enforcement / external party"],
];
const EVIDENCE_KINDS = ["DOCUMENT", "TRANSACTION", "COMMUNICATION", "EXTERNAL_CHECK", "OTHER"];
const ICON = { CASE_OPENED: Flag, CASE_NOTE_ADDED: MessageSquare, CASE_EVIDENCE_ADDED: Paperclip, CASE_EVIDENCE_UPLOADED: Upload, CASE_ASSIGNED: UserCheck, CASE_CLOSED: Gavel, CASE_ALERTS_LINKED: Link2 };

export default function CaseDetail() {
  const { id } = useParams();
  const toast = useToast();
  const { isCompliance } = useAuth();
  const { data, loading, error, reload, setData } = useAsync(() => Cases.get(id), [id]);
  const staff = useAsync(() => Aml.assignees(), []);
  const [tab, setTab] = useState("timeline");
  const [modal, setModal] = useState(null);
  const [form, setForm] = useState({});
  const [busy, setBusy] = useState(null);
  const [err, setErr] = useState(null);
  const [note, setNote] = useState("");

  const run = async (key, fn, msg) => {
    setBusy(key); setErr(null);
    try { const r = await fn(); setData(r); toast.success(msg); setModal(null); return true; }
    catch (e) { const ae = apiError(e); if (modal) setErr(ae); else toast.error(ae.message); return false; }
    finally { setBusy(null); }
  };
  const openModal = (m, init = {}) => { setErr(null); setForm(init); setModal(m); };
  const linkable = useAsync(() => (modal === "link" && data ? Aml.alerts({ customer_id: data.case.customer_id, status: "OPEN,UNDER_REVIEW,ESCALATED", page_size: 50 }) : Promise.resolve(null)), [modal, data?.case?.id]);

  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading || !data) return <Skeleton className="h-96" />;
  const { case: c, alerts, customer, audit } = data;
  const closed = c.status === "CLOSED";
  const overdue = !closed && new Date(c.due_at) < new Date();

  return (
    <>
      <PageHeader back={<Link to="/compliance/cases" className="link text-[13px] inline-flex items-center gap-1 mb-2"><ArrowLeft size={14} />Cases</Link>}
        eyebrow={`Investigation case · opened ${timeAgo(c.created_at)} by ${c.created_by}`}
        title={<span className="flex flex-wrap items-center gap-3"><span className="num">{c.case_number}</span><RiskBadge level={c.priority} /><StatusBadge status={c.status} />{overdue && <Badge tone="risk">Overdue</Badge>}</span>}
        subtitle={c.title}
        actions={<>{c.is_synthetic && <SyntheticTag />}
          {!closed && <Button variant="secondary" icon={UserCheck} onClick={() => openModal("assign", { assignee: c.assigned_to || "" })}>Assign</Button>}
          {!closed && <Button variant="secondary" icon={Workflow} onClick={() => openModal("status", { status: NEXT[c.status][0], note: "" })}>Change status</Button>}
          {!closed && NEXT[c.status].includes("ESCALATED") && <Button variant="navy" icon={Flag} onClick={() => openModal("status", { status: "ESCALATED", note: "" })}>Escalate</Button>}
          {!closed && isCompliance && <Button variant="accent" icon={Gavel} onClick={() => openModal("resolve", { outcome: OUTCOMES[0][0], rationale: "" })}>Record decision</Button>}
        </>} />

      {closed && c.resolution && (
        <Notice tone={c.resolution.outcome === "NO_FURTHER_ACTION" ? "ok" : "warn"} icon={Gavel} className="mb-5" title={`Decision: ${OUTCOMES.find((o) => o[0] === c.resolution.outcome)?.[1] || titleCase(c.resolution.outcome)}`}>
          {c.resolution.rationale}<p className="text-[12px] text-muted mt-1">{c.resolution.decided_by_name} · {dateTime(c.resolution.decided_at)}</p>
        </Notice>
      )}

      <div className="grid gap-5 xl:grid-cols-[1.6fr_1fr]">
        <div className="space-y-5">
          <Card>
            <Tabs className="px-3" value={tab} onChange={setTab} tabs={[
              { value: "timeline", label: "Timeline", count: c.timeline.length }, { value: "notes", label: "Internal notes", count: c.notes.length },
              { value: "evidence", label: "Evidence", count: c.evidence.length }, { value: "audit", label: "Audit history", count: audit.length }]} />
            <div className="p-5">
              {tab === "timeline" && (
                <ol className="relative border-l-2 border-line ml-3 space-y-4">
                  {[...c.timeline].reverse().map((e) => { const I = ICON[e.action] || Workflow; return (
                    <li key={e.id} className="pl-6 relative">
                      <span className={cx("absolute -left-[13px] top-0 h-6 w-6 rounded-full grid place-items-center", e.action === "CASE_CLOSED" ? "bg-gold/10 text-gold-light border border-gold/30" : e.action === "CASE_ESCALATED" ? "bg-navy text-white" : "bg-brand-500 text-charcoal")}><I size={12} /></span>
                      <p className="text-[13.5px] font-semibold">{titleCase(e.action.replace(/^CASE_/, ""))}</p>
                      {e.note && <p className="text-[13px] text-ink/80 whitespace-pre-line">{e.note}</p>}
                      <p className="text-[11.5px] text-muted">{e.by_name} · {dateTime(e.at)}</p>
                    </li>); })}
                </ol>
              )}
              {tab === "notes" && (<>
                <ul className="space-y-3 mb-4">
                  {c.notes.map((n) => <li key={n.id} className="rounded-xl bg-canvas p-3"><p className="text-[13.5px] whitespace-pre-line">{n.text}</p><p className="text-[11.5px] text-muted mt-1">{n.by_name} · {dateTime(n.at)}</p></li>)}
                  {!c.notes.length && <li className="text-[13px] text-muted">No notes yet.</li>}
                </ul>
                {!closed && (
                  <form className="flex gap-2" onSubmit={async (e) => { e.preventDefault(); if (note.trim() && await run("note", () => Cases.note(c.id, note.trim()), "Note added.")) setNote(""); }}>
                    <Textarea rows={2} placeholder="Internal note (staff only)…" value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} aria-label="New note" />
                    <Button type="submit" icon={MessageSquare} loading={busy === "note"} disabled={!note.trim()}>Add</Button>
                  </form>
                )}
              </>)}
              {tab === "evidence" && (<>
                <ul className="space-y-3 mb-4">
                  {c.evidence.map((e) => (
                    <li key={e.id} className="rounded-xl border border-line p-3.5 flex gap-3">
                      <span className="h-9 w-9 shrink-0 rounded-lg bg-canvas grid place-items-center"><FileText size={16} /></span>
                      <div className="min-w-0"><p className="font-semibold text-[13.5px]">{e.title} <Badge tone="neutral" className="ml-1">{titleCase(e.kind)}</Badge></p>
                        <p className="text-[13px] text-ink/80 mt-0.5">{e.description}</p>
                        {e.reference && <p className="text-[12px] num mt-0.5">Ref: {e.reference}</p>}
                        {e.file && (
                          <div className="mt-2 flex flex-wrap items-center gap-2 text-[12px]">
                            <Button size="sm" variant="secondary" icon={Download} loading={busy === `dl-${e.id}`}
                              onClick={() => run(`dl-${e.id}`, () => download(`/cases/${c.id}/evidence/${e.id}/download`, undefined, e.file.filename), "Downloaded. The file's hash was verified.")}>{e.file.filename}</Button>
                            <span className="text-muted">{(e.file.size / 1024).toFixed(1)} KB</span>
                            <span className="inline-flex items-center gap-1 text-muted num" title={e.file.sha256}><ShieldCheck size={12} />SHA-256 {e.file.sha256.slice(0, 12)}…</span>
                          </div>
                        )}
                        <p className="text-[11.5px] text-muted mt-1">{e.by_name} · {dateTime(e.at)}</p></div>
                    </li>
                  ))}
                  {!c.evidence.length && <li className="text-[13px] text-muted">No evidence recorded yet.</li>}
                </ul>
                {!closed && <div className="flex flex-wrap gap-2">
                  <Button variant="secondary" icon={Upload} onClick={() => openModal("upload", { kind: "DOCUMENT", title: "", description: "", file: null })}>Upload document</Button>
                  <Button variant="ghost" icon={Paperclip} onClick={() => openModal("evidence", { kind: "DOCUMENT", title: "", description: "", reference: "" })}>Record evidence without a file</Button></div>}
              </>)}
              {tab === "audit" && (
                <DataTable dense rows={audit} columns={[
                  { key: "created_at", label: "When", render: (r) => <span className="text-[12.5px] whitespace-nowrap">{dateTime(r.created_at)}</span> },
                  { key: "action", label: "Action", render: (r) => titleCase(r.action) },
                  { key: "actor_email", label: "Actor" },
                  { key: "actor_role", label: "Role", render: (r) => titleCase(r.actor_role) },
                ]} />
              )}
            </div>
          </Card>
          <Card>
            <CardHeader title="Linked alerts" subtitle={`${alerts.length} alert${alerts.length === 1 ? "" : "s"} · ${money(c.total_amount)} total`} action={!closed && <Button size="sm" variant="secondary" icon={Link2} onClick={() => openModal("link", { ids: [] })}>Link alert</Button>} />
            <DataTable dense rows={alerts} columns={[
              { key: "alert_number", label: "Alert", render: (a) => <Link to={`/compliance/alerts/${a.id}`} className="link num">{a.alert_number}</Link> },
              { key: "rules", label: "Rules", render: (a) => <span className="text-[12.5px]">{a.triggered_rules.map((r) => r.name).join(", ") || "Risk score / ML"}</span> },
              { key: "amount", label: "Amount", align: "right", render: (a) => money(a.amount, 0) },
              { key: "risk", label: "Risk", render: (a) => <RiskBadge level={a.severity} score={a.risk_score} /> },
              { key: "status", label: "Alert status", render: (a) => <StatusBadge status={a.status} /> },
            ]} />
          </Card>
        </div>
        <div className="space-y-5">
          <Card className="p-5">
            <h3 className="font-semibold mb-3">Case details</h3>
            <KV cols={1} items={[["Investigator", c.assigned_to_name || "Unassigned"], ["Priority", <span className="flex items-center gap-2"><RiskBadge level={c.priority} />{!closed && <Select className="h-8 w-auto text-[12.5px]" value={c.priority} aria-label="Change priority" onChange={(e) => run("prio", () => Cases.priority(c.id, e.target.value), "Priority updated.")}>{PRIORITIES.map((p) => <option key={p} value={p}>{titleCase(p)}</option>)}</Select>}</span>],
              ["Due (SLA)", <span className={overdue ? "text-risk-600 font-semibold" : ""}>{dateTime(c.due_at)}</span>], ["Highest risk score", c.max_risk_score], ["Opened", dateTime(c.created_at)], ["Last update", timeAgo(c.updated_at)]]} />
            {c.description && <p className="mt-4 text-[13px] rounded-lg bg-canvas p-3">{c.description}</p>}
          </Card>
          {customer && (
            <Card className="p-5">
              <div className="flex items-start justify-between"><h3 className="font-semibold">Subject customer</h3><RiskBadge level={customer.risk_level} /></div>
              <p className="font-medium mt-1">{customer.full_name}</p>
              <div className="mt-3"><KV cols={1} items={[["Customer no.", customer.customer_number], ["Occupation", customer.occupation], ["Declared income", money(customer.annual_income, 0)], ["KYC", titleCase(customer.kyc_status)], ["PEP", customer.pep ? "Yes" : "No"]]} /></div>
              <div className="grid grid-cols-2 gap-2 mt-4">
                <Link to={`/compliance/customers/${customer.id}/risk`}><Button size="sm" variant="secondary" className="w-full">Customer 360</Button></Link>
                <Link to={`/compliance/network?customer=${customer.id}`}><Button size="sm" variant="secondary" className="w-full" icon={Share2}>Network</Button></Link>
              </div>
            </Card>
          )}
          <Card className="p-5 text-[12.5px] text-muted space-y-1.5">
            <p className="font-semibold text-ink text-[13px] flex items-center gap-1.5"><ScrollText size={14} />Controls</p>
            <p>Status changes require a note. Decisions require a rationale and a compliance officer or administrator.</p>
            <p>Closing a case does not change the status of linked alerts: dispose of each alert from its own page.</p>
          </Card>
        </div>
      </div>

      <Modal open={modal === "status"} onClose={() => setModal(null)} title="Change case status"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy === "status"} disabled={(form.note || "").trim().length < 3} onClick={() => run("status", () => Cases.status(c.id, { status: form.status, note: form.note.trim() }), "Case updated.")}>Save</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <div className="space-y-4">
          <Field label="New status" htmlFor="cs"><Select id="cs" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>{NEXT[c.status].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select></Field>
          <Field label="Note (kept on the timeline)" htmlFor="cn"><Textarea id="cn" rows={3} value={form.note || ""} onChange={(e) => setForm({ ...form, note: e.target.value })} /></Field>
        </div>
      </Modal>
      <Modal open={modal === "assign"} onClose={() => setModal(null)} title="Assign investigator"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy === "assign"} disabled={!form.assignee} onClick={() => run("assign", () => Cases.assign(c.id, form.assignee), "Investigator assigned.")}>Assign</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <Field label="Investigator" htmlFor="ca"><Select id="ca" value={form.assignee || ""} onChange={(e) => setForm({ ...form, assignee: e.target.value })}>
          <option value="">Choose…</option>{(staff.data || []).map((s) => <option key={s.id} value={s.id}>{s.full_name} · {titleCase(s.role)}</option>)}</Select></Field>
      </Modal>
      <Modal open={modal === "evidence"} onClose={() => setModal(null)} title="Add evidence"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy === "ev"} disabled={(form.title || "").trim().length < 2 || (form.description || "").trim().length < 3}
          onClick={() => run("ev", () => Cases.evidence(c.id, { title: form.title.trim(), kind: form.kind, description: form.description.trim(), reference: form.reference?.trim() || null }), "Evidence recorded.")}>Save</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Title" htmlFor="et" className="sm:col-span-2"><Input id="et" maxLength={120} value={form.title || ""} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
          <Field label="Type" htmlFor="ek"><Select id="ek" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>{EVIDENCE_KINDS.map((k) => <option key={k} value={k}>{titleCase(k)}</option>)}</Select></Field>
          <Field label="Reference (optional)" htmlFor="er" hint="e.g. transaction ref or document no."><Input id="er" maxLength={120} value={form.reference || ""} onChange={(e) => setForm({ ...form, reference: e.target.value })} /></Field>
          <Field label="Description" htmlFor="ed" className="sm:col-span-2"><Textarea id="ed" rows={3} maxLength={2000} value={form.description || ""} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        </div>
        <p className="text-[12px] text-muted mt-3">Use this for evidence held elsewhere (for example a reference to a paper file). To attach the file itself, use Upload document.</p>
      </Modal>
      <Modal open={modal === "upload"} onClose={() => setModal(null)} title="Upload evidence document"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button icon={Upload} loading={busy === "up"} disabled={!form.file || (form.title || "").trim().length < 2 || (form.description || "").trim().length < 3}
          onClick={() => run("up", () => Cases.upload(c.id, form.file, { title: form.title.trim(), kind: form.kind, description: form.description.trim() }), "Document uploaded and fingerprinted.")}>Upload</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="File" htmlFor="uf" className="sm:col-span-2" hint="PDF, PNG, JPG, DOCX, XLSX, CSV, TXT or EML · up to 10 MB">
            <input id="uf" type="file" accept=".pdf,.png,.jpg,.jpeg,.docx,.xlsx,.csv,.txt,.eml" className="block w-full text-[13px] file:mr-3 file:rounded-lg file:border-0 file:bg-charcoal file:text-white file:px-3 file:py-2"
              onChange={(e) => { const f = e.target.files?.[0] || null; setForm({ ...form, file: f, title: form.title || (f ? f.name.replace(/\.[^.]+$/, "") : "") }); }} />
          </Field>
          {form.file && form.file.size > 10 * 1024 * 1024 && <p className="sm:col-span-2 text-[12.5px] text-risk-600">This file is larger than 10 MB and will be refused.</p>}
          <Field label="Title" htmlFor="ut" className="sm:col-span-2"><Input id="ut" maxLength={120} value={form.title || ""} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
          <Field label="Type" htmlFor="uk"><Select id="uk" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>{EVIDENCE_KINDS.map((k) => <option key={k} value={k}>{titleCase(k)}</option>)}</Select></Field>
          <Field label="What does it show?" htmlFor="ud" className="sm:col-span-2"><Textarea id="ud" rows={3} maxLength={2000} value={form.description || ""} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        </div>
        <p className="text-[12px] text-muted mt-3">The server checks the file type from its contents, stores it under a generated name (S3 with encryption when configured, otherwise local disk), and records its SHA-256 so any later change is detected on download.</p>
      </Modal>
      <Modal open={modal === "link"} onClose={() => setModal(null)} title="Link more alerts"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy === "link"} disabled={!form.ids?.length} onClick={() => run("link", () => Cases.link(c.id, form.ids), "Alerts linked.")}>Link</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <p className="text-[13px] text-muted mb-2">Open alerts for {c.customer_name} that are not yet in this case.</p>
        <div className="max-h-64 overflow-y-auto border border-line rounded-xl divide-y divide-line">
          {(linkable.data?.items || []).filter((a) => !c.alert_ids.includes(a.id)).map((a) => (
            <label key={a.id} className="flex items-center gap-3 px-3 py-2 text-[13px] cursor-pointer hover:bg-canvas">
              <input type="checkbox" className="h-4 w-4 accent-[#C6FF00]" checked={form.ids?.includes(a.id) || false} onChange={() => setForm((f) => ({ ...f, ids: f.ids.includes(a.id) ? f.ids.filter((x) => x !== a.id) : [...f.ids, a.id] }))} />
              <span className="num font-semibold">{a.alert_number}</span><span className="flex-1">{money(a.amount, 0)}</span>{a.case_number && <Badge>{a.case_number}</Badge>}<RiskBadge level={a.severity} score={a.risk_score} />
            </label>
          ))}
          {linkable.loading ? <Skeleton className="h-16 m-3" /> : !(linkable.data?.items || []).filter((a) => !c.alert_ids.includes(a.id)).length && <p className="p-3 text-[13px] text-muted">No other open alerts for this customer.</p>}
        </div>
      </Modal>
      <Modal open={modal === "resolve"} onClose={() => setModal(null)} title="Record case decision"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button variant="accent" loading={busy === "resolve"} disabled={(form.rationale || "").trim().length < 10}
          onClick={() => run("resolve", () => Cases.resolve(c.id, { outcome: form.outcome, rationale: form.rationale.trim() }), "Decision recorded and case closed.")}>Close case</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <div className="space-y-4">
          <Field label="Outcome" htmlFor="ro"><Select id="ro" value={form.outcome} onChange={(e) => setForm({ ...form, outcome: e.target.value })}>{OUTCOMES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select></Field>
          <Field label="Rationale" htmlFor="rr" hint="At least 10 characters. Kept permanently in the audit trail."><Textarea id="rr" rows={4} value={form.rationale || ""} onChange={(e) => setForm({ ...form, rationale: e.target.value })} /></Field>
          <Notice>This records the decision in the demo system only. No report is sent to any regulator.</Notice>
        </div>
      </Modal>
    </>
  );
}
