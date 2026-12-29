import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Copy, FileText } from "lucide-react";
import { TxnRow } from "../../components/banking";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, KV, Notice, PageHeader, Skeleton, Stat, StatusBadge, SyntheticTag } from "../../components/ui";
import { Accounts, Txns } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { date, dateTime, money, number, titleCase } from "../../utils/format";

export default function AccountDetail() {
  const { id } = useParams();
  const toast = useToast();
  const acc = useAsync(() => Accounts.get(id), [id]);
  const txns = useAsync(() => Txns.list({ account_id: id, page_size: 10 }), [id]);
  if (acc.error) return <ErrorState error={acc.error} onRetry={acc.reload} />;
  if (acc.loading) return <Skeleton className="h-64" />;
  const a = acc.data;
  const copy = async () => {
    try { await navigator.clipboard.writeText(a.account_number); toast.success("Account number copied."); }
    catch { toast.error("Copy is not available in this browser."); }
  };
  return (
    <>
      <PageHeader back={<Link to="/app/accounts" className="link text-[13px] inline-flex items-center gap-1 mb-2"><ArrowLeft size={14} />Accounts</Link>}
        eyebrow={`${titleCase(a.account_type)} account`} title={a.account_number}
        actions={<>{a.is_synthetic && <SyntheticTag />}<StatusBadge status={a.status} /><Button variant="secondary" icon={Copy} onClick={copy}>Copy number</Button><Link to="/app/statements"><Button variant="secondary" icon={FileText}>Statement</Button></Link></>} />
      {a.status === "FROZEN" && <Notice tone="risk" className="mb-4" title="This account is frozen">Outgoing payments are paused. Please contact the branch for help.</Notice>}
      <div className="grid gap-4 md:grid-cols-4">
        <Stat label="Ledger balance" value={money(a.balance)} />
        <Stat label="Available balance" value={money(a.available_balance)} sub={a.held_amount > 0 ? `${money(a.held_amount)} pending review` : "Nothing on hold"} />
        <Stat label="Total credits" value={money(a.summary.total_credits, 0)} />
        <Stat label="Total debits" value={money(a.summary.total_debits, 0)} sub={`${number(a.summary.transaction_count)} completed transactions`} />
      </div>
      <div className="grid gap-5 lg:grid-cols-[1fr_1.6fr] mt-5">
        <Card className="p-5">
          <h3 className="font-semibold mb-4">Account details</h3>
          <KV cols={1} items={[["Account holder", a.holder_name], ["Account number", <span className="num">{a.account_number}</span>], ["IFSC", a.ifsc], ["Branch", a.branch],
            ["Interest rate", a.interest_rate ? `${a.interest_rate}% p.a.` : "Not applicable"], ["Opened", date(a.created_at)], ["Last activity", dateTime(a.last_activity_at)],
            a.is_migrated_balance && ["Opening balance", <span>{money(a.opening_balance)} <Badge>migrated</Badge></span>]]} />
        </Card>
        <Card>
          <CardHeader title="Recent activity" action={<Link to={`/app/transactions?account_id=${a.id}`} className="link text-[13px]">All transactions</Link>} />
          <div className="divide-y divide-line border-t border-line">
            {txns.error ? <ErrorState error={txns.error} className="m-4" /> : txns.loading ? <Skeleton className="h-40 m-4" /> :
              txns.data.items.length ? txns.data.items.map((t) => <TxnRow key={t.id} t={t} to={`/app/transactions/${t.id}`} />) : <EmptyState title="No transactions on this account yet" />}
          </div>
        </Card>
      </div>
    </>
  );
}
