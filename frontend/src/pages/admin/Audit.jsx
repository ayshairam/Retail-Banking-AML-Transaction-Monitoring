import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Button, Card, DataTable, ErrorState, Input, PageHeader, Pagination, Select, Skeleton } from "../../components/ui";
import { Admin } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { dateTime, titleCase } from "../../utils/format";

const PAGE = 25;
export default function Audit() {
  const [sp, setSp] = useSearchParams();
  const f = Object.fromEntries(sp.entries());
  const [actor, setActor] = useState(f.actor || "");
  const params = useMemo(() => ({ ...f, page: Number(f.page || 1), page_size: PAGE }), [sp]); // eslint-disable-line
  const { data, loading, error, reload } = useAsync(() => Admin.audit(params), [params]);
  const set = (k, v) => { const n = new URLSearchParams(sp); v ? n.set(k, v) : n.delete(k); if (k !== "page") n.delete("page"); setSp(n); };
  return (
    <>
      <PageHeader eyebrow="Administration" title="Audit trail" subtitle="Append-only record of every security, banking, AML, AI and data action. Entries cannot be edited or deleted from the application." />
      <Card>
        <form className="flex flex-wrap gap-2 p-4 border-b border-line" onSubmit={(e) => { e.preventDefault(); set("actor", actor.trim()); }}>
          <Select className="w-auto" value={f.action || ""} onChange={(e) => set("action", e.target.value)} aria-label="Action"><option value="">All actions</option>{(data?.actions || []).map((a) => <option key={a} value={a}>{titleCase(a)}</option>)}</Select>
          <Select className="w-auto" value={f.entity_type || ""} onChange={(e) => set("entity_type", e.target.value)} aria-label="Entity">
            <option value="">All entities</option>{["user", "customer", "account", "transaction", "alert", "aml_rule", "location_risk", "settings", "etl_run", "ai_report", "ml_model"].map((x) => <option key={x} value={x}>{titleCase(x)}</option>)}</Select>
          <Input className="w-56" placeholder="Actor email" value={actor} onChange={(e) => setActor(e.target.value)} aria-label="Actor email" />
          <Input type="date" className="w-auto" value={f.date_from?.slice(0, 10) || ""} onChange={(e) => set("date_from", e.target.value)} aria-label="From" />
          <Input type="date" className="w-auto" value={f.date_to?.slice(0, 10) || ""} onChange={(e) => set("date_to", e.target.value ? `${e.target.value}T23:59:59` : "")} aria-label="To" />
          <Button type="submit" variant="secondary">Filter</Button>
          {sp.toString() && <Button type="button" variant="ghost" onClick={() => { setActor(""); setSp({}); }}>Clear</Button>}
        </form>
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading && !data ? <Skeleton className="h-96 m-4" /> : (
          <>
            <DataTable dense rows={data.items} columns={[
              { key: "created_at", label: "When", render: (l) => <span className="text-[12.5px] whitespace-nowrap">{dateTime(l.created_at)}</span> },
              { key: "action", label: "Action", render: (l) => <span className="font-medium text-[12.5px]">{titleCase(l.action)}</span> },
              { key: "actor", label: "Actor", render: (l) => <div className="text-[12.5px]"><p>{l.actor_email || "system"}</p><p className="text-muted">{titleCase(l.actor_role)}</p></div> },
              { key: "entity", label: "Entity", render: (l) => <span className="text-[12px]">{titleCase(l.entity_type)} <span className="num text-muted">{l.entity_id?.slice(-6)}</span></span> },
              { key: "details", label: "Details", render: (l) => <code className="text-[11.5px] text-ink/80 line-clamp-2 max-w-[420px] block break-all">{l.details ? JSON.stringify(l.details) : "—"}</code> },
              { key: "ip", label: "IP", render: (l) => <span className="num text-[12px]">{l.ip || "—"}</span> },
            ]} />
            <Pagination page={data.page} pages={data.pages} total={data.total} pageSize={PAGE} onChange={(p) => set("page", String(p))} />
          </>
        )}
      </Card>
    </>
  );
}
