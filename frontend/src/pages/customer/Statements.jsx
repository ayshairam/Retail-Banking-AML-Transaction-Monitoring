import { useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { Button, Card, ErrorState, Field, Input, Notice, PageHeader, Select, Skeleton } from "../../components/ui";
import { Accounts } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { titleCase } from "../../utils/format";

const iso = (d) => d.toISOString().slice(0, 10);
const PRESETS = [["Last 30 days", 30], ["Last 90 days", 90], ["Last 6 months", 182], ["Last 12 months", 365]];

export default function Statements() {
  const toast = useToast();
  const accounts = useAsync(() => Accounts.list(), []);
  const today = new Date();
  const [acc, setAcc] = useState("");
  const [start, setStart] = useState(iso(new Date(Date.now() - 30 * 864e5)));
  const [end, setEnd] = useState(iso(today));
  const [busy, setBusy] = useState(null);
  const [err, setErr] = useState(null);
  const accountId = acc || accounts.data?.[0]?.id;
  const get = async (fmt) => {
    setErr(null); setBusy(fmt);
    try { await Accounts.statement(accountId, { start, end, fmt }); toast.success(`${fmt.toUpperCase()} statement downloaded.`); }
    catch (e) {
      let er = apiError(e);
      if (e?.response?.data instanceof Blob) { try { er = { ...er, ...JSON.parse(await e.response.data.text()).error }; } catch { /* keep generic */ } }
      setErr(er);
    } finally { setBusy(null); }
  };
  if (accounts.error) return <ErrorState error={accounts.error} onRetry={accounts.reload} />;
  return (
    <>
      <PageHeader eyebrow="Records" title="Statements & downloads" subtitle="Generate an official statement for any period up to one year." />
      <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr] items-start">
        <Card className="p-6">
          {accounts.loading ? <Skeleton className="h-48" /> : (
            <div className="space-y-4">
              <Field label="Account" htmlFor="acc"><Select id="acc" value={accountId || ""} onChange={(e) => setAcc(e.target.value)}>
                {accounts.data.map((a) => <option key={a.id} value={a.id}>{titleCase(a.account_type)} · {a.account_number}</option>)}</Select></Field>
              <div className="flex flex-wrap gap-2">
                {PRESETS.map(([l, d]) => <Button key={d} size="sm" variant="secondary" onClick={() => { setStart(iso(new Date(Date.now() - d * 864e5))); setEnd(iso(new Date())); }}>{l}</Button>)}
              </div>
              <div className="grid grid-cols-2 gap-4">
                <Field label="From" htmlFor="s"><Input id="s" type="date" value={start} max={end} onChange={(e) => setStart(e.target.value)} /></Field>
                <Field label="To" htmlFor="e"><Input id="e" type="date" value={end} min={start} max={iso(today)} onChange={(e) => setEnd(e.target.value)} /></Field>
              </div>
              {err && <ErrorState error={err} />}
              <div className="flex flex-wrap gap-2 pt-1">
                <Button icon={FileText} loading={busy === "pdf"} disabled={!accountId || !!busy} onClick={() => get("pdf")}>Download PDF</Button>
                <Button variant="secondary" icon={FileSpreadsheet} loading={busy === "csv"} disabled={!accountId || !!busy} onClick={() => get("csv")}>Download CSV</Button>
              </div>
            </div>
          )}
        </Card>
        <Card className="p-5">
          <h3 className="font-semibold flex items-center gap-2"><Download size={16} /> What's included</h3>
          <ul className="mt-3 space-y-2 text-[13px] text-ink/80 list-disc pl-4">
            <li>Opening and closing balance for the period</li><li>Every completed credit and debit, with running balance</li>
            <li>Total money in and out</li><li>PDF for records, CSV for spreadsheets</li>
          </ul>
          <Notice tone="info" className="mt-4">Downloads are logged in your account's audit trail.</Notice>
        </Card>
      </div>
    </>
  );
}
