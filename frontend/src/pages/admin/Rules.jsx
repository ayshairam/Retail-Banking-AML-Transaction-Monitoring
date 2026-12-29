import { useState } from "react";
import { History, Pencil, Plus, Trash2 } from "lucide-react";
import { Badge, Button, Card, DataTable, ErrorState, Field, Input, Modal, Notice, PageHeader, Select, Skeleton, Textarea } from "../../components/ui";
import { Aml } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { useAuth } from "../../context/AuthContext";
import { dateTime, titleCase } from "../../utils/format";

const SEV = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];

function ParamFields({ schema, values, onChange }) {
  if (!schema) return null;
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {Object.entries(schema.parameters).map(([k, p]) => (
        <Field key={k} label={p.title || titleCase(k)} htmlFor={`p-${k}`} hint={[p.description, p.minimum != null && `min ${p.minimum}`, p.maximum != null && `max ${p.maximum}`].filter(Boolean).join(" · ")}>
          {p.type === "array" ? <Input id={`p-${k}`} value={(values[k] || []).join(", ")} onChange={(e) => onChange({ ...values, [k]: e.target.value.split(",").map((x) => x.trim()).filter(Boolean) })} />
            : <Input id={`p-${k}`} type="number" step={p.type === "integer" ? 1 : "any"} value={values[k] ?? ""} onChange={(e) => onChange({ ...values, [k]: e.target.value === "" ? "" : Number(e.target.value) })} />}
        </Field>
      ))}
    </div>
  );
}

