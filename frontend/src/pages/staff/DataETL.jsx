import { useEffect, useRef, useState } from "react";
import { Database, Download, FileUp, Flame, HardDrive, RefreshCcw } from "lucide-react";
import { Bars, TrendArea } from "../../components/charts";
import { Badge, Button, Card, CardHeader, DataTable, ErrorState, KV, Modal, Notice, PageHeader, Pagination, Select, Skeleton, Stat, StatusBadge, SyntheticTag, Tabs } from "../../components/ui";
import { Data } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { compactMoney, dateTime, money, number, timeAgo, titleCase } from "../../utils/format";

function RunDetail({ id, onClose }) {
  const toast = useToast();
  const { data: r, loading, error } = useAsync(() => Data.run(id), [id]);
  const dl = async (kind) => { try { await Data.runFile(id, kind); } catch (e) { toast.error(apiError(e).message); } };
  return (
    <Modal open onClose={onClose} title="ETL run details" size="xl">
      {error ? <ErrorState error={error} /> : loading ? <Skeleton className="h-60" /> : (
        <div className="space-y-5">
          <KV cols={3} items={[["File", r.filename], ["Source", titleCase(r.source)], ["Status", <StatusBadge status={r.status} />], ["Started", dateTime(r.started_at)], ["By", r.started_by],
            ["Duration", r.duration_ms != null ? `${number(r.duration_ms)} ms` : "—"], ["Storage", r.storage_backend || r.files?.raw?.backend || "—"], r.error && ["Error", <span className="text-risk-600">{r.error}</span>]]} />
          {r.steps && <div><p className="font-semibold text-[13.5px] mb-2">Pipeline steps</p><ol className="grid sm:grid-cols-4 gap-2">{r.steps.map((s) => <li key={s.step} className="rounded-lg border border-line p-3 text-[12.5px]"><p className="font-semibold">{titleCase(s.step)}</p><p className="text-muted num">{s.ms} ms{s.rows != null ? ` · ${number(s.rows)} rows` : ""}{s.upserted != null ? ` · ${s.upserted} new, ${s.modified} updated` : ""}{s.backend ? ` · ${s.backend}` : ""}</p></li>)}</ol></div>}
          {r.stats && (
            <div className="grid md:grid-cols-2 gap-5">
              <div><p className="font-semibold text-[13.5px] mb-2">Transform summary</p>
                <KV items={[["Rows extracted", number(r.stats.rows_extracted)], ["Valid rows", number(r.stats.rows_valid)], ["Rejected", number(r.stats.rows_rejected)], ["Duplicates removed", number((r.stats.exact_duplicates_removed || 0) + (r.stats.duplicate_ids_removed || 0))],
                  ["Amounts reformatted", number(r.stats.amounts_reformatted)], ["Columns renamed", Object.keys(r.stats.columns_renamed || {}).length ? Object.entries(r.stats.columns_renamed).map(([a, b]) => `${a}→${b}`).join(", ") : "none"],
                  ["Nulls imputed", Object.entries(r.stats.nulls_imputed || {}).map(([k, v]) => `${k}: ${v}`).join(", ") || "none"], ["Volume", money(r.stats.total_volume, 0)], ["Date range", (r.stats.date_range || []).join(" → ")]]} /></div>
              <div><p className="font-semibold text-[13.5px] mb-2">Screening flags (batch rules)</p>
                <ul className="space-y-1.5 text-[13px]">{Object.entries(r.stats.flags || {}).map(([k, v]) => <li key={k} className="flex justify-between"><span>{titleCase(k)}</span><Badge tone={v ? "warn" : "neutral"}>{number(v)}</Badge></li>)}</ul>
                {r.stats.rejection_reasons && Object.keys(r.stats.rejection_reasons).length > 0 && <><p className="font-semibold text-[13.5px] mt-4 mb-2">Rejection reasons</p><ul className="space-y-1 text-[13px]">{Object.entries(r.stats.rejection_reasons).map(([k, v]) => <li key={k} className="flex justify-between"><span>{k}</span><span className="num">{v}</span></li>)}</ul></>}
              </div>
            </div>
          )}
          {r.status === "FAILED" && r.error && <Notice tone="risk" title="Why the job failed">{r.error}</Notice>}
          {r.daily_preview?.length > 0 && <div><p className="font-semibold text-[13.5px] mb-2">Daily aggregate written by Spark</p><TrendArea data={r.daily_preview} x="date" series={[{ key: "transactions", name: "Transactions" }, { key: "flagged", name: "Flagged" }]} height={200} /></div>}
          {r.status === "FAILED" && r.log_tail && <div><p className="font-semibold text-[13.5px] mb-2 text-risk-600">Job log (last 4,000 characters)</p><pre className="rounded-lg bg-canvas p-3 text-[11px] whitespace-pre-wrap max-h-72 overflow-auto">{r.log_tail}</pre></div>}
          {r.spark_report && <div><p className="font-semibold text-[13.5px] mb-2">PySpark report</p><pre className="rounded-lg bg-canvas p-3 text-[11.5px] whitespace-pre-wrap max-h-72 overflow-auto">{JSON.stringify(r.spark_report, null, 2)}</pre></div>}
          {r.files && <div className="flex flex-wrap gap-2">{Object.entries(r.files).map(([k, f]) => <Button key={k} size="sm" variant="secondary" icon={Download} onClick={() => dl(k)}>{titleCase(k)} ({(f.size / 1024).toFixed(1)} KB)</Button>)}</div>}
          {r.files && <p className="text-[12px] text-muted break-all">Stored at {r.files.raw?.uri}</p>}
          {r.rejected_preview?.length > 0 && <div><p className="font-semibold text-[13.5px] mb-2">Rejected rows (first {r.rejected_preview.length})</p>
            <DataTable dense rowKey="txn_id" rows={r.rejected_preview} columns={Object.keys(r.rejected_preview[0]).slice(0, 8).concat("rejection_reason").filter((v, i, a) => a.indexOf(v) === i).map((k) => ({ key: k, label: k, render: (row) => <span className={k === "rejection_reason" ? "text-risk-600" : ""}>{row[k] || "—"}</span> }))} /></div>}
          {r.sample_records?.length > 0 && <div><p className="font-semibold text-[13.5px] mb-2">Loaded records (sample, flagged first)</p>
            <DataTable dense rows={r.sample_records} columns={[{ key: "txn_id", label: "Txn ID" }, { key: "timestamp", label: "Time", render: (x) => dateTime(x.timestamp) }, { key: "type", label: "Type" }, { key: "amount", label: "Amount", align: "right", render: (x) => money(x.amount, 0) }, { key: "country", label: "Ctry" }, { key: "screening_flags", label: "Flags", render: (x) => (x.screening_flags || []).map((f) => <Badge key={f} tone="warn" className="mr-1">{f}</Badge>) }]} /></div>}
        </div>
      )}
    </Modal>
  );
}

