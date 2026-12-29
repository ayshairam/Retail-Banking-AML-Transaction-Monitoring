import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Search } from "lucide-react";
import { SEVERITIES } from "../../components/aml";
import { Badge, Button, Card, DataTable, ErrorState, Input, PageHeader, Pagination, RiskBadge, Select, Skeleton, StatusBadge, SyntheticTag } from "../../components/ui";
import { Customers } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { date, money, titleCase } from "../../utils/format";

const PAGE = 20;
export default function CustomerSearch() {
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const f = Object.fromEntries(sp.entries());
  const [q, setQ] = useState(f.q || "");
  const params = useMemo(() => ({ ...f, page: Number(f.page || 1), page_size: PAGE }), [sp]); // eslint-disable-line
  const { data, loading, error, reload } = useAsync(() => Customers.search(params), [params]);
  const set = (k, v) => { const n = new URLSearchParams(sp); v ? n.set(k, v) : n.delete(k); if (k !== "page") n.delete("page"); setSp(n); };
  return (
    <>
      <PageHeader eyebrow="Customer 360 risk intelligence" title="Customer search" subtitle="Find a customer by name, email, phone, customer number or account number, then open their 360 risk profile." actions={<SyntheticTag />} />
      <Card>
        <form className="flex flex-wrap gap-2 p-4 border-b border-line" onSubmit={(e) => { e.preventDefault(); set("q", q.trim()); }}>
          <div className="relative flex-1 min-w-[240px]"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <Input className="pl-9" placeholder="Name, email, phone, SBC number or account" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search customers" autoFocus /></div>
          <Select className="w-auto" value={f.risk_level || ""} onChange={(e) => set("risk_level", e.target.value)} aria-label="Risk level"><option value="">Any risk level</option>{SEVERITIES.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>
          <Select className="w-auto" value={f.kyc_status || ""} onChange={(e) => set("kyc_status", e.target.value)} aria-label="KYC"><option value="">Any KYC</option>{["VERIFIED", "PENDING", "REJECTED"].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>
          <Button type="submit" variant="secondary">Search</Button>
          {sp.toString() && <Button type="button" variant="ghost" onClick={() => { setQ(""); setSp({}); }}>Clear</Button>}
        </form>
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading && !data ? <Skeleton className="h-80 m-4" /> : (
          <>
            <DataTable rows={data.items} onRowClick={(c) => nav(`/compliance/customers/${c.id}/risk`)} columns={[
              { key: "full_name", label: "Customer", render: (c) => <div><p className="font-medium">{c.full_name}{c.pep && <Badge tone="warn" className="ml-2">PEP</Badge>}</p><p className="text-[12px] text-muted">{c.customer_number} · {c.email}</p></div> },
              { key: "city", label: "City" },
              { key: "occupation", label: "Occupation" },
              { key: "annual_income", label: "Income", align: "right", render: (c) => money(c.annual_income, 0) },
              { key: "kyc", label: "KYC", render: (c) => <StatusBadge status={c.kyc_status} /> },
              { key: "risk", label: "Risk", render: (c) => <RiskBadge level={c.risk_level} /> },
              { key: "open_alerts", label: "Open alerts", align: "right", render: (c) => c.open_alerts ? <Badge tone="risk">{c.open_alerts}</Badge> : <span className="text-muted">0</span> },
              { key: "created_at", label: "Since", render: (c) => date(c.created_at) },
            ]} />
            <Pagination page={data.page} pages={data.pages} total={data.total} pageSize={PAGE} onChange={(p) => set("page", String(p))} />
          </>
        )}
      </Card>
    </>
  );
}
