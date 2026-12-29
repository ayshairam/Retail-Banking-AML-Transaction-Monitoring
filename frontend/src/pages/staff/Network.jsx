import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import ForceGraph2D from "react-force-graph-2d";
import { Building2, CircleDot, Crosshair, Info, Receipt, Search, Share2, Siren, User, Wallet } from "lucide-react";
import {
  Badge, Button, Card, CardHeader, EmptyState, ErrorState, Input, KV, PageHeader, RiskBadge, Segmented, Skeleton, StatusBadge, SyntheticTag, cx,
} from "../../components/ui";
import { Customers, Intel } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { compactMoney, dateTime, money, number, titleCase } from "../../utils/format";

const RISK_COLOR = { LOW: "#34C38F", MEDIUM: "#F2AE40", HIGH: "#FF7A45", CRITICAL: "#F0524F" };
const TYPE_COLOR = { account: "#7FA6CF", payee: "#B7A3E8", alert: "#F0524F" };
const LEGEND = [
  ["Customer (colour = risk level)", "#34C38F", User], ["Account", "#7FA6CF", Wallet], ["Payee / biller", "#B7A3E8", Receipt], ["AML alert", "#F0524F", Siren],
];

function useSize(ref) {
  const [size, setSize] = useState({ width: 800, height: 560 });
  useEffect(() => {
    if (!ref.current) return undefined;
    const ro = new ResizeObserver(([e]) => setSize({ width: Math.max(280, e.contentRect.width), height: Math.max(420, Math.min(680, window.innerHeight - 260)) }));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, [ref]);
  return size;
}

function NodeDetail({ node, graph }) {
  if (!node) return <p className="text-[13px] text-muted">Select a node in the graph to inspect it. Drag nodes to rearrange, scroll to zoom.</p>;
  const links = graph.edges.filter((e) => e.source === node.id || e.target === node.id || e.source?.id === node.id || e.target?.id === node.id);
  const transfers = links.filter((e) => e.type === "transfer" || e.type === "payment");
  return (
    <div className="space-y-3 animate-fade-in">
      <div className="flex items-center gap-2 flex-wrap">
        <Badge tone="charcoal">{titleCase(node.type)}</Badge>
        {node.type === "customer" && <RiskBadge level={node.risk_level} />}
        {node.type === "alert" && <><RiskBadge level={node.severity} score={node.risk_score} /><StatusBadge status={node.status} /></>}
        {node.focus && <Badge tone="brand">Focus</Badge>}
      </div>
      <p className="font-display font-bold text-[17px]">{node.label}</p>
      {node.type === "customer" && <KV cols={1} items={[["Customer no.", node.customer_number], ["Open alerts", node.open_alerts], ["PEP", node.pep ? "Yes" : "No"], ["Hops from focus", node.hop]]} />}
      {node.type === "account" && <KV cols={1} items={[["Account", <span className="num">{node.account_number}</span>], ["Type", titleCase(node.account_type)], ["Status", <StatusBadge status={node.status} />], ["Balance", money(node.balance, 0)]]} />}
      {node.type === "payee" && <KV cols={1} items={[["Category", titleCase(node.category)]]} />}
      {node.type === "alert" && <KV cols={1} items={[["Amount", money(node.amount, 0)], ["Rules", node.rules.join(", ") || "—"], ["Raised", dateTime(node.created_at)]]} />}
      {transfers.length > 0 && (
        <div>
          <p className="text-[12px] font-semibold text-muted uppercase tracking-wide mb-1.5">Money flows ({transfers.length})</p>
          <ul className="space-y-1.5 max-h-48 overflow-y-auto">
            {transfers.map((e) => (
              <li key={e.id} className={cx("rounded-lg border px-2.5 py-1.5 text-[12px]", e.suspicious ? "border-risk/30 bg-risk-50" : "border-line")}>
                <span className="font-semibold">{e.count} {e.type}{e.count === 1 ? "" : "s"}</span> · <span className="num">{money(e.total, 0)}</span>
                {e.flagged > 0 && <span className="text-risk-600"> · {e.flagged} flagged</span>} · max risk {e.max_risk}
                {e.references?.length > 0 && <span className="block text-muted num truncate">{e.references.join(", ")}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="flex flex-wrap gap-2 pt-1">
        {node.type === "customer" && <Link to={`/compliance/customers/${node.customer_id}/risk`}><Button size="sm" variant="secondary">Customer 360</Button></Link>}
        {node.type === "account" && <Link to={`/compliance/accounts/${node.account_id}`}><Button size="sm" variant="secondary">Open account</Button></Link>}
        {node.type === "alert" && <Link to={`/compliance/alerts/${node.alert_id}`}><Button size="sm" variant="accent">Investigate alert</Button></Link>}
      </div>
    </div>
  );
}

export default function Network() {
  const [params, setParams] = useSearchParams();
  const customerId = params.get("customer");
  const [depth, setDepth] = useState(1);
  const [days, setDays] = useState(180);
  const [q, setQ] = useState("");
  const [results, setResults] = useState(null);
  const [selected, setSelected] = useState(null);
  const [suspiciousOnly, setSuspiciousOnly] = useState(false);
  const wrap = useRef(null);
  const fg = useRef(null);
  const size = useSize(wrap);
  const candidates = useAsync(() => Intel.networkCandidates(), []);
  const graph = useAsync(() => (customerId ? Intel.network(customerId, { depth, days }) : Promise.resolve(null)), [customerId, depth, days]);

  useEffect(() => { setSelected(null); }, [customerId, depth, days]);

  const data = useMemo(() => {
    const g = graph.data;
    if (!g) return { nodes: [], links: [] };
    let edges = g.edges;
    if (suspiciousOnly) {
      const susp = edges.filter((e) => e.suspicious || e.type === "alert");
      const keep = new Set([g.focus]);
      susp.forEach((e) => { keep.add(e.source); keep.add(e.target); });
      const owns = edges.filter((e) => e.type === "owns" && keep.has(e.target));
      owns.forEach((e) => keep.add(e.source));
      edges = [...susp, ...owns];
      return { nodes: g.nodes.filter((n) => keep.has(n.id)).map((n) => ({ ...n })), links: edges.map((e) => ({ ...e })) };
    }
    return { nodes: g.nodes.map((n) => ({ ...n })), links: edges.map((e) => ({ ...e })) };
  }, [graph.data, suspiciousOnly]);

  useEffect(() => {
    if (fg.current && data.nodes.length) {
      fg.current.d3Force("charge")?.strength(-160);
      fg.current.d3Force("link")?.distance((l) => (l.type === "owns" ? 30 : l.type === "alert" ? 26 : 70));
      setTimeout(() => fg.current?.zoomToFit(500, 50), 900);
    }
  }, [data]);

  const search = async (e) => {
    e.preventDefault();
    if (q.trim().length < 2) return;
    setResults(await Customers.search({ q: q.trim(), page_size: 8 }));
  };
  const choose = (id) => { setParams({ customer: id }); setResults(null); setQ(""); };

  const maxTotal = Math.max(1, ...(graph.data?.edges || []).filter((e) => e.type === "transfer").map((e) => e.total));
  const s = graph.data?.summary;

  return (
    <>
      <PageHeader eyebrow="Transaction network intelligence" title="Network intelligence"
        subtitle="An interactive graph of real relationships in the database: account ownership, posted transfers, bill payments, saved payees and AML alerts."
        actions={<>{graph.data?.is_synthetic && <SyntheticTag />}</>} />

      <div className="grid gap-5 xl:grid-cols-[300px_1fr_320px] items-start">
        <div className="space-y-5">
          <Card className="p-4">
            <form onSubmit={search} className="relative">
              <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
              <Input className="pl-9" placeholder="Search customer, email or account" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search customer" />
            </form>
            {results && (
              <ul className="mt-2 divide-y divide-line">
                {results.items.map((c) => <li key={c.id}><button onClick={() => choose(c.id)} className="w-full text-left py-2 text-[13px] hover:text-ink flex items-center justify-between gap-2"><span className="truncate">{c.full_name}<span className="block text-[11.5px] text-muted">{c.customer_number}</span></span><RiskBadge level={c.risk_level} /></button></li>)}
                {!results.items.length && <li className="py-2 text-[13px] text-muted">No matches.</li>}
              </ul>
            )}
          </Card>
          <Card>
            <CardHeader title="Start from a high-risk customer" subtitle="Most open alerts first" />
            <ul className="divide-y divide-line border-t border-line">
              {candidates.loading ? <Skeleton className="h-40 m-4" /> : (candidates.data || []).map((c) => (
                <li key={c.customer_id}><button onClick={() => choose(c.customer_id)} className={cx("w-full text-left px-5 py-2.5 hover:bg-canvas/70 flex items-center justify-between gap-2", c.customer_id === customerId && "bg-brand-50")}>
                  <span className="min-w-0"><span className="block text-[13px] font-medium truncate">{c.name}</span><span className="block text-[11.5px] text-muted">{c.open_alerts} open · max score {c.max_score}</span></span>
                  <Crosshair size={14} className="text-muted shrink-0" />
                </button></li>
              ))}
              {!candidates.loading && !candidates.data?.length && <li className="px-5 py-3 text-[13px] text-muted">No customers with open alerts.</li>}
            </ul>
          </Card>
          <Card className="p-4 space-y-2">
            <p className="text-[12px] font-semibold uppercase tracking-wide text-muted">Legend</p>
            {LEGEND.map(([l, c, I]) => <p key={l} className="flex items-center gap-2 text-[12.5px]"><span className="h-3 w-3 rounded-full" style={{ background: c }} /><I size={13} className="text-muted" />{l}</p>)}
            <p className="flex items-center gap-2 text-[12.5px]"><span className="h-0.5 w-5 bg-risk" />Suspicious link (flagged or risk ≥ 60)</p>
            <p className="flex items-center gap-2 text-[12.5px]"><span className="h-0.5 w-5 bg-[#4A4D53]" />Transfer (width = volume)</p>
          </Card>
        </div>

        <Card className="overflow-hidden">
          <div className="flex flex-wrap items-center gap-2 px-4 py-3 border-b border-line">
            <Share2 size={16} className="text-muted" />
            <span className="text-[13px] font-semibold mr-auto">{s ? `${s.customers} customers · ${s.accounts} accounts · ${s.payees} payees · ${s.alerts} alerts` : "No customer selected"}</span>
            <Segmented value={depth} onChange={setDepth} options={[{ value: 1, label: "1 hop" }, { value: 2, label: "2 hops" }]} />
            <Segmented value={days} onChange={setDays} options={[{ value: 90, label: "90d" }, { value: 180, label: "180d" }, { value: 365, label: "1y" }]} />
            <Segmented value={suspiciousOnly} onChange={setSuspiciousOnly} options={[{ value: false, label: "All links" }, { value: true, label: "Suspicious" }]} />
          </div>
          <div ref={wrap} className="relative bg-[radial-gradient(circle_at_center,#17191D,#08090A)]" style={{ height: size.height }}>
            {!customerId ? <EmptyState icon={Share2} title="Pick a customer to map their network" message="Choose from the list or search. The graph shows who they transact with and where alerts sit." className="pt-24" />
              : graph.error ? <ErrorState error={graph.error} onRetry={graph.reload} className="m-4" />
              : graph.loading ? <Skeleton className="absolute inset-4" />
              : (
                <ForceGraph2D ref={fg} graphData={data} width={size.width} height={size.height} nodeId="id" linkSource="source" linkTarget="target"
                  cooldownTicks={120} backgroundColor="rgba(0,0,0,0)"
                  nodeLabel={(n) => `${titleCase(n.type)}: ${n.label}`}
                  linkLabel={(l) => (l.type === "transfer" || l.type === "payment" ? `${l.count} ${l.type}(s) · ${money(l.total, 0)}${l.flagged ? ` · ${l.flagged} flagged` : ""}` : titleCase(l.type))}
                  linkColor={(l) => (l.suspicious ? "#F0524F" : l.type === "owns" ? "#7FA6CF" : l.type === "alert" ? "rgba(217,63,63,.45)" : l.type === "beneficiary" ? "#D6B36A" : "#4A4D53")}
                  linkWidth={(l) => (l.type === "transfer" ? 1 + 5 * Math.sqrt(l.total / maxTotal) : l.type === "owns" ? 1.5 : 1)}
                  linkLineDash={(l) => (l.type === "beneficiary" || l.type === "alert" ? [3, 3] : null)}
                  linkDirectionalArrowLength={(l) => (l.type === "transfer" || l.type === "payment" ? 4 : 0)} linkDirectionalArrowRelPos={0.9}
                  linkDirectionalParticles={(l) => (l.suspicious ? 3 : 0)} linkDirectionalParticleWidth={2.5} linkDirectionalParticleColor={() => "#F0524F"}
                  onNodeClick={(n) => { setSelected(n); fg.current?.centerAt(n.x, n.y, 600); }}
                  onBackgroundClick={() => setSelected(null)}
                  nodeCanvasObject={(n, ctx, scale) => {
                    const r = n.type === "customer" ? (n.focus ? 9 : 7) : n.type === "alert" ? 4.5 : 5;
                    const color = n.type === "customer" ? RISK_COLOR[n.risk_level] || "#34C38F" : TYPE_COLOR[n.type];
                    if (selected?.id === n.id || n.focus) { ctx.beginPath(); ctx.arc(n.x, n.y, r + 4, 0, 2 * Math.PI); ctx.fillStyle = n.focus ? "rgba(255,204,0,.45)" : "rgba(43,43,48,.18)"; ctx.fill(); }
                    ctx.beginPath();
                    if (n.type === "account") ctx.rect(n.x - r, n.y - r, r * 2, r * 2);
                    else if (n.type === "alert") { ctx.moveTo(n.x, n.y - r - 1); ctx.lineTo(n.x + r + 1, n.y + r); ctx.lineTo(n.x - r - 1, n.y + r); ctx.closePath(); }
                    else ctx.arc(n.x, n.y, r, 0, 2 * Math.PI);
                    ctx.fillStyle = color; ctx.fill();
                    ctx.lineWidth = 1.5 / scale; ctx.strokeStyle = "#fff"; ctx.stroke();
                    if (n.type === "customer" && n.open_alerts > 0) { ctx.beginPath(); ctx.arc(n.x + r, n.y - r, 3, 0, 2 * Math.PI); ctx.fillStyle = "#F0524F"; ctx.fill(); }
                    if (scale > 1.4 || n.type === "customer") {
                      const fs = Math.max(10 / scale, 2.5);
                      ctx.font = `${n.type === "customer" ? 600 : 500} ${fs}px Inter, sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "top";
                      ctx.fillStyle = "#E8E6E0"; ctx.fillText(n.label, n.x, n.y + r + 2);
                    }
                  }}
                  nodePointerAreaPaint={(n, color, ctx) => { ctx.fillStyle = color; ctx.beginPath(); ctx.arc(n.x, n.y, 9, 0, 2 * Math.PI); ctx.fill(); }}
                />
              )}
          </div>
        </Card>

        <div className="space-y-5">
          <Card className="p-5"><h3 className="font-semibold mb-3 flex items-center gap-2"><CircleDot size={16} />Inspector</h3><NodeDetail node={selected} graph={graph.data || { edges: [] }} /></Card>
          {s && (
            <Card className="p-5">
              <h3 className="font-semibold mb-3 flex items-center gap-2"><Building2 size={16} />Network summary</h3>
              <KV cols={1} items={[["Transfer links", number(s.transfer_links)], ["Suspicious links", <span className={s.suspicious_links ? "text-risk-600 font-semibold" : ""}>{number(s.suspicious_links)}</span>],
                ["High-risk customers", number(s.high_risk_customers)], ["Transfer volume", compactMoney(s.transfer_volume)], ["Connected clusters", number(s.clusters)]]} />
              <p className="text-[11.5px] text-muted mt-3 flex gap-1.5"><Info size={13} className="shrink-0 mt-0.5" />Window: last {graph.data.window_days} days, up to 40 counterparties per customer. All relationships come from database records.</p>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