export default function DataETL() {
  const toast = useToast();
  const [tab, setTab] = useState("upload");
  const [page, setPage] = useState(1);
  const runs = useAsync(() => Data.runs({ page, page_size: 10 }), [page]);
  const analytics = useAsync(() => Data.analytics(), []);
  const datasets = useAsync(() => Data.sparkDatasets(), []);
  const sparkStatus = useAsync(() => Data.sparkStatus(), []);
  const [file, setFile] = useState(null);
  const [progress, setProgress] = useState(null);
  const [err, setErr] = useState(null);
  const [detail, setDetail] = useState(null);
  const [ds, setDs] = useState("");
  const [sparkBusy, setSparkBusy] = useState(false);
  const input = useRef(null);
  const running = runs.data?.items?.some((r) => r.status === "RUNNING");
  useEffect(() => { if (!running) return undefined; const t = setInterval(() => runs.reload(), 4000); return () => clearInterval(t); }, [running]); // eslint-disable-line

  const upload = async () => {
    setErr(null); setProgress(0);
    try { const r = await Data.upload(file, setProgress); toast.success(`Imported ${number(r.stats.rows_valid)} rows, rejected ${number(r.stats.rows_rejected)}.`); setFile(null); if (input.current) input.current.value = ""; runs.reload(); analytics.reload(); setDetail(r.id); }
    catch (e) { setErr(apiError(e)); } finally { setProgress(null); }
  };
  const spark = async () => {
    setSparkBusy(true);
    try { await Data.sparkRun(ds || datasets.data?.[0]?.name); toast.success("PySpark job started in the background."); setTab("runs"); runs.reload(); }
    catch (e) { toast.error(apiError(e).message); } finally { setSparkBusy(false); }
  };
  const storage = runs.data?.storage;
  const a = analytics.data;
  return (
    <>
      <PageHeader eyebrow="Data engineering" title="Data import & ETL" subtitle="Extract CSV/Excel files, clean and validate them with Pandas, load them into MongoDB analytics collections and file storage, or run the PySpark batch job."
        actions={<SyntheticTag />} />
      {storage && <Notice tone={storage.backend === "s3" ? "ok" : "info"} icon={HardDrive} className="mb-5" title={`File storage: ${storage.backend === "s3" ? `Amazon S3 (${storage.bucket})` : "local disk"}`}>{storage.note || storage.path}</Notice>}
      <Tabs className="mb-5" value={tab} onChange={setTab} tabs={[{ value: "upload", label: "Upload" }, { value: "runs", label: "Run history", count: runs.data?.total }, { value: "analytics", label: "Imported data analytics" }, { value: "spark", label: "PySpark batch" }]} />
      {tab === "upload" && (
        <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr] items-start">
          <Card className="p-6">
            <label htmlFor="etl-file" className="block rounded-2xl border-2 border-dashed border-line hover:border-brand-500 p-10 text-center cursor-pointer transition-colors">
              <FileUp className="mx-auto text-brand-600" size={30} />
              <p className="font-semibold mt-3">{file ? file.name : "Choose a CSV or Excel file"}</p>
              <p className="text-[12.5px] text-muted mt-1">{file ? `${(file.size / 1024).toFixed(1)} KB` : ".csv, .xlsx or .xls · up to 50 MB"}</p>
              <input id="etl-file" ref={input} type="file" accept=".csv,.xlsx,.xls" className="sr-only" onChange={(e) => { setErr(null); setFile(e.target.files?.[0] || null); }} />
            </label>
            {progress != null && <div className="mt-4"><div className="h-1.5 rounded-full bg-canvas overflow-hidden"><div className="h-full bg-brand-500 transition-all" style={{ width: `${progress}%` }} /></div><p className="text-[12px] text-muted mt-1">{progress < 100 ? `Uploading ${progress}%` : "Processing: extract → transform → load…"}</p></div>}
            {err && <ErrorState error={err} className="mt-4" />}
            <div className="flex flex-wrap gap-2 mt-5">
              <Button icon={Database} disabled={!file} loading={progress != null} onClick={upload}>Run ETL</Button>
              <Button variant="secondary" icon={Download} onClick={() => Data.template().catch((e) => toast.error(apiError(e).message))}>Download template</Button>
            </div>
          </Card>
          <Card className="p-5 text-[13px] space-y-3">
            <h3 className="font-semibold text-[14px]">What the pipeline does</h3>
            <ol className="list-decimal pl-4 space-y-1.5 text-ink/80">
              <li><b>Extract</b> CSV or Excel into a DataFrame.</li>
              <li><b>Transform</b>: map column synonyms, parse amounts like "₹1,20,000.50", parse ISO and dd/mm dates, drop duplicates, impute missing channel/country, validate types and ranges, reject bad rows with a reason.</li>
              <li><b>Screen</b> with vectorised batch rules (large value, structuring, high-risk country, night-time cash).</li>
              <li><b>Load</b> into MongoDB (idempotent upsert on txn_id), refresh daily and customer-month aggregate collections with $merge, and store raw / clean / rejected files in S3 or local storage.</li>
            </ol>
            <p className="text-muted text-[12px]">Imported records are kept in a separate collection and never change live account balances.</p>
          </Card>
        </div>
      )}
      {tab === "runs" && (
        <Card>
          <div className="flex justify-end p-3 border-b border-line"><Button size="sm" variant="ghost" icon={RefreshCcw} onClick={runs.reload}>Refresh</Button></div>
          {runs.error ? <ErrorState error={runs.error} onRetry={runs.reload} className="m-4" /> : runs.loading && !runs.data ? <Skeleton className="h-60 m-4" /> : (
            <>
              <DataTable rows={runs.data.items} onRowClick={(r) => setDetail(r.id)} empty={<p className="p-6 text-[13px] text-muted">No ETL runs yet.</p>} columns={[
                { key: "started_at", label: "Started", render: (r) => <span title={dateTime(r.started_at)}>{timeAgo(r.started_at)}</span> },
                { key: "source", label: "Engine", render: (r) => <Badge tone={r.source === "PYSPARK" ? "navy" : "brand"}>{r.source === "PYSPARK" ? "PySpark" : "Pandas"}</Badge> },
                { key: "filename", label: "File" }, { key: "started_by", label: "By" },
                { key: "rows", label: "Valid / rejected", align: "right", render: (r) => r.stats ? `${number(r.stats.rows_valid)} / ${number(r.stats.rows_rejected)}` : r.spark_report ? `${number(r.spark_report.rows_valid)} / ${number(r.spark_report.rows_rejected_or_duplicate)}` : "—" },
                { key: "duration_ms", label: "Duration", align: "right", render: (r) => (r.duration_ms != null ? `${(r.duration_ms / 1000).toFixed(1)} s` : "—") },
                { key: "status", label: "Status", render: (r) => <StatusBadge status={r.status} /> },
              ]} />
              <Pagination page={runs.data.page} pages={runs.data.pages} total={runs.data.total} pageSize={10} onChange={setPage} />
            </>
          )}
        </Card>
      )}
      {tab === "analytics" && (analytics.error ? <ErrorState error={analytics.error} onRetry={analytics.reload} /> : !a ? <Skeleton className="h-60" /> : !a.totals.transactions ? <Notice>No data imported yet. Upload a file to populate these analytics.</Notice> : (
        <>
          <div className="grid gap-4 grid-cols-2 lg:grid-cols-4">
            <Stat label="Imported transactions" value={number(a.totals.transactions)} /><Stat label="Volume" value={compactMoney(a.totals.volume)} />
            <Stat label="Flagged by batch rules" value={number(a.totals.flagged)} tone="warn" /><Stat label="Distinct customers" value={number(a.totals.customers)} />
          </div>
          <div className="grid gap-5 lg:grid-cols-2 mt-5">
            <Card><CardHeader title="Daily imported volume" subtitle="From the analytics_daily collection ($merge)" /><div className="px-3 pb-4"><TrendArea data={a.daily} x="date" money series={[{ key: "volume", name: "Volume" }]} /></div></Card>
            <Card><CardHeader title="Screening flags" /><div className="px-3 pb-4">{a.screening_flags.length ? <Bars horizontal data={a.screening_flags} x="flag" series={[{ key: "count", name: "Rows" }]} height={200} /> : <p className="px-2 text-muted text-[13px]">No flags.</p>}</div></Card>
          </div>
        </>
      ))}
      {tab === "spark" && (
        <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr] items-start">
          <Card className="p-6">
            <h3 className="font-semibold flex items-center gap-2"><Flame size={17} className="text-warn" />Run the PySpark job</h3>
            <p className="text-[13px] text-muted mt-1">Runs <code>app.etl.spark_job</code> in local mode on a dataset in <code>data/raw</code>: the same cleaning and screening rules as the Pandas pipeline, written as Spark DataFrame operations, with Parquet output and aggregate CSVs.</p>
            {sparkStatus.data && !sparkStatus.data.available && (
              <Notice tone="warn" className="mt-4" title="PySpark is not ready on this server">
                <ul className="list-disc pl-4 space-y-1">{sparkStatus.data.problems.map((p) => <li key={p}>{p}</li>)}</ul>
              </Notice>
            )}
            {sparkStatus.data?.available && <p className="mt-3 text-[12.5px] text-ok-700">Spark runtime ready · Java at <code>{sparkStatus.data.java}</code> · output to <code>{sparkStatus.data.output_dir}</code></p>}
            {datasets.error ? <ErrorState error={datasets.error} className="mt-4" /> : (
              <div className="flex flex-wrap gap-2 mt-4">
                <Select className="w-auto" value={ds} onChange={(e) => setDs(e.target.value)} aria-label="Dataset">{(datasets.data || []).map((d) => <option key={d.name} value={d.name}>{d.name} · {d.size_mb} MB</option>)}</Select>
                <Button icon={Flame} loading={sparkBusy} disabled={!datasets.data?.length || running || sparkStatus.data?.available === false} onClick={spark}>{running ? "A job is running…" : "Start job"}</Button>
              </div>
            )}
            <p className="text-[12px] text-muted mt-3">Generate the larger dataset with <code>python -m ml.generate_dataset --large</code>. Requires Java 17 or 21 on the server; the Docker image includes it.</p>
          </Card>
          <Card className="p-5 text-[13px] text-ink/80 space-y-2"><h3 className="font-semibold text-[14px] text-ink">Why Spark here?</h3><p>Pandas handles uploads interactively. The Spark job demonstrates the same transformations on a dataset several times larger, partitioned across cores, which is how the pipeline would scale on a cluster (for example AWS EMR or Glue).</p></Card>
        </div>
      )}
      {detail && <RunDetail id={detail} onClose={() => setDetail(null)} />}
    </>
  );
}
