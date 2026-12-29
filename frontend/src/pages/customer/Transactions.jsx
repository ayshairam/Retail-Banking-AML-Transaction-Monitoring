import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Search } from "lucide-react";
import { Amount, counterpartyLabel, TXN_STATUSES, TXN_TYPES } from "../../components/banking";
import { Button, Card, DataTable, ErrorState, Input, PageHeader, Pagination, Select, Skeleton, StatusBadge, SyntheticTag } from "../../components/ui";
import { Accounts, Txns } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { dateTime, titleCase } from "../../utils/format";

const PAGE = 20;
export default function Transactions() {
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const f = Object.fromEntries(sp.entries());
  const page = Number(f.page || 1);
  const [q, setQ] = useState(f.q || "");
  const accounts = useAsync(() => Accounts.list(), []);
  const params = useMemo(() => ({ ...f, page, page_size: PAGE }), [sp]); // eslint-disable-line
  const { data, loading, error, reload } = useAsync(() => Txns.list(params), [params]);
  const set = (k, v) => { const n = new URLSearchParams(sp); v ? n.set(k, v) : n.delete(k); if (k !== "page") n.delete("page"); setSp(n); };
  const clear = () => { setQ(""); setSp({}); };

  const columns = [
    { key: "created_at", label: "Date", render: (t) => <span className="whitespace-nowrap text-[13px]">{dateTime(t.created_at)}</span> },
    { key: "desc", label: "Description", render: (t) => <div className="min-w-[200px]"><p className="font-medium">{counterpartyLabel(t)}</p><p className="text-[12px] text-muted num">{t.reference}</p></div> },
    { key: "type", label: "Type", render: (t) => titleCase(t.type) },
    { key: "status", label: "Status", render: (t) => <StatusBadge status={t.status} label={t.status === "ON_HOLD" ? "Pending review" : undefined} /> },
    { key: "amount", label: "Amount", align: "right", render: (t) => <Amount t={t} /> },
  ];
  return (
    <>
      <PageHeader eyebrow="Records" title="Transaction history" subtitle={data ? `${data.total.toLocaleString("en-IN")} transactions match` : undefined}
        actions={data?.items?.some((t) => t.is_synthetic) && <SyntheticTag />} />
      <Card>
        <form className="flex flex-wrap gap-2 p-4 border-b border-line" onSubmit={(e) => { e.preventDefault(); set("q", q.trim()); }}>
          <div className="relative flex-1 min-w-[200px]"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <Input className="pl-9" placeholder="Search reference, note, payee or account" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search transactions" /></div>
          <Select className="w-auto" value={f.account_id || ""} onChange={(e) => set("account_id", e.target.value)} aria-label="Account">
            <option value="">All accounts</option>{(accounts.data || []).map((a) => <option key={a.id} value={a.id}>{a.account_number}</option>)}</Select>
          <Select className="w-auto" value={f.type || ""} onChange={(e) => set("type", e.target.value)} aria-label="Type">
            <option value="">All types</option>{TXN_TYPES.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}</Select>
          <Select className="w-auto" value={f.status || ""} onChange={(e) => set("status", e.target.value)} aria-label="Status">
            <option value="">All statuses</option>{TXN_STATUSES.map((t) => <option key={t} value={t}>{t === "ON_HOLD" ? "Pending review" : titleCase(t)}</option>)}</Select>
          <Input type="date" className="w-auto" value={f.date_from?.slice(0, 10) || ""} onChange={(e) => set("date_from", e.target.value)} aria-label="From date" />
          <Input type="date" className="w-auto" value={f.date_to?.slice(0, 10) || ""} onChange={(e) => set("date_to", e.target.value ? `${e.target.value}T23:59:59` : "")} aria-label="To date" />
          <Button type="submit" variant="secondary">Search</Button>
          {sp.toString() && <Button type="button" variant="ghost" onClick={clear}>Clear</Button>}
        </form>
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading && !data ? <Skeleton className="h-72 m-4" /> : (
          <>
            <DataTable columns={columns} rows={data.items} onRowClick={(t) => nav(`/app/transactions/${t.id}`)} />
            <Pagination page={data.page} pages={data.pages} total={data.total} pageSize={PAGE} onChange={(p) => set("page", String(p))} />
          </>
        )}
      </Card>
    </>
  );
}
