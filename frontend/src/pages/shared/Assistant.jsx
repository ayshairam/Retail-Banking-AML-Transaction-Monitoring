import { useEffect, useRef, useState } from "react";
import { Bot, Lightbulb, Send, ShieldCheck, User } from "lucide-react";
import AIUnavailable, { AIStatusPill, SourcesList, isAiUnavailable } from "../../components/AIUnavailable";
import { Badge, Button, Card, CardHeader, ErrorState, Markdown, PageHeader, Textarea, cx } from "../../components/ui";
import { AI } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { timeAgo } from "../../utils/format";

const SUGGEST = {
  customer: ["Summarise my spending last month", "Do I have any unusual transactions?", "How could I save more each month?", "Explain my recent account activity",
    "Show my recent transfers", "Why is a payment pending review?"],
  staff: ["Summarise open critical alerts", "Show high risk customers", "Which rules triggered most this month?", "Explain the structuring rule",
    "What should I check for a rapid movement alert?", "Summarise held transactions"],
};

function Grounding({ g }) {
  if (!g) return null;
  return g.grounded
    ? <Badge tone="ok"><ShieldCheck size={12} />Grounded · {g.checked_items} facts checked</Badge>
    : <Badge tone="warn">Unverified values: {g.unverified.slice(0, 4).join(", ")}</Badge>;
}

