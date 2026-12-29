import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Activity, Info, Pause, Play, Radio, RefreshCw, Search, Siren, Waves } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import useEventStream from "../../hooks/useEventStream";
import {
  Badge, Button, Card, CardHeader, EmptyState, ErrorState, Input, LiveDot, Notice, PageHeader, RiskBadge, Segmented, Select, Skeleton, StatusBadge, SyntheticTag, cx,
} from "../../components/ui";
import { Intel, Stream } from "../../api/services";
import { apiError } from "../../api/client";
import { useToast } from "../../context/ToastContext";
import { dateTime, money, number, timeAgo, titleCase } from "../../utils/format";

const POLL_MS = 10000;
const META_MS = 30000;

/** Shape a streamed transaction summary like a feed item. */
const fromStream = (s) => ({
  id: s.id, reference: s.reference, type: s.type, amount: s.amount, status: s.status, channel: s.channel, account_number: s.account_number,
  counterparty_account_number: s.counterparty_account_number, payee: s.payee ? { name: s.payee } : null, is_flagged: s.is_flagged,
  created_at: s.created_at, risk: { level: s.risk_level, score: s.risk_score, triggered_rules: (s.triggered_rules || []).filter(Boolean).map((name) => ({ name })) },
  streamed: true,
});

function matches(t, f) {
  if (f.level && !f.level.split(",").includes(t.risk?.level)) return false;
  if (f.type && t.type !== f.type) return false;
  if (f.flagged_only && !t.is_flagged) return false;
  if (f.q) { const q = f.q.toLowerCase(); if (![t.reference, t.account_number, t.counterparty_account_number].some((v) => (v || "").toLowerCase().includes(q))) return false; }
  return true;
}

function StreamPanel({ windows, signals, status, onReview }) {
  const data = windows.slice(-30).map((w) => ({ t: new Date(w.window_start).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }), transactions: w.transactions, flagged: w.flagged }));
  return (
    <Card>
      <CardHeader title={<span className="flex items-center gap-2"><Waves size={16} />Stream processing</span>}
        subtitle="One-minute windows and cross-account detectors computed from the MongoDB change stream" action={<StreamBadge status={status} />} />
      <div className="px-3">
        {data.length ? (
          <ResponsiveContainer width="100%" height={140}>
            <BarChart data={data} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
              <XAxis dataKey="t" tick={{ fontSize: 10, fill: "#8F8F8B" }} stroke="#2A2C31" interval="preserveStartEnd" />
              <YAxis tick={{ fontSize: 10, fill: "#8F8F8B" }} stroke="#2A2C31" width={28} allowDecimals={false} />
              <Tooltip />
              <Bar dataKey="transactions" name="Transactions / min" fill="#D6B36A" isAnimationActive={false} />
              <Bar dataKey="flagged" name="Flagged" fill="#F0524F" isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        ) : <p className="px-2 pb-3 text-[12.5px] text-muted">No completed windows in the last hour. Windows appear once transactions arrive.</p>}
      </div>
      <p className="px-5 pt-1 pb-2 text-[12px] font-semibold uppercase tracking-wide text-muted">Detector signals</p>
      <ul className="divide-y divide-line border-t border-line max-h-72 overflow-y-auto">
        {signals.map((sg) => (
          <li key={sg.id || sg.key} className="px-5 py-3 text-[12.5px]">
            <div className="flex items-center gap-2"><Badge tone={sg.kind === "FAN_IN" ? "risk" : "warn"}>{sg.kind === "FAN_IN" ? "Fan-in" : "Burst"}</Badge>
              <span className="num font-semibold">{sg.account_number}</span><span className="text-muted ml-auto">{timeAgo(sg.detected_at)}</span></div>
            <p className="mt-1">{sg.message}</p>
            <p className="text-muted">{money(sg.volume, 0)} across {sg.transactions} transactions</p>
            {sg.status === "NEW" ? (
              <div className="mt-1.5 flex gap-2">
                <Button size="sm" variant="secondary" onClick={() => onReview(sg, "REVIEWED")}>Mark reviewed</Button>
                <Button size="sm" variant="ghost" onClick={() => onReview(sg, "DISMISSED")}>Dismiss</Button>
              </div>
            ) : <p className="mt-1 text-muted">{titleCase(sg.status)} by {sg.reviewed_by}</p>}
          </li>
        ))}
        {!signals.length && <li className="px-5 py-3 text-[12.5px] text-muted">No signals. Fan-in: 4+ senders to one account in 30 min. Burst: 6+ outgoing in 10 min.</li>}
      </ul>
    </Card>
  );
}

