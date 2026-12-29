import { useState } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { Badge, Button, Card, Notice, DataTable, ErrorState, Field, Input, Modal, PageHeader, ScoreBar, Select, Skeleton } from "../../components/ui";
import { Aml } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { useAuth } from "../../context/AuthContext";
import { dateTime, titleCase } from "../../utils/format";

const CATS = ["STANDARD", "INCREASED_MONITORING", "HIGH_RISK"];
export default function Locations() {
  const toast = useToast();
  const { isAdmin } = useAuth();
  const { data, loading, error, reload } = useAsync(() => Aml.locations(), []);
  const [modal, setModal] = useState(null);
  const [form, setForm] = useState({});
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const open = (l) => { setErr(null); setForm(l ? { country: l.country, country_name: l.country_name, risk_score: l.risk_score, category: l.category } : { country: "", country_name: "", risk_score: 5, category: "STANDARD" }); setModal({ mode: l ? "edit" : "add" }); };
  const save = async () => { setBusy(true); setErr(null); try { await Aml.upsertLocation({ ...form, country: form.country.toUpperCase(), risk_score: Number(form.risk_score) }); toast.success("Location saved."); setModal(null); reload(); } catch (e) { setErr(apiError(e)); } finally { setBusy(false); } };
  const remove = async () => { setBusy(true); try { await Aml.deleteLocation(modal.l.country); toast.success("Location removed."); setModal(null); reload(); } catch (e) { setErr(apiError(e)); } finally { setBusy(false); } };
  return (
    <>
      <PageHeader eyebrow="Administration" title="Geographic risk configuration" subtitle="Country risk scores (0–15) feed the geography component of the risk score and the high-risk geography rule. Unlisted countries score 5." actions={isAdmin && <Button icon={Plus} onClick={() => open(null)}>Add country</Button>} />
      {!isAdmin && <Notice className="mb-5" title="Read-only view">Only administrators can change location risk scores.</Notice>}
      <Card>
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading ? <Skeleton className="h-60 m-4" /> : (
          <DataTable rows={data} columns={[
            { key: "country", label: "Code", render: (l) => <span className="num font-semibold">{l.country}</span> },
            { key: "country_name", label: "Country" },
            { key: "risk_score", label: "Risk score", render: (l) => <div className="flex items-center gap-3 w-44"><span className="num w-6">{l.risk_score}</span><ScoreBar value={l.risk_score} max={15} /></div> },
            { key: "category", label: "Category", render: (l) => <Badge tone={l.category === "HIGH_RISK" ? "risk" : l.category === "INCREASED_MONITORING" ? "warn" : "neutral"}>{titleCase(l.category)}</Badge> },
            { key: "updated_at", label: "Updated", render: (l) => <span className="text-[12.5px] text-muted">{dateTime(l.updated_at)} · {l.updated_by}</span> },
            { key: "act", label: "", align: "right", render: (l) => isAdmin && <div className="flex justify-end gap-1"><Button size="sm" variant="ghost" icon={Pencil} aria-label={`Edit ${l.country}`} onClick={() => open(l)} /><Button size="sm" variant="ghost" icon={Trash2} aria-label={`Remove ${l.country}`} onClick={() => { setErr(null); setModal({ mode: "delete", l }); }} /></div> },
          ]} />
        )}
      </Card>
      <Modal open={modal?.mode === "add" || modal?.mode === "edit"} onClose={() => setModal(null)} title={modal?.mode === "add" ? "Add country" : `Edit ${form.country}`}
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy} onClick={save}>Save</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="ISO code" htmlFor="cc"><Input id="cc" maxLength={2} disabled={modal?.mode === "edit"} value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value.toUpperCase() })} /></Field>
          <Field label="Country name" htmlFor="cn"><Input id="cn" value={form.country_name} onChange={(e) => setForm({ ...form, country_name: e.target.value })} /></Field>
          <Field label="Risk score (0–15)" htmlFor="rs"><Input id="rs" type="number" min={0} max={15} value={form.risk_score} onChange={(e) => setForm({ ...form, risk_score: e.target.value })} /></Field>
          <Field label="Category" htmlFor="ct"><Select id="ct" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>{CATS.map((c) => <option key={c} value={c}>{titleCase(c)}</option>)}</Select></Field>
        </div>
      </Modal>
      <Modal open={modal?.mode === "delete"} onClose={() => setModal(null)} title="Remove country" size="sm"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button variant="danger" loading={busy} onClick={remove}>Remove</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <p className="text-[14px]">Remove {modal?.l?.country_name}? It will fall back to the default score of 5.</p>
      </Modal>
    </>
  );
}
