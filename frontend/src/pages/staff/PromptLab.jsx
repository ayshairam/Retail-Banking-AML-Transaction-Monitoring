import { useState } from "react";
import { FlaskConical, Play } from "lucide-react";
import AIUnavailable, { AIStatusPill, isAiUnavailable } from "../../components/AIUnavailable";
import { Badge, Button, Card, CardHeader, ErrorState, Markdown, Notice, PageHeader, Select, Skeleton } from "../../components/ui";
import { AI, Aml } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { money } from "../../utils/format";

const TECH = [
  ["zero_shot", "Zero-shot", "Task and facts only, no examples."],
  ["few_shot", "Few-shot", "Two worked examples show the expected format."],
  ["role_based", "Role-based", "System prompt gives the model an expert persona."],
  ["context_based", "Context-based (RAG)", "Full tagged alert, customer and transaction context, cite tags."],
];

export default function PromptLab() {
  const status = useAsync(() => AI.status(), []);
  const alerts = useAsync(() => Aml.alerts({ page_size: 50, sort: "risk" }), []);
  const [alertId, setAlertId] = useState("");
  const id = alertId || alerts.data?.items?.[0]?.id;
  const prompts = useAsync(() => (id ? AI.labPrompts(id) : Promise.resolve(null)), [id]);
  const [sel, setSel] = useState(TECH.map(([k]) => k));
  const [run, setRun] = useState(null);
  const go = async () => {
    setRun({ loading: true });
    try { setRun({ data: await AI.labRun(id, sel) }); } catch (e) { setRun({ error: apiError(e) }); }
  };
  return (
    <>
      <PageHeader eyebrow="Generative AI" title="Prompt engineering lab" subtitle="Compare four prompting techniques on the same alert. The exact messages are shown before anything is sent to the model." actions={<AIStatusPill status={status.data} />} />
      <Card className="p-5 mb-5">
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-[260px]"><label className="label" htmlFor="al">Alert</label>
            {alerts.error ? <ErrorState error={alerts.error} /> : <Select id="al" value={id || ""} onChange={(e) => { setAlertId(e.target.value); setRun(null); }}>
              {(alerts.data?.items || []).map((a) => <option key={a.id} value={a.id}>{a.alert_number} · {a.customer_name} · {money(a.amount, 0)} · score {a.risk_score}</option>)}</Select>}</div>
          <div className="flex flex-wrap gap-3 text-[13px]">{TECH.map(([k, l]) => <label key={k} className="inline-flex items-center gap-1.5"><input type="checkbox" className="accent-brand-600" checked={sel.includes(k)} onChange={(e) => setSel(e.target.checked ? [...sel, k] : sel.filter((x) => x !== k))} />{l}</label>)}</div>
          <Button icon={Play} disabled={!id || !sel.length} loading={run?.loading} onClick={go}>Run comparison</Button>
        </div>
        {run?.error && (isAiUnavailable(run.error) ? <AIUnavailable error={run.error} className="mt-4" /> : <ErrorState error={run.error} className="mt-4" />)}
      </Card>
      {prompts.loading ? <Skeleton className="h-80" /> : prompts.error ? <ErrorState error={prompts.error} /> : prompts.data && (
        <div className="grid gap-5 lg:grid-cols-2">
          {TECH.filter(([k]) => sel.includes(k)).map(([k, l, desc]) => {
            const out = run?.data?.[k];
            return (
              <Card key={k}>
                <CardHeader title={l} subtitle={desc} action={out && <Badge tone="brand">{(out.latency_ms / 1000).toFixed(1)} s · {out.completion_tokens ?? "?"} tokens</Badge>} />
                <div className="px-5 pb-5 space-y-3">
                  <details open={!out}><summary className="cursor-pointer text-[12.5px] text-muted">Messages sent ({prompts.data[k].length})</summary>
                    <div className="mt-2 space-y-2">{prompts.data[k].map((m, i) => <div key={i} className="rounded-lg bg-canvas p-3"><p className="text-[11px] font-semibold uppercase text-muted mb-1">{m.role}</p><pre className="text-[11.5px] whitespace-pre-wrap max-h-56 overflow-auto">{m.content}</pre></div>)}</div>
                  </details>
                  {out ? <div className="rounded-xl border border-line p-4"><p className="text-[11px] font-semibold uppercase text-muted mb-2">Model output · {out.model}</p><Markdown text={out.output} /></div>
                    : <p className="text-[12.5px] text-muted flex items-center gap-1.5"><FlaskConical size={14} />Output appears here after you run the comparison.</p>}
                </div>
              </Card>
            );
          })}
        </div>
      )}
      <Notice className="mt-5">Runs are logged in the audit trail. Only the context-based variant receives the full tagged data, so only it can cite evidence tags; compare the outputs for format consistency, accuracy and length.</Notice>
    </>
  );
}