function StreamBadge({ status }) {
  return status === "open" ? <Badge tone="ok"><Radio size={11} />Streaming</Badge> : status === "connecting" ? <Badge tone="neutral">Connecting…</Badge> : <Badge tone="warn">Polling fallback</Badge>;
}
const LEVEL_BAR = { LOW: "bg-ok", MEDIUM: "bg-warn", HIGH: "bg-high", CRITICAL: "bg-risk shadow-[0_0_8px_rgba(240,82,79,.8)]" };

function WindowCard({ title, w }) {
  const total = w?.total || 0;
  return (
    <Card className="p-4">
      <p className="text-[12px] text-muted font-medium">{title}</p>
      <p className="text-[24px] font-display font-bold num mt-1">{number(total)}</p>
      <div className="flex h-2 rounded-full overflow-hidden bg-canvas mt-2" aria-hidden="true">
        {["LOW", "MEDIUM", "HIGH", "CRITICAL"].map((l) => total ? <span key={l} className={LEVEL_BAR[l]} style={{ width: `${((w.by_level[l] || 0) / total) * 100}%` }} /> : null)}
      </div>
      <p className="text-[11.5px] text-muted mt-1.5">{w?.flagged || 0} flagged · {w?.held || 0} held</p>
    </Card>
  );
}