export default function Assistant({ variant }) {
  const status = useAsync(() => AI.status(), []);
  const history = useAsync(() => AI.history(), []);
  const [msgs, setMsgs] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [insights, setInsights] = useState(null);
  const end = useRef(null);
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: "smooth", block: "end" }); }, [msgs]);

  const ask = async (text) => {
    const q = (text ?? input).trim();
    if (q.length < 2 || busy) return;
    setInput("");
    const turns = msgs.filter((m) => m.role === "assistant" ? m.content : true).filter((m) => !m.error).map(({ role, content }) => ({ role, content })).slice(-6);
    setMsgs((m) => [...m, { role: "user", content: q }]);
    setBusy(true);
    try {
      const r = await AI.chat(q, turns);
      setMsgs((m) => [...m, { role: "assistant", content: r.answer, sources: r.sources, grounding: r.grounding, model: r.model, latency: r.latency_ms }]);
      history.reload();
    } catch (e) {
      setMsgs((m) => [...m, { role: "assistant", error: apiError(e) }]);
    } finally { setBusy(false); }
  };
  const runInsights = async () => {
    setInsights({ loading: true });
    try { setInsights({ data: await AI.insights() }); } catch (e) { setInsights({ error: apiError(e) }); }
  };

  return (
    <>
      <PageHeader eyebrow={variant === "staff" ? "AI copilot · RAG over live data" : "CBA AI banking assistant"} title={variant === "staff" ? "Compliance copilot" : "Your AI banking assistant"}
        subtitle={variant === "staff" ? "Ask about alerts, customers, rules and trends. Answers are grounded in live CBA platform data and the AML policy." : "Ask about your accounts, spending and banking rules. The assistant only sees your own data."}
        actions={<>{msgs.length > 0 && <Button variant="secondary" size="sm" onClick={() => setMsgs([])}>New conversation</Button>}<AIStatusPill status={status.data} /></>} />
      <div className="grid gap-5 lg:grid-cols-[1fr_320px] items-start">
        <Card className="flex flex-col h-[calc(100vh-220px)] min-h-[460px]">
          <div className="flex-1 overflow-y-auto p-5 space-y-5">
            {!msgs.length && (
              <div className="text-center py-8">
                <span className="mx-auto h-14 w-14 rounded-2xl bg-gold/10 text-gold-light border border-gold/30 grid place-items-center"><Bot size={26} /></span>
                <p className="font-display font-bold text-[18px] mt-3">How can I help today?</p>
                <p className="text-[13px] text-muted mt-1 max-w-md mx-auto">{variant === "staff" ? "Answers use retrieved alerts, customers and the AML policy. Decisions stay with you." : "I can read your own accounts and transactions to explain activity. I can't move money or make changes."}</p>
                <div className="flex flex-wrap justify-center gap-2 mt-4 max-w-lg mx-auto">
                  {SUGGEST[variant].map((s) => <button key={s} onClick={() => ask(s)} className="rounded-full border border-line bg-surface px-3 py-1.5 text-[12.5px] hover:border-charcoal hover:bg-brand-50 transition-colors">{s}</button>)}
                </div>
              </div>
            )}
            {msgs.map((m, i) => (
              <div key={i} className={cx("flex gap-3", m.role === "user" && "flex-row-reverse")}>
                <span className={cx("h-8 w-8 rounded-full grid place-items-center shrink-0", m.role === "user" ? "bg-surface-3 text-ink border border-white/10" : "bg-gold/10 text-gold-light border border-gold/30")}>{m.role === "user" ? <User size={15} /> : <Bot size={15} />}</span>
                <div className={cx("max-w-[85%] min-w-0", m.role === "user" && "text-right")}>
                  {m.role === "user" ? <p className="inline-block rounded-2xl rounded-tr-sm bg-gold/[0.12] border border-gold/25 text-ink px-4 py-2.5 text-[13.5px] text-left">{m.content}</p>
                    : m.error ? (isAiUnavailable(m.error) ? <AIUnavailable error={m.error} /> : <ErrorState error={m.error} />)
                    : (
                      <div className="rounded-2xl rounded-tl-sm border border-line bg-surface px-4 py-3">
                        <Markdown text={m.content} />
                        <div className="flex flex-wrap items-center gap-2 mt-3 text-[11.5px] text-muted"><Grounding g={m.grounding} /><span>{m.model} · {(m.latency / 1000).toFixed(1)}s</span></div>
                        <SourcesList sources={m.sources} title="Sources" />
                      </div>
                    )}
                </div>
              </div>
            ))}
            {busy && (
              <div className="flex gap-3 items-center pl-0.5" role="status">
                <span className="h-8 w-8 rounded-full grid place-items-center bg-brand-50 text-brand-800"><Bot size={15} /></span>
                <span className="rounded-2xl rounded-tl-sm border border-line bg-surface px-4 py-3 flex items-center gap-1.5">
                  {[0, 1, 2].map((d) => <span key={d} className="h-1.5 w-1.5 rounded-full bg-gold/70 animate-pulse-dot" style={{ animationDelay: `${d * 0.2}s` }} />)}
                  <span className="ml-2 text-[12.5px] text-muted">Retrieving your data and generating an answer…</span>
                </span>
              </div>
            )}
            <div ref={end} />
          </div>
          <form className="border-t border-line p-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); ask(); }}>
            <Textarea rows={1} className="resize-none min-h-[42px]" placeholder="Ask a question…" value={input} maxLength={1000} aria-label="Message"
              onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(); } }} />
            <Button type="submit" icon={Send} loading={busy} disabled={input.trim().length < 2} aria-label="Send" />
          </form>
        </Card>
        <div className="space-y-4">
          {variant === "customer" && (
            <Card className="p-5">
              <h3 className="font-semibold flex items-center gap-2"><Lightbulb size={16} />Personal insights</h3>
              <p className="text-[13px] text-muted mt-1">A short AI summary of your last 90 days of spending with practical suggestions.</p>
              <Button className="mt-3 w-full" variant="secondary" loading={insights?.loading} onClick={runInsights}>Generate insights</Button>
              {insights?.error && (isAiUnavailable(insights.error) ? <AIUnavailable error={insights.error} className="mt-3" /> : <ErrorState error={insights.error} className="mt-3" />)}
              {insights?.data && <div className="mt-3"><Markdown text={insights.data.content} /><p className="text-[11.5px] text-muted mt-2">{insights.data.model} · AI-generated, check before acting.</p></div>}
            </Card>
          )}
          <Card>
            <CardHeader title="Recent questions" />
            <ul className="px-5 pb-4 space-y-2">
              {history.error ? <li className="text-[13px] text-muted">Could not load history.</li> : !(history.data || []).length ? <li className="text-[13px] text-muted">No saved conversations yet. Only answered questions are saved.</li>
                : history.data.slice(0, 8).map((h) => (
                  <li key={h.id}><button className="text-left text-[13px] hover:text-brand-700 line-clamp-2" onClick={() => setMsgs((m) => [...m, { role: "user", content: h.question }, { role: "assistant", content: h.answer, grounding: h.grounding, model: h.model, latency: h.latency_ms }])}>{h.question}</button>
                    <p className="text-[11.5px] text-muted">{timeAgo(h.created_at)}</p></li>
                ))}
            </ul>
          </Card>
          <Card className="p-5 text-[12.5px] text-muted space-y-2">
            <p className="font-semibold text-ink text-[13px]">Responsible AI</p>
            <p>Answers come from a local model (Ollama) using only data retrieved for your role. Numbers are checked against that data; unverified values are flagged.</p>
            <p>The assistant cannot move money or change records. {variant === "staff" ? "Decisions on alerts stay with a human investigator." : ""}</p>
          </Card>
        </div>
      </div>
    </>
  );
}
