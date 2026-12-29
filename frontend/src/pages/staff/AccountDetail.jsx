import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, FileText, Lock, Unlock } from "lucide-react";
import { Button, Card, CardHeader, DataTable, ErrorState, Field, KV, Modal, Notice, PageHeader, RiskBadge, Skeleton, Stat, StatusBadge, SyntheticTag, Textarea } from "../../components/ui";
import { Accounts, Txns } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { date, dateTime, money, number, titleCase } from "../../utils/format";

export default function StaffAccountDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const toast = useToast();
  const { isCompliance } = useAuth();
  const acc = useAsync(() => Accounts.get(id), [id]);
  const [page, setPage] = useState(1);
  const txns = useAsync(() => Txns.list({ account_id: id, page, page_size: 15 }), [id, page]);
  const [modal, setModal] = useState(false);
  const [reason, setReason] = useState("");
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(null);
  if (acc.error) return <ErrorState error={acc.error} onRetry={acc.reload} />;
  if (acc.loading) return <Skeleton className="h-96" />;
  const a = acc.data;
  const target = a.status === "FROZEN" ? "ACTIVE" : "FROZEN";
  const save = async () => {
    setBusy("status"); setErr(null);
    try { await Accounts.setStatus(a.id, { status: target, reason: reason.trim() }); toast.success(target === "FROZEN" ? "Account frozen." : "Account unfrozen."); setModal(false); setReason(""); acc.reload(); }
    catch (e) { setErr(apiError(e)); } finally { setBusy(null); }
  };
  const statement = async () => {
    setBusy("pdf");
    try { const end = new Date(); const start = new Date(Date.now() - 90 * 864e5); await Accounts.statement(a.id, { start: start.toISOString().slice(0, 10), end: end.toISOString().slice(0, 10), fmt: "pdf" }); }
    catch (e) { toast.error(apiError(e).message); } finally { setBusy(null); }
  };
  return (
    <>
      <PageHeader back={<Link to={`/compliance/customers/${a.customer_id}`} className="link text-[13px] inline-flex items-center gap-1 mb-2"><ArrowLeft size={14} />{a.holder_name || "Customer"}</Link>}
        eyebrow={`${titleCase(a.account_type)} account`} title={<span className="flex items-center gap-3"><span className="num">{a.account_number}</span><StatusBadge status={a.status} /></span>}
        actions={<>{a.is_synthetic && <SyntheticTag />}<Button variant="secondary" icon={FileText} loading={busy === "pdf"} onClick={statement}>90-day statement</Button>
          {isCompliance && a.status !== "CLOSED" && <Button variant={target === "FROZEN" ? "danger" : "accent"} icon={target === "FROZEN" ? Lock : Unlock} onClick={() => { setErr(null); setModal(true); }}>{target === "FROZEN" ? "Freeze account" : "Unfreeze account"}</Button>}</>} />
      <div className="grid gap-4 grid-cols-2 lg:grid-cols-4">
        <Stat label="Ledger balance" value={money(a.balance, 0)} />
        <Stat label="On hold" value={money(a.held_amount || 0, 0)} tone={a.held_amount > 0 ? "warn" : "default"} />
        <Stat label="Total credits" value={money(a.summary.total_credits, 0)} />
        <Stat label="Total debits" value={money(a.summary.total_debits, 0)} sub={`${number(a.summary.transaction_count)} completed`} />
      </div>
      <div className="grid gap-5 lg:grid-cols-[1fr_2fr] mt-5">
        <Card className="p-5"><KV cols={1} items={[["Holder", <Link to={`/compliance/customers/${a.customer_id}`} className="link">{a.holder_name}</Link>], ["Customer no.", a.customer_number], ["IFSC", a.ifsc], ["Branch", a.branch], ["Opened", date(a.created_at)], ["Last activity", dateTime(a.last_activity_at)],
          a.status_reason && ["Status reason", a.status_reason]]} /></Card>
        <Card>
          <CardHeader title="Transactions" />
          {txns.error ? <ErrorState error={txns.error} className="m-4" /> : txns.loading && !txns.data ? <Skeleton className="h-60 m-4" /> : (
            <>
              <DataTable dense rows={txns.data.items} onRowClick={(t) => nav(`/compliance/transactions/${t.id}`)} columns={[
                { key: "created_at", label: "Date", render: (t) => <span className="text-[12.5px] whitespace-nowrap">{dateTime(t.created_at)}</span> },
                { key: "type", label: "Type", render: (t) => titleCase(t.type) },
                { key: "dir", label: "Dir", render: (t) => (t.type === "DEPOSIT" || t.counterparty_account_id === a.id ? "In" : "Out") },
                { key: "amount", label: "Amount", align: "right", render: (t) => money(t.amount, 0) },
                { key: "risk", label: "Risk", render: (t) => t.risk ? <RiskBadge level={t.risk.level} score={t.risk.score} /> : "—" },
                { key: "status", label: "Status", render: (t) => <StatusBadge status={t.status} /> },
              ]} />
              <div className="flex justify-end gap-2 p-3 border-t border-line text-[13px]">
                <Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
                <span className="self-center text-muted">Page {txns.data.page} of {txns.data.pages || 1}</span>
                <Button size="sm" variant="ghost" disabled={page >= txns.data.pages} onClick={() => setPage(page + 1)}>Next</Button>
              </div>
            </>
          )}
        </Card>
      </div>
      <Modal open={modal} onClose={() => setModal(false)} title={target === "FROZEN" ? "Freeze account" : "Unfreeze account"}
        footer={<><Button variant="secondary" onClick={() => setModal(false)}>Cancel</Button><Button variant={target === "FROZEN" ? "danger" : "accent"} loading={busy === "status"} disabled={reason.trim().length < 5} onClick={save}>Confirm</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <Notice className="mb-3">{target === "FROZEN" ? "Blocks withdrawals, transfers and payments from this account. Incoming credits still post." : "Restores normal service on this account."}</Notice>
        <Field label="Reason (audited)" htmlFor="fr"><Textarea id="fr" rows={3} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      </Modal>
    </>
  );
}