export default function Monitoring() {
  const nav = useNavigate();
  const [filters, setFilters] = useState({ level: "", type: "", flagged_only: false, q: "" });
  const [q, setQ] = useState("");
  const [state, setState] = useState({ items: [], meta: null, loading: true, error: null });
  const [live, setLive] = useState(true);
  const [fresh, setFresh] = useState(new Set());
  const [lastPoll, setLastPoll] = useState(null);
  const latest = useRef(null);
  const filtersRef = useRef(filters);
  filtersRef.current = filters;
  const [windows, setWindows] = useState([]);
  const [signals, setSignals] = useState([]);
  const [lastEvent, setLastEvent] = useState(null);
  const toast = useToast();

  const onStream = useCallback((event, data) => {
    if (event === "txn") {
      const t = fromStream(data);
      setLastEvent(new Date());
      if (!matches(t, filtersRef.current)) return;
      setFresh((f) => new Set([...f, t.id]));
      setState((s) => ({ ...s, items: [t, ...s.items.filter((x) => x.id !== t.id)].slice(0, 200) }));
    } else if (event === "window") {
      setWindows((w) => [...w.filter((x) => x.window_start !== data.window_start), data].slice(-60));
    } else if (event === "signal") {
      setSignals((sg) => [data, ...sg].slice(0, 50));
      toast.info?.(`Stream signal: ${data.message}`);
    }
  }, [toast]);
  const streamStatus = useEventStream("/stream/events", onStream, { enabled: live });
  const streaming = live && streamStatus === "open";

  useEffect(() => {
    Stream.windows(60).then(setWindows).catch(() => {});
    Stream.signals().then(setSignals).catch(() => {});
  }, []);

  const review = async (sg, status) => {
    try {
      const r = await Stream.reviewSignal(sg.id || sg._id, { status, note: status === "REVIEWED" ? "Reviewed from live monitoring" : "Dismissed from live monitoring" });
      setSignals((all) => all.map((x) => ((x.id || x._id) === (sg.id || sg._id) ? r : x)));
    } catch (e) { toast.error(apiError(e).message); }
  };

  const params = useCallback((extra = {}) => {
    const p = { limit: 60, ...extra };
    if (filters.level) p.level = filters.level;
    if (filters.type) p.type = filters.type;
    if (filters.flagged_only) p.flagged_only = true;
    if (filters.q) p.q = filters.q;
    return p;
  }, [filters]);

  const load = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const r = await Intel.feed(params());
      latest.current = r.items[0]?.created_at || r.server_time;
      setState({ items: r.items, meta: r, loading: false, error: null });
      setFresh(new Set());
      setLastPoll(new Date());
    } catch (e) { setState((s) => ({ ...s, loading: false, error: apiError(e) })); }
  }, [params]);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (!live) return undefined;
    const t = setInterval(async () => {
      try {
        if (streaming) {  // the stream delivers transactions; only refresh the summary counters
          const r = await Intel.feed(params({ limit: 1 }));
          setLastPoll(new Date());
          setState((s) => ({ ...s, meta: { ...s.meta, last_hour: r.last_hour, last_24h: r.last_24h, last_7d: r.last_7d, recent_alerts: r.recent_alerts, latest_transaction_at: r.latest_transaction_at } }));
          return;
        }
        const r = await Intel.feed(params({ since: latest.current }));
        setLastPoll(new Date());
        if (r.items.length) {
          latest.current = r.items[0].created_at;
          setFresh(new Set(r.items.map((i) => i.id)));
          setState((s) => ({ ...s, items: [...r.items, ...s.items].slice(0, 200), meta: { ...r, items: undefined } }));
        } else {
          setState((s) => ({ ...s, meta: { ...s.meta, last_hour: r.last_hour, last_24h: r.last_24h, last_7d: r.last_7d, recent_alerts: r.recent_alerts, latest_transaction_at: r.latest_transaction_at } }));
        }
      } catch { /* keep showing the last good data; the next poll retries */ }
    }, streaming ? META_MS : POLL_MS);
    return () => clearInterval(t);
  }, [live, params, streaming]);

  const m = state.meta;
  return (
    <>
      <PageHeader eyebrow="Real-time transaction monitoring" title="Live monitoring"
        subtitle="Transactions arrive over a server-sent event stream the moment the AML engine writes them. If the stream drops, the page falls back to polling every 10 seconds."
        actions={<>
          <SyntheticTag />
          <StreamBadge status={live ? streamStatus : "offline"} />
          <LiveDot on={live} label={!live ? "Paused" : streaming ? `Live stream${lastEvent ? ` · last event ${timeAgo(lastEvent.toISOString())}` : ""}` : `Polled ${lastPoll ? timeAgo(lastPoll.toISOString()) : "…"}`} />
          <Button variant="secondary" size="sm" icon={live ? Pause : Play} onClick={() => setLive((v) => !v)}>{live ? "Pause" : "Resume"}</Button>
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={load}>Refresh</Button>
        </>} />
      <Notice tone="info" icon={Info} className="mb-5">
        This feed shows transactions written to the demo database by the app, the seed script, ETL imports or the labelled activity generator (<code>scripts/simulate_activity.py</code>, descriptions start with [SIM]). It is not connected to a real banking network.
        {m?.latest_transaction_at && <> Latest transaction recorded {timeAgo(m.latest_transaction_at)} ({dateTime(m.latest_transaction_at)}).</>}
      </Notice>
      {state.error && <ErrorState error={state.error} onRetry={load} className="mb-5" />}

      <div className="grid gap-4 sm:grid-cols-3">
        <WindowCard title="Last hour" w={m?.last_hour} />
        <WindowCard title="Last 24 hours" w={m?.last_24h} />
        <WindowCard title="Last 7 days" w={m?.last_7d} />
      </div>

      <div className="grid gap-5 xl:grid-cols-[1fr_330px] mt-5 items-start">
        <Card>
          <div className="flex flex-wrap items-center gap-2 p-4 border-b border-line">
            <form className="relative flex-1 min-w-[200px]" onSubmit={(e) => { e.preventDefault(); setFilters((f) => ({ ...f, q: q.trim() })); }}>
              <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
              <Input className="pl-9 h-9" placeholder="Reference, account or description" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search transactions" />
            </form>
            <Select className="w-auto h-9" value={filters.level} onChange={(e) => setFilters((f) => ({ ...f, level: e.target.value }))} aria-label="Risk level">
              <option value="">All risk levels</option><option value="HIGH,CRITICAL">High & critical</option><option value="MEDIUM">Medium</option><option value="LOW">Low</option>
            </Select>
            <Select className="w-auto h-9" value={filters.type} onChange={(e) => setFilters((f) => ({ ...f, type: e.target.value }))} aria-label="Type">
              <option value="">All types</option>{["DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT"].map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}
            </Select>
            <Segmented value={filters.flagged_only} onChange={(v) => setFilters((f) => ({ ...f, flagged_only: v }))} options={[{ value: false, label: "All" }, { value: true, label: "Flagged" }]} />
          </div>
          {state.loading && !state.items.length ? <Skeleton className="h-96 m-4" /> : !state.items.length ? <EmptyState icon={Activity} title="No transactions match" message="Try widening the filters." /> : (
            <ol className="relative">
              {state.items.map((t) => {
                const lvl = t.risk?.level || "LOW";
                return (
                  <li key={t.id} className={cx("grid grid-cols-[auto_1fr_auto] gap-3 px-4 py-3 border-b border-line/70 cursor-pointer hover:bg-canvas/70 transition-colors", fresh.has(t.id) && "bg-brand-50 animate-slide-up")}
                    onClick={() => nav(`/compliance/transactions/${t.id}`)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && nav(`/compliance/transactions/${t.id}`)}>
                    <span className="flex flex-col items-center pt-1"><span className={cx("h-2.5 w-2.5 rounded-full", LEVEL_BAR[lvl])} /><span className="w-px flex-1 bg-line mt-1" /></span>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-[13.5px]">{titleCase(t.type)}</span>
                        <span className="text-[12px] text-muted num">{t.reference}</span>
                        {t.is_flagged && <Badge tone="risk"><Siren size={11} />Flagged</Badge>}
                        {t.status !== "COMPLETED" && <StatusBadge status={t.status} />}
                      </div>
                      <p className="text-[12.5px] text-muted truncate">{t.customer_name || "—"} · {t.account_number}{t.counterparty_account_number ? ` → ${t.counterparty_account_number}` : t.payee?.name ? ` → ${t.payee.name}` : ""} · {t.channel} · {t.location_country}</p>
                      {t.risk?.triggered_rules?.length > 0 && <p className="text-[12px] mt-0.5">{t.risk.triggered_rules.map((r) => r.name).join(" · ")}</p>}
                    </div>
                    <div className="text-right">
                      <p className="num font-semibold text-[13.5px]">{money(t.amount, 0)}</p>
                      <div className="mt-0.5"><RiskBadge level={lvl} score={t.risk?.score} /></div>
                      <p className="text-[11px] text-muted mt-0.5">{dateTime(t.created_at)}</p>
                    </div>
                  </li>
                );
              })}
            </ol>
          )}
        </Card>
        <div className="space-y-5">
          <StreamPanel windows={windows} signals={signals} status={live ? streamStatus : "offline"} onReview={review} />
          <Card>
            <CardHeader title="Alert notifications" subtitle="Most recent AML alerts" action={<Link to="/compliance/alerts" className="link text-[13px]">All</Link>} />
            <ul className="divide-y divide-line border-t border-line">
              {(m?.recent_alerts || []).map((a) => (
                <li key={a.id}><Link to={`/compliance/alerts/${a.id}`} className="flex items-start gap-3 px-5 py-3 hover:bg-canvas/60">
                  <Siren size={16} className={cx("mt-0.5 shrink-0", a.severity === "HIGH" || a.severity === "CRITICAL" ? "text-risk-600" : "text-warn-700")} />
                  <div className="min-w-0 flex-1"><p className="text-[13px] font-semibold num">{a.alert_number} <span className="font-normal text-muted">· {a.customer_name}</span></p>
                    <p className="text-[12px] text-muted">{titleCase(a.transaction_type)} {money(a.amount, 0)} · {timeAgo(a.created_at)}</p></div>
                  <RiskBadge level={a.severity} score={a.risk_score} />
                </Link></li>
              ))}
              {!m?.recent_alerts?.length && <li className="px-5 py-4 text-[13px] text-muted">No alerts yet.</li>}
            </ul>
          </Card>
          <Card className="p-5 text-[12.5px] text-muted space-y-2">
            <p className="font-semibold text-ink text-[13px]">How classification works</p>
            <p>Each transaction gets a 0–100 risk score from seven components (amount, velocity, geography, customer, behaviour, rules, ML) before it posts.</p>
            <p>Low 0–30 · Medium 31–55 · High 56–75 · Critical 76–100. High-scoring transactions can be held for review.</p>
          </Card>
        </div>
      </div>
    </>
  );
}
