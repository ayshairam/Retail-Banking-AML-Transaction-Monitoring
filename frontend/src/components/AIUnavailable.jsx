/* Honest "AI is offline" panel: shows the real error, the remediation, and the data that WAS retrieved. */
import { useState } from "react";
import { PlugZap } from "lucide-react";
import { Notice } from "./ui";

export function isAiUnavailable(err) {
  return err && err.status === 503 && /^AI_/.test(err.code || "");
}

export function SourcesList({ sources, title = "Data retrieved for the model" }) {
  const [open, setOpen] = useState(null);
  if (!sources?.length) return null;
  return (
    <div className="mt-3">
      <p className="text-[12px] font-semibold text-muted uppercase tracking-wide mb-1.5">{title}</p>
      <ul className="space-y-1.5">
        {sources.map((s, i) => (
          <li key={i} className="rounded-lg border border-line bg-surface">
            <button type="button" className="w-full text-left px-3 py-2 text-[12.5px] flex items-center gap-2" onClick={() => setOpen(open === i ? null : i)} aria-expanded={open === i}>
              <span className="rounded bg-brand-50 px-1 text-[11px] font-semibold text-brand-700">{s.tag}</span>
              <span className="truncate">{s.title}</span>
            </button>
            {open === i && <pre className="px-3 pb-3 text-[11.5px] whitespace-pre-wrap text-ink/80 max-h-64 overflow-auto">{s.content}</pre>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function AIUnavailable({ error, className }) {
  const d = error?.details || {};
  const st = d.ai_status || {};
  return (
    <div className={className}>
      <Notice tone="warn" icon={PlugZap} title="The AI model is not available, so no text was generated">
        <p>{error.message}</p>
        {st.action_required && <p className="mt-1"><span className="font-semibold">How to fix: </span>{st.action_required}</p>}
        <p className="mt-1 text-[12px] text-muted">Provider {st.provider || "ollama"} · {st.base_url} · model {st.model}. CBA never shows placeholder AI text.</p>
      </Notice>
      <SourcesList sources={d.retrieved_sources} title="Data the assistant retrieved (would be sent to the model)" />
      {d.prompt_preview && (
        <details className="mt-3 text-[12.5px]"><summary className="cursor-pointer text-muted">Prompt that would be sent</summary>
          <pre className="mt-2 rounded-lg bg-canvas p-3 whitespace-pre-wrap text-[11.5px] max-h-72 overflow-auto">{d.prompt_preview}</pre></details>
      )}
    </div>
  );
}

export function AIStatusPill({ status }) {
  if (!status) return null;
  const ok = status.reachable && status.model_available;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[12px] font-medium ${ok ? "bg-ok-50 border-ok/20 text-ok-700" : "bg-warn-50 border-warn/25 text-warn-700"}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {ok ? `AI online · ${status.model}` : !status.reachable ? "AI offline · Ollama not reachable" : `AI offline · model ${status.model} not installed`}
    </span>
  );
}
