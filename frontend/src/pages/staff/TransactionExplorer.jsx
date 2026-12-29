import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Download, Flag, Search } from "lucide-react";
import { TXN_STATUSES, TXN_TYPES } from "../../components/banking";
import { SEVERITIES } from "../../components/aml";
import { Button, Card, DataTable, ErrorState, Input, PageHeader, Pagination, RiskBadge, Select, Skeleton, StatusBadge, SyntheticTag } from "../../components/ui";
import { Txns } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { dateTime, money, number, titleCase } from "../../utils/format";

const PAGE = 25;
export default function TransactionExplorer() {
  const nav = useNavigate();
  const toast = useToast();
  const [sp, setSp] = useSearchParams();
  const f = Object.fromEntries(sp.entries());
  const [q, setQ] = useState(f.q || "");
  const [range, setRange] = useState({ min: f.min_amount || "", max: f.max_amount || "" });
  const params = useMemo(() => ({ ...f, page: Number(f.page || 1), page_size: PAGE }), [sp]); // eslint-disable-line
  const { data, loading, error, reload } = useAsync(() => Txns.list(params), [params]);
  const set = (k, v) => { const n = new URLSearchParams(sp); v ? n.set(k, v) : n.delete(k); if (k !== "page") n.delete("page"); setSp(n); };
  const submit = (e) => {
    e.preventDefault();
    const n = new URLSearchParams(sp);
    [["q", q.trim()], ["min_amount", range.min], ["max_amount", range.max]].forEach(([k, v]) => (v ? n.set(k, v) : n.delete(k)));
    n.delete("page"); setSp(n);
  };
  const exportCsv = async () => { try { await Txns.exportCsv({ q: f.q, type: f.type, status: f.status, risk_level: f.risk_level, flagged: f.flagged, date_from: f.date_from, date_to: f.date_to }); } catch (e) { toast.error(apiError(e).message); } };
  const columns = [
    { key: "created_at", label: "Date", sortable: false, render: (t) => <span className="text-[12.5px] whitespace-nowrap">{dateTime(t.created_at)}</span> },
    { key: "reference", label: "Reference", render: (t) => <span className="num text-[12.5px]">{t.reference}</span> },
    { key: "account_number", label: "Account", render: (t) => <span className="num text-[12.5px]">{t.account_number}</span> },
    { key: "type", label: "Type", render: (t) => titleCase(t.type) },
    { key: "cp", label: "Counterparty", render: (t) => <span className="text-[12.5px]">{t.counterparty_account_number || t.payee?.name || "—"}</span> },
    { key: "location_country", label: "Ctry" },
    { key: "amount", label: "Amount", align: "right", render: (t) => money(t.amount) },
    { key: "risk", label: "Risk", render: (t) => t.risk ? <span className="inline-flex items-center gap-1"><RiskBadge level={t.risk.level} score={t.risk.score} />{t.is_flagged && <Flag size={13} className="text-risk-600" aria-label="Flagged" />}</span> : <span className="text-muted text-[12px]">Not scored</span> },
    { key: "status", label: "Status", render: (t) => <StatusBadge status={t.status} /> },
  ];
  return (
    <>
      <PageHeader eyebrow="Monitoring" title="Transaction explorer" subtitle={data ? `${number(data.total)} transactions match your filters` : "Search every transaction screened by the AML engine."}
        actions={<><SyntheticTag /><Button variant="secondary" icon={Download} onClick={exportCsv}>Export CSV</Button></>} />
      <Card>
        <form className="flex flex-wrap gap-2 p-4 border-b border-line" onSubmit={submit}>
          <div className="relative flex-1 min-w-[220px]"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <Input className="pl-9" placeholder="Reference, account, payee or note" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search" /></div>
          <Select className="w-auto" value={f.type || ""} onChange={(e) => set("type", e.target.value)} aria-label="Type"><option value="">All types</option>{TXN_TYPES.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}</Select>
          <Select className="w-auto" value={f.status || ""} onChange={(e) => set("status", e.target.value)} aria-label="Status"><option value="">All statuses</option>{TXN_STATUSES.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}</Select>
          <Select className="w-auto" value={f.risk_level || ""} onChange={(e) => set("risk_level", e.target.value)} aria-label="Risk level"><option value="">Any risk</option>{SEVERITIES.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}</Select>
          <Select className="w-auto" value={f.flagged || ""} onChange={(e) => set("flagged", e.target.value)} aria-label="Flagged"><option value="">Flagged or not</option><option value="true">Flagged only</option><option value="false">Not flagged</option></Select>
          <Input className="w-28" type="number" min="0" placeholder="Min ₹" value={range.min} onChange={(e) => setRange({ ...range, min: e.target.value })} aria-label="Minimum amount" />
          <Input className="w-28" type="number" min="0" placeholder="Max ₹" value={range.max} onChange={(e) => setRange({ ...range, max: e.target.value })} aria-label="Maximum amount" />
          <Input type="date" className="w-auto" value={f.date_from?.slice(0, 10) || ""} onChange={(e) => set("date_from", e.target.value)} aria-label="From" />
          <Input type="date" className="w-auto" value={f.date_to?.slice(0, 10) || ""} onChange={(e) => set("date_to", e.target.value ? `${e.target.value}T23:59:59` : "")} aria-label="To" />
          <Select className="w-auto" value={f.sort || "newest"} onChange={(e) => set("sort", e.target.value)} aria-label="Sort"><option value="newest">Newest</option><option value="oldest">Oldest</option><option value="amount_desc">Largest</option><option value="amount_asc">Smallest</option><option value="risk_desc">Highest risk</option></Select>
          <Button type="submit" variant="secondary">Apply</Button>
          {sp.toString() && <Button type="button" variant="ghost" onClick={() => { setQ(""); setRange({ min: "", max: "" }); setSp({}); }}>Clear</Button>}
        </form>
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading && !data ? <Skeleton className="h-96 m-4" /> : (
          <>
            <DataTable dense columns={columns} rows={data.items} onRowClick={(t) => nav(`/compliance/transactions/${t.id}`)} />
            <Pagination page={data.page} pages={data.pages} total={data.total} pageSize={PAGE} onChange={(p) => set("page", String(p))} />
          </>
        )}
      </Card>
    </>
  );
}