export default function Rules() {
  const toast = useToast();
  const { isAdmin } = useAuth();
  const { data, loading, error, reload } = useAsync(() => Aml.rules(), []);
  const types = useAsync(() => Aml.ruleTypes(), []);
  const [modal, setModal] = useState(null);
  const [form, setForm] = useState({});
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const typeSchema = (k) => types.data?.find((t) => t.key === k);
  const openCreate = () => {
    const t = types.data?.[0];
    setErr(null);
    setForm({ code: "", name: "", description: "", rule_type: t?.key, severity: "MEDIUM", score_weight: 8, enabled: true, parameters: Object.fromEntries(Object.entries(t?.parameters || {}).map(([k, p]) => [k, p.default])) });
    setModal({ mode: "create" });
  };
  const openEdit = (r) => { setErr(null); setForm({ name: r.name, description: r.description, severity: r.severity, score_weight: r.score_weight, enabled: r.enabled, parameters: { ...r.parameters }, change_reason: "" }); setModal({ mode: "edit", r }); };
  const save = async () => {
    setBusy(true); setErr(null);
    try {
      if (modal.mode === "create") await Aml.createRule({ ...form, score_weight: Number(form.score_weight) });
      else await Aml.updateRule(modal.r.id, { ...form, score_weight: Number(form.score_weight) });
      toast.success(modal.mode === "create" ? "Rule created." : "Rule updated (new version)."); setModal(null); reload();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  const toggle = async (r) => { try { await Aml.updateRule(r.id, { enabled: !r.enabled, change_reason: r.enabled ? "Disabled from rule console" : "Enabled from rule console" }); toast.success(`Rule ${r.enabled ? "disabled" : "enabled"}.`); reload(); } catch (e) { toast.error(apiError(e).message); } };
  const remove = async () => { setBusy(true); try { await Aml.deleteRule(modal.r.id); toast.success("Rule deleted."); setModal(null); reload(); } catch (e) { setErr(apiError(e)); } finally { setBusy(false); } };
  return (
    <>
      <PageHeader eyebrow="Administration" title="AML rules" subtitle="Rules are stored in MongoDB and evaluated before every transaction posts. Changes apply immediately and are versioned." actions={isAdmin && <Button icon={Plus} onClick={openCreate} disabled={!types.data}>New rule</Button>} />
      {!isAdmin && <Notice className="mb-5" title="Read-only view">Rule changes are restricted to administrators (separation of duties). Ask an admin to change thresholds; every change is versioned.</Notice>}
      <Card>
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading ? <Skeleton className="h-80 m-4" /> : (
          <DataTable rows={data} columns={[
            { key: "name", label: "Rule", render: (r) => <div className="max-w-[320px]"><p className="font-medium">{r.name}</p><p className="text-[12px] text-muted num">{r.code} · {r.rule_type_label}</p><p className="text-[12px] text-muted line-clamp-2">{r.description}</p></div> },
            { key: "parameters", label: "Parameters", render: (r) => <div className="text-[12px] space-y-0.5">{Object.entries(r.parameters).map(([k, v]) => <p key={k}><span className="text-muted">{k}:</span> <span className="num">{Array.isArray(v) ? v.join(", ") : v.toLocaleString("en-IN")}</span></p>)}</div> },
            { key: "severity", label: "Severity", render: (r) => <Badge tone={r.severity === "LOW" ? "ok" : r.severity === "MEDIUM" ? "warn" : "risk"}>{titleCase(r.severity)}</Badge> },
            { key: "score_weight", label: "Weight", align: "right" },
            { key: "alert_count", label: "Alerts", align: "right" },
            { key: "version", label: "Ver.", align: "right", render: (r) => `v${r.version}` },
            { key: "enabled", label: "Enabled", render: (r) => <button role="switch" aria-checked={r.enabled} aria-label={`${r.enabled ? "Disable" : "Enable"} ${r.name}`} disabled={!isAdmin} onClick={() => toggle(r)} className={`relative h-6 w-11 rounded-full transition-colors disabled:opacity-60 disabled:cursor-not-allowed ${r.enabled ? "bg-brand-500" : "bg-line"}`}><span className={`absolute top-0.5 h-5 w-5 rounded-full bg-surface shadow transition-all ${r.enabled ? "left-[22px]" : "left-0.5"}`} /></button> },
            { key: "act", label: "", align: "right", render: (r) => <div className="flex justify-end gap-1">
              <Button size="sm" variant="ghost" icon={History} aria-label="Change history" onClick={() => setModal({ mode: "history", r })} />
              {isAdmin && <Button size="sm" variant="ghost" icon={Pencil} aria-label="Edit" onClick={() => openEdit(r)} />}
              {isAdmin && <Button size="sm" variant="ghost" icon={Trash2} aria-label="Delete" onClick={() => { setErr(null); setModal({ mode: "delete", r }); }} />}</div> },
          ]} />
        )}
      </Card>
      <Modal open={modal?.mode === "create" || modal?.mode === "edit"} onClose={() => setModal(null)} size="lg" title={modal?.mode === "create" ? "New AML rule" : `Edit ${modal?.r?.code}`}
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy} onClick={save}>Save</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <div className="grid gap-4 sm:grid-cols-2">
          {modal?.mode === "create" && <>
            <Field label="Code" htmlFor="code" hint="Upper case, e.g. AML_CASH_SPIKE"><Input id="code" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} /></Field>
            <Field label="Rule type" htmlFor="rt"><Select id="rt" value={form.rule_type} onChange={(e) => { const t = typeSchema(e.target.value); setForm({ ...form, rule_type: e.target.value, parameters: Object.fromEntries(Object.entries(t.parameters).map(([k, p]) => [k, p.default])) }); }}>
              {(types.data || []).map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}</Select></Field>
          </>}
          <Field label="Name" htmlFor="nm" className="sm:col-span-2"><Input id="nm" value={form.name || ""} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
          <Field label="Description" htmlFor="ds" className="sm:col-span-2"><Textarea id="ds" rows={2} value={form.description || ""} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
          <Field label="Severity" htmlFor="sv"><Select id="sv" value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })}>{SEV.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select></Field>
          <Field label="Score weight (0–40)" htmlFor="sw"><Input id="sw" type="number" min={0} max={40} value={form.score_weight} onChange={(e) => setForm({ ...form, score_weight: e.target.value })} /></Field>
          <label className="flex items-center gap-2 text-[13px] sm:col-span-2"><input type="checkbox" className="accent-brand-600" checked={!!form.enabled} onChange={(e) => setForm({ ...form, enabled: e.target.checked })} />Enabled</label>
          <div className="sm:col-span-2"><p className="font-semibold text-[13.5px] mb-2">Parameters</p><ParamFields schema={typeSchema(modal?.mode === "edit" ? modal.r.rule_type : form.rule_type)} values={form.parameters || {}} onChange={(p) => setForm({ ...form, parameters: p })} /></div>
          {modal?.mode === "edit" && <Field label="Reason for change (audited)" htmlFor="cr" className="sm:col-span-2"><Input id="cr" value={form.change_reason} onChange={(e) => setForm({ ...form, change_reason: e.target.value })} /></Field>}
        </div>
      </Modal>
      <Modal open={modal?.mode === "history"} onClose={() => setModal(null)} title={`Change history · ${modal?.r?.code}`} size="lg">
        <ol className="space-y-3">{[...(modal?.r?.change_log || [])].reverse().map((c) => <li key={c.version} className="rounded-xl border border-line p-3"><p className="font-medium text-[13.5px]">v{c.version} · {c.reason}</p><p className="text-[12px] text-muted">{c.by} · {dateTime(c.at)}</p>
          {Object.keys(c.changes || {}).length > 0 && <pre className="mt-2 text-[11.5px] bg-canvas rounded p-2 whitespace-pre-wrap">{JSON.stringify(c.changes, null, 1)}</pre>}</li>)}</ol>
      </Modal>
      <Modal open={modal?.mode === "delete"} onClose={() => setModal(null)} title="Delete rule" size="sm"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button variant="danger" loading={busy} onClick={remove}>Delete</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <p className="text-[14px]">Delete <b>{modal?.r?.name}</b>? Existing alerts keep their copy of the rule. Rules that already produced alerts cannot be deleted; disable them instead.</p>
        <Notice className="mt-3">Disabling is usually safer than deleting because it preserves history.</Notice>
      </Modal>
    </>
  );
}
