import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Printer } from "lucide-react";
import { Amount, counterpartyLabel } from "../../components/banking";
import { Button, Card, ErrorState, KV, Notice, PageHeader, Skeleton, StatusBadge, SyntheticTag } from "../../components/ui";
import { Txns } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { dateTime, money, titleCase } from "../../utils/format";

export default function TransactionDetail() {
  const { id } = useParams();
  const { data: t, loading, error, reload } = useAsync(() => Txns.get(id), [id]);
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading) return <Skeleton className="h-80" />;
  return (
    <>
      <PageHeader back={<Link to="/app/transactions" className="link text-[13px] inline-flex items-center gap-1 mb-2"><ArrowLeft size={14} />Transactions</Link>}
        eyebrow="Receipt" title={counterpartyLabel(t)} actions={<>{t.is_synthetic && <SyntheticTag />}<Button variant="secondary" icon={Printer} onClick={() => window.print()}>Print</Button></>} />
      <Card className="p-6 max-w-2xl">
        <div className="flex items-start justify-between gap-4 pb-5 border-b border-line">
          <div><p className="text-muted text-[13px]">{titleCase(t.type)} · {t.direction === "CREDIT" ? "Credit" : "Debit"}</p><Amount t={t} className="text-[28px] font-bold" /></div>
          <StatusBadge status={t.status} label={t.status === "ON_HOLD" ? "Pending review" : undefined} />
        </div>
        {t.status_message && <Notice tone="warn" className="mt-4">{t.status_message}</Notice>}
        {t.status === "REJECTED" && <Notice tone="risk" className="mt-4">This transaction could not be processed and no money left your account. Please contact the bank if you have questions.</Notice>}
        <div className="pt-5">
          <KV items={[["Reference", <span className="num">{t.reference}</span>], ["Date", dateTime(t.created_at)], ["Posted", dateTime(t.posted_at)],
            ["Account", <span className="num">{t.account_number}</span>], t.counterparty_account_number && ["Counterparty account", <span className="num">{t.counterparty_account_number}</span>],
            t.payee && ["Payee", `${t.payee.name} (${titleCase(t.payee.category)})`], t.payee && ["Biller reference", t.payee.reference],
            ["Channel", titleCase(t.channel)], ["Location", [t.location_city, t.location_country].filter(Boolean).join(", ")],
            t.balance_after != null && ["Balance after", money(t.balance_after)], t.description && ["Note", t.description]]} />
        </div>
      </Card>
    </>
  );
}
