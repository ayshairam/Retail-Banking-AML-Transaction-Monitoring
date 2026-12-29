import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AlarmClock, Briefcase, Plus, Search } from "lucide-react";
import {
  Badge, Button, Card, DataTable, EmptyState, ErrorState, Field, Input, Modal, Notice, PageHeader, Pagination, RiskBadge, Select, Skeleton, StatusBadge, SyntheticTag, Tabs, Textarea,
} from "../../components/ui";
import { Aml, Cases as CaseApi } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { date, money, timeAgo, titleCase } from "../../utils/format";

export const CASE_STATUSES = ["OPEN", "INVESTIGATING", "ESCALATED", "PENDING_DECISION", "CLOSED"];
export const PRIORITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
const PAGE = 20;

function NewCaseModal({ open, onClose, onCreated }) {
  const [q, setQ] = useState("");
  const [picked, setPicked] = useState([]);
  const [form, setForm] = useState({ title: "", priority: "", description: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const alerts = useAsync(() => (open ? Aml.alerts({ status: "OPEN,UNDER_REVIEW,ESCALATED", q: q || undefined, sort: "risk", page_size: 30 }) : Promise.resolve(null)), [open, q]);
  const customer = picked[0]?.customer_id;
  const toggle = (a) => setPicked((p) => (p.some((x) => x.id === a.id) ? p.filter((x) => x.id !== a.id) : [...p, a]));
  const create = async () => {
    setBusy(true); setErr(null);
    try {
      const r = await CaseApi.create({ alert_ids: picked.map((a) => a.id), title: form.title || null, priority: form.priority || null, description: form.description || null });
      onCreated(r.case);
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open={open} onClose={onClose} title="Open an investigation case" size="lg"
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button variant="accent" loading={busy} disabled={!picked.length} onClick={create}>Open case ({picked.length} alert{picked.length === 1 ? "" : "s"})</Button></>}>
      {err && <ErrorState error={err} className="mb-3" />}
      <p className="text-[13px] text-muted mb-3">Select one or more open alerts for the same customer. Alerts already in an open case can't be added again.</p>
      <form className="relative mb-2" onSubmit={(e) => e.preventDefault()}>
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <Input className="pl-9" placeholder="Filter by alert, customer or account" value={q} onChange={(e) => setQ(e.target.value)} />
      </form>
      <div className="max-h-64 overflow-y-auto border border-line rounded-xl divide-y divide-line">
        {alerts.loading ? <Skeleton className="h-40 m-3" /> : (alerts.data?.items || []).map((a) => {
          const disabled = customer && a.customer_id !== customer;
          const on = picked.some((x) => x.id === a.id);
          return (
            <label key={a.id} className={`flex items-center gap-3 px-3 py-2 text-[13px] ${disabled ? "opacity-40" : "cursor-pointer hover:bg-canvas"}`}>
              <input type="checkbox" checked={on} disabled={disabled} onChange={() => toggle(a)} className="h-4 w-4 accent-[#C6FF00]" />
              <span className="num font-semibold">{a.alert_number}</span><span className="truncate flex-1">{a.customer_name}</span>
              {a.case_number && <Badge tone="neutral">{a.case_number}</Badge>}
              <span className="num">{money(a.amount, 0)}</span><RiskBadge level={a.severity} score={a.risk_score} />
            </label>
          );
        })}
        {!alerts.loading && !alerts.data?.items?.length && <p className="p-3 text-[13px] text-muted">No open alerts match.</p>}
      </div>
      <div className="grid gap-3 sm:grid-cols-2 mt-4">
        <Field label="Case title (optional)" htmlFor="ct" className="sm:col-span-2"><Input id="ct" maxLength={160} placeholder="Defaults to customer and rules" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
        <Field label="Priority" htmlFor="cp" hint="Defaults to the highest alert severity"><Select id="cp" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}><option value="">Automatic</option>{PRIORITIES.map((p) => <option key={p} value={p}>{titleCase(p)}</option>)}</Select></Field>
        <Field label="Summary (optional)" htmlFor="cd" className="sm:col-span-2"><Textarea id="cd" rows={2} maxLength={2000} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
      </div>
    </Modal>
  );
}

export default function Cases() {
  const nav = useNavigate();
  const toast = useToast();
  const [sp, setSp] = useSearchParams();
  const f = Object.fromEntries(sp.entries());
  const [q, setQ] = useState(f.q || "");
  const [open, setOpen] = useState(false);
  const params = useMemo(() => ({ ...f, page: Number(f.page || 1), page_size: PAGE }), [sp]); // eslint-disable-line
  const { data, loading, error, reload } = useAsync(() => CaseApi.list(params), [params]);
  const set = (k, v) => { const n = new URLSearchParams(sp); v ? n.set(k, v) : n.delete(k); if (k !== "page") n.delete("page"); setSp(n); };
  const counts = data?.counts || {};
  const openCount = CASE_STATUSES.filter((s) => s !== "CLOSED").reduce((a, s) => a + (counts[s] || 0), 0);

  return (
    <>
      <PageHeader eyebrow="Advanced AML case management" title="Investigation cases"
        subtitle="Group related alerts, assign investigators, collect evidence, escalate and record decisions. Every action is written to the case timeline and audit trail."
        actions={<><SyntheticTag /><Button variant="accent" icon={Plus} onClick={() => setOpen(true)}>New case</Button></>} />
      <div className="grid gap-4 grid-cols-2 lg:grid-cols-5 mb-5">
        {CASE_STATUSES.map((s) => (
          <button key={s} onClick={() => set("status", f.status === s ? "" : s)} className={`card p-4 text-left card-hover ${f.status === s ? "ring-2 ring-brand-500" : ""}`}>
            <p className="text-[12px] text-muted">{titleCase(s)}</p><p className="text-[24px] font-display font-bold num mt-1">{counts[s] || 0}</p>
          </button>
        ))}
      </div>
      {error && <ErrorState error={error} onRetry={reload} />}
      <Card>
        <Tabs className="px-3" value={f.assigned || ""} onChange={(v) => set("assigned", v)} tabs={[{ value: "", label: "All cases", count: data?.total }, { value: "me", label: "Assigned to me" }]} />
        <form className="flex flex-wrap gap-2 p-4 border-b border-line" onSubmit={(e) => { e.preventDefault(); set("q", q.trim()); }}>
          <div className="relative flex-1 min-w-[220px]"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" /><Input className="pl-9" placeholder="Case number, title, customer or alert" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <Select className="w-auto" value={f.priority || ""} onChange={(e) => set("priority", e.target.value)} aria-label="Priority"><option value="">All priorities</option>{PRIORITIES.map((p) => <option key={p} value={p}>{titleCase(p)}</option>)}</Select>
          <Button type="submit" variant="secondary">Search</Button>
        </form>
        {loading && !data ? <Skeleton className="h-64 m-4" /> : (
          <>
            <DataTable rows={data?.items || []} onRowClick={(c) => nav(`/compliance/cases/${c.id}`)}
              empty={<EmptyState icon={Briefcase} title="No cases yet" message={openCount ? "No cases match these filters." : "Open a case from an alert or with the New case button."} action={<Button variant="accent" icon={Plus} onClick={() => setOpen(true)}>New case</Button>} />}
              columns={[
                { key: "case_number", label: "Case", render: (c) => <div><p className="num font-semibold">{c.case_number}</p><p className="text-[11.5px] text-muted">{timeAgo(c.created_at)}</p></div> },
                { key: "title", label: "Title", render: (c) => <div className="min-w-[200px]"><p className="font-medium line-clamp-1">{c.title}</p><p className="text-[11.5px] text-muted">{c.customer_name} · {c.alert_numbers.length} alert{c.alert_numbers.length === 1 ? "" : "s"} · {c.evidence_count} evidence</p></div> },
                { key: "priority", label: "Priority", render: (c) => <RiskBadge level={c.priority} /> },
                { key: "status", label: "Status", render: (c) => <StatusBadge status={c.status} /> },
                { key: "assigned_to_name", label: "Investigator", render: (c) => c.assigned_to_name || <span className="text-muted">Unassigned</span> },
                { key: "total_amount", label: "Exposure", align: "right", render: (c) => money(c.total_amount, 0) },
                { key: "due_at", label: "Due", render: (c) => c.status === "CLOSED" ? <span className="text-muted text-[12px]">{titleCase(c.resolution?.outcome || "Closed")}</span> : c.overdue ? <Badge tone="risk"><AlarmClock size={11} />Overdue</Badge> : <span className="text-[12.5px]">{date(c.due_at)}</span> },
              ]} />
            {data && <Pagination page={data.page} pages={data.pages} total={data.total} pageSize={PAGE} onChange={(p) => set("page", String(p))} />}
          </>
        )}
      </Card>
      <Notice className="mt-5">Analysts can open cases, add notes and evidence, assign and escalate. Recording the final decision is limited to compliance officers and administrators (enforced by the API).</Notice>
      <NewCaseModal open={open} onClose={() => setOpen(false)} onCreated={(c) => { setOpen(false); toast.success(`${c.case_number} opened.`); nav(`/compliance/cases/${c.id}`); }} />
    </>
  );
}
