import { useEffect, useState } from "react";
import { Activity, Save } from "lucide-react";
import { AIStatusPill } from "../../components/AIUnavailable";
import { Badge, Button, Card, CardHeader, ErrorState, Field, Input, KV, Notice, PageHeader, Skeleton } from "../../components/ui";
import { Admin, AI, Health } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { dateTime, titleCase } from "../../utils/format";

export default function SystemSettings() {
  const toast = useToast();
  const { data, loading, error, reload } = useAsync(() => Admin.settings(), []);
  const health = useAsync(() => Health.get(), []);
  const ai = useAsync(() => AI.status(), []);
  const [form, setForm] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (data) setForm(data); }, [data]);
  const save = async () => {
    setBusy(true); setErr(null);
    try { await Admin.updateSettings({ alert_ml_probability_threshold: Number(form.alert_ml_probability_threshold), hold_risk_score_threshold: Number(form.hold_risk_score_threshold), alert_min_risk_score_without_rule: Number(form.alert_min_risk_score_without_rule), hold_enabled: !!form.hold_enabled }); toast.success("Settings saved. They apply to the next transaction."); reload(); }
    catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  const h = health.data;
  return (
    <>
      <PageHeader eyebrow="Administration" title="System settings" subtitle="Decision thresholds for the AML engine and live health of every dependency." />
      <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr] items-start">
        <Card className="p-5">
          <h3 className="font-semibold mb-4">AML decision thresholds</h3>
          {error ? <ErrorState error={error} onRetry={reload} /> : loading || !form ? <Skeleton className="h-60" /> : (
            <div className="space-y-4">
              <Field label="Raise an alert when ML probability ≥" htmlFor="ml" hint="0.50–0.99. Lower values catch more but create more false positives."><Input id="ml" type="number" step="0.01" min="0.5" max="0.99" value={form.alert_ml_probability_threshold} onChange={(e) => setForm({ ...form, alert_ml_probability_threshold: e.target.value })} /></Field>
              <Field label="Raise an alert without a rule hit when risk score ≥" htmlFor="ns" hint="40–100"><Input id="ns" type="number" min="40" max="100" value={form.alert_min_risk_score_without_rule} onChange={(e) => setForm({ ...form, alert_min_risk_score_without_rule: e.target.value })} /></Field>
              <Field label="Hold a transaction for review when risk score ≥" htmlFor="hs" hint="50–100"><Input id="hs" type="number" min="50" max="100" value={form.hold_risk_score_threshold} onChange={(e) => setForm({ ...form, hold_risk_score_threshold: e.target.value })} /></Field>
              <label className="flex items-center gap-2 text-[13.5px]"><input type="checkbox" className="accent-brand-600" checked={!!form.hold_enabled} onChange={(e) => setForm({ ...form, hold_enabled: e.target.checked })} />Holds enabled (when off, high-risk transactions post and only raise an alert)</label>
              {err && <ErrorState error={err} />}
              <Button icon={Save} loading={busy} onClick={save}>Save settings</Button>
              {form.updated_at && <p className="text-[12px] text-muted">Last changed {dateTime(form.updated_at)} by {form.updated_by}</p>}
            </div>
          )}
        </Card>
        <div className="space-y-5">
          <Card>
            <CardHeader title="Service health" action={<Button size="sm" variant="ghost" icon={Activity} onClick={() => { health.reload(); ai.reload(); }}>Re-check</Button>} />
            <div className="px-5 pb-5">
              {health.error ? <ErrorState error={health.error} /> : !h ? <Skeleton className="h-40" /> : (
                <KV cols={1} items={[["API", <Badge tone="ok" dot>{h.status} · {h.environment}</Badge>],
                  ["MongoDB", <Badge tone={h.database.connected ? "ok" : "risk"} dot>{h.database.connected ? `Connected · transactions ${h.database.transactions_supported ? "supported" : "NOT supported"}` : "Disconnected"}</Badge>],
                  ...Object.entries(h.ml_models).map(([k, v]) => [titleCase(k), <Badge tone={v.available ? "ok" : "risk"} dot>{v.available ? `${v.selected_algorithm} v${v.version}` : "Not loaded"}</Badge>]),
                  ["LLM (Ollama)", <AIStatusPill status={ai.data} />],
                  h.storage && ["File storage", <Badge tone="neutral">{h.storage.backend}{h.storage.bucket ? ` · ${h.storage.bucket}` : ""}</Badge>]]} />
              )}
              {ai.data && !ai.data.model_available && <Notice tone="warn" className="mt-4" title="AI features are offline">{ai.data.action_required}</Notice>}
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}
