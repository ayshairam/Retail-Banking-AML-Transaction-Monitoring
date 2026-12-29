import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, RefreshCcw } from "lucide-react";
import { MLVerdict, ReasonChips, RiskBreakdown, RuleHits } from "../../components/aml";
import { Button, Card, CardHeader, ErrorState, KV, Notice, PageHeader, RiskBadge, Skeleton, StatusBadge, SyntheticTag } from "../../components/ui";
import { ML, Txns } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { dateTime, money, pct, titleCase } from "../../utils/format";

export default function StaffTransactionDetail() {
  const { id } = useParams();
  const { data: t, loading, error, reload } = useAsync(() => Txns.get(id), [id]);
  const [rescore, setRescore] = useState(null);
  const [busy, setBusy] = useState(false);
  const runRescore = async () => { setBusy(true); try { setRescore({ data: await ML.rescore(id) }); } catch (e) { setRescore({ error: apiError(e) }); } finally { setBusy(false); } };
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading) return <Skeleton className="h-96" />;
  const r = t.risk;
  return (
    <>
      <PageHeader back={<Link to="/compliance/transactions" className="link text-[13px] inline-flex items-center gap-1 mb-2"><ArrowLeft size={14} />Transaction explorer</Link>}
        eyebrow={`${titleCase(t.type)} · ${dateTime(t.created_at)}`} title={<span className="flex flex-wrap items-center gap-3"><span className="num">{t.reference}</span><StatusBadge status={t.status} />{r && <RiskBadge level={r.level} score={r.score} />}</span>}
        actions={<>{t.is_synthetic && <SyntheticTag />}{t.alert && <Link to={`/compliance/alerts/${t.alert.id}`}><Button>Open alert {t.alert.alert_number}</Button></Link>}</>} />
      {t.hold && t.status === "ON_HOLD" && <Notice tone="warn" className="mb-5" title="On hold">{t.hold.reason} Decide the hold from the linked alert.</Notice>}
      {t.hold?.decision && <Notice tone={t.hold.decision === "RELEASE" ? "ok" : "risk"} className="mb-5" title={t.hold.decision === "RELEASE" ? "Hold released by compliance" : "Hold rejected by compliance"}>{t.hold.decision_reason} · {t.hold.decided_by} · {dateTime(t.hold.decided_at)}</Notice>}
      <div className="grid gap-5 xl:grid-cols-[1.5fr_1fr]">
        <div className="space-y-5">
          <Card className="p-5">
            <KV cols={3} items={[["Amount", <span className="num text-[18px] font-bold">{money(t.amount)}</span>], ["Account", <span className="num">{t.account_number}</span>], ["Counterparty", t.counterparty_account_number || t.payee?.name || "—"],
              t.payee && ["Payee category", titleCase(t.payee.category)], ["Channel", titleCase(t.channel)], ["Location", [t.location_city, t.location_country].filter(Boolean).join(", ")],
              ["Description", t.description], ["Balance after", money(t.balance_after)], ["Posted", dateTime(t.posted_at)], ["IP", t.ip || "—"], ["Idempotency key", t.idempotency_key ? <span className="num text-[12px] break-all">{t.idempotency_key}</span> : "—"],
              t.source && ["Source", titleCase(t.source)]]} />
          </Card>
          <Card><CardHeader title="Rules evaluated" subtitle={r ? `Evaluated ${dateTime(r.evaluated_at)}` : undefined} action={r && <ReasonChips reasons={r.alert_reasons} />} />
            <div className="px-5 pb-5">{r ? <RuleHits rules={r.triggered_rules} /> : <p className="text-[13px] text-muted">This transaction was not scored (for example, a historical import).</p>}</div></Card>
          {r?.ml?.features && (
            <Card><CardHeader title="Model input features" subtitle="Exactly what the classifier saw when this transaction was scored" />
              <div className="px-5 pb-5 grid sm:grid-cols-2 gap-x-6 gap-y-1.5 text-[12.5px]">
                {Object.entries(r.ml.features).map(([k, v]) => <div key={k} className="flex justify-between border-b border-line/60 py-1"><span className="text-muted">{k}</span><span className="num">{typeof v === "number" ? Number(v.toFixed(4)) : v}</span></div>)}
              </div></Card>
          )}
        </div>
        <div className="space-y-5">
          {r && <Card className="p-5"><div className="flex items-baseline justify-between mb-3"><h3 className="font-semibold">Risk score</h3><span className="num text-[24px] font-bold">{r.score}/100</span></div><RiskBreakdown breakdown={r.breakdown} /></Card>}
          <Card className="p-5">
            <h3 className="font-semibold mb-3">ML model opinion</h3>
            <MLVerdict ml={r?.ml} />
            {r?.ml?.features && <Button size="sm" variant="secondary" icon={RefreshCcw} className="mt-4" loading={busy} onClick={runRescore}>Re-score with current model</Button>}
            {rescore?.error && <ErrorState error={rescore.error} className="mt-3" />}
            {rescore?.data && (
              <Notice tone="brand" className="mt-3" title={`Current model: ${pct(rescore.data.probability_suspicious)} suspicious`}>
                Stored at scoring time: {pct(rescore.data.stored_prediction.probability_suspicious)} ({rescore.data.stored_prediction.version}). Current: {rescore.data.algorithm} v{rescore.data.version}.
              </Notice>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
