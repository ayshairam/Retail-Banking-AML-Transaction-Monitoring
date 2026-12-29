import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { FileBarChart2 } from "lucide-react";
import AIUnavailable, { AIStatusPill, isAiUnavailable } from "../../components/AIUnavailable";
import { Button, Card, CardHeader, DataTable, ErrorState, Notice, PageHeader, Pagination, Select, Skeleton, StatusBadge, Tabs } from "../../components/ui";
import { AI } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { timeAgo, titleCase } from "../../utils/format";

const KINDS = ["", "PERIOD_REPORT", "INVESTIGATION_REPORT", "RFI_LETTER"];
export default function AIReports() {
  const nav = useNavigate();
  const toast = useToast();
  const status = useAsync(() => AI.status(), []);
  const [kind, setKind] = useState("");
  const [review, setReview] = useState("");
  const [page, setPage] = useState(1);
  const { data, loading, error, reload } = useAsync(() => AI.reports({ kind: kind || undefined, review_status: review || undefined, page, page_size: 15 }), [kind, review, page]);
  const [days, setDays] = useState(30);
  const [gen, setGen] = useState(null);
  const generate = async () => {
    setGen({ loading: true });
    try { const r = await AI.periodReport(days); toast.success("Report generated. Review it before sharing."); nav(`/compliance/reports/${r.id}`); }
    catch (e) { setGen({ error: apiError(e) }); }
  };
  return (
    <>
      <PageHeader eyebrow="Generative AI" title="AI reports" subtitle="LLM-drafted compliance reports, investigation summaries and customer letters. Every draft needs human review." actions={<AIStatusPill status={status.data} />} />
      <Card className="p-5 mb-5">
        <div className="flex flex-col md:flex-row md:items-center gap-4">
          <div className="flex-1"><h3 className="font-semibold flex items-center gap-2"><FileBarChart2 size={17} />Generate a compliance period report</h3>
            <p className="text-[13px] text-muted">Executive summary, key findings, trends, statistics and recommendations, computed from MongoDB and written by the local LLM.</p></div>
          <div className="flex gap-2">
            <Select className="w-auto" value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="Period">{[7, 30, 90, 180].map((d) => <option key={d} value={d}>Last {d} days</option>)}</Select>
            <Button loading={gen?.loading} onClick={generate}>Generate</Button>
          </div>
        </div>
        {gen?.error && (isAiUnavailable(gen.error) ? <AIUnavailable error={gen.error} className="mt-4" /> : <ErrorState error={gen.error} className="mt-4" />)}
      </Card>
      <Card>
        <CardHeader title="Saved drafts" subtitle="Investigation reports and RFI letters are created from an alert's page." />
        <div className="flex flex-wrap items-center gap-2 px-3">
          <Tabs className="flex-1" value={kind} onChange={(v) => { setKind(v); setPage(1); }} tabs={KINDS.map((k) => ({ value: k, label: k ? titleCase(k) : "All" }))} />
          <Select className="w-auto my-2" value={review} onChange={(e) => { setReview(e.target.value); setPage(1); }} aria-label="Review status"><option value="">Any review status</option>{["DRAFT", "PENDING_REVIEW", "CHANGES_REQUESTED", "APPROVED", "REJECTED"].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>
        </div>
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading && !data ? <Skeleton className="h-60 m-4" /> : (
          <>
            <DataTable rows={data.items} onRowClick={(r) => nav(`/compliance/reports/${r.id}`)} empty={<Notice className="m-4">No AI reports yet. They appear here once the language model is available and a report is generated.</Notice>} columns={[
              { key: "title", label: "Title", render: (r) => <span className="font-medium">{r.title}</span> },
              { key: "kind", label: "Type", render: (r) => titleCase(r.kind) },
              { key: "model", label: "Model" },
              { key: "created_by", label: "Created by" },
              { key: "created_at", label: "Created", render: (r) => timeAgo(r.created_at) },
              { key: "review_status", label: "Review", render: (r) => <StatusBadge status={r.review_status} /> },
            ]} />
            <Pagination page={data.page} pages={data.pages} total={data.total} pageSize={15} onChange={setPage} />
          </>
        )}
      </Card>
    </>
  );
}
