import { useEffect, useMemo, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowDownToLine, ArrowUpFromLine, CheckCircle2, Clock, Receipt, Send, XCircle } from "lucide-react";
import { Button, Card, ErrorState, Field, Input, Notice, PageHeader, Select, Skeleton, Textarea } from "../../components/ui";
import { Accounts, Beneficiaries, Txns } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { money, newIdempotencyKey, titleCase } from "../../utils/format";

const KINDS = {
  deposit: { title: "Deposit money", icon: ArrowDownToLine, call: Txns.deposit, verb: "Deposit", hint: "Add cash or a cheque to your account. Deposits are credited immediately unless they need review." },
  withdraw: { title: "Withdraw money", icon: ArrowUpFromLine, call: Txns.withdraw, verb: "Withdraw", hint: "Daily withdrawal limit ₹5,00,000 across all channels." },
  transfer: { title: "Transfer money", icon: Send, call: Txns.transfer, verb: "Transfer", hint: "Send money to any CBA account. Daily transfer limit ₹20,00,000." },
  payment: { title: "Pay a bill", icon: Receipt, call: Txns.payment, verb: "Pay", hint: "Pay utility, telecom, insurance, card and other billers." },
};
const PAYEE_CATEGORIES = ["UTILITIES", "TELECOM", "INSURANCE", "CREDIT_CARD", "EDUCATION", "MERCHANT", "GOVERNMENT", "OTHER"];
const CHANNELS = { deposit: ["WEB", "MOBILE", "BRANCH", "ATM"], withdraw: ["ATM", "BRANCH", "WEB", "MOBILE"], transfer: ["WEB", "MOBILE", "BRANCH"], payment: ["WEB", "MOBILE"] };

export default function MoveMoney({ kind }) {
  const cfg = KINDS[kind];
  const [params] = useSearchParams();
  const accounts = useAsync(() => Accounts.list(), []);
  const bens = useAsync(() => (kind === "transfer" ? Beneficiaries.list() : Promise.resolve([])), [kind]);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [review, setReview] = useState(null);
  const idem = useRef(newIdempotencyKey());
  const active = useMemo(() => (accounts.data || []).filter((a) => a.status === "ACTIVE" || (kind === "deposit" && a.status !== "CLOSED")), [accounts.data, kind]);
  const { register, handleSubmit, reset, watch, setValue, setError: setFieldError, formState: { errors } } = useForm({
    defaultValues: { channel: CHANNELS[kind][0], location_country: "IN", to_account_number: params.get("to") || "", payee_category: "UTILITIES" },
  });

  useEffect(() => { setResult(null); setError(null); setReview(null); idem.current = newIdempotencyKey(); reset({ channel: CHANNELS[kind][0], location_country: "IN", to_account_number: params.get("to") || "", payee_category: "UTILITIES" }); }, [kind]); // eslint-disable-line
  useEffect(() => { if (active.length && !watch("account_id")) setValue("account_id", active[0].id); }, [active]); // eslint-disable-line

  const selected = active.find((a) => a.id === watch("account_id"));
  const onReview = (v) => {
    setError(null);
    const acc = active.find((a) => a.id === v.account_id);
    const available = acc ? acc.balance - (acc.held_amount || 0) : 0;
    if (kind !== "deposit" && acc && Number(v.amount) > available) {
      setFieldError("amount", { type: "balance", message: `Available balance is ${money(available)}` });
      return;
    }
    if (kind === "transfer" && acc && v.to_account_number === acc.account_number) {
      setFieldError("to_account_number", { type: "same", message: "You can't transfer to the same account" });
      return;
    }
    setReview(v);
  };
  const confirm = async () => {
    setError(null);
    const v = review;
    const body = { account_id: v.account_id, amount: Number(v.amount), description: v.description || undefined, channel: v.channel,
      location_city: v.location_city || undefined, location_country: v.location_country, idempotency_key: idem.current };
    if (kind === "transfer") Object.assign(body, { to_account_number: v.to_account_number, save_beneficiary: !!v.save_beneficiary, beneficiary_nickname: v.beneficiary_nickname || undefined });
    if (kind === "payment") Object.assign(body, { payee_name: v.payee_name, payee_category: v.payee_category, payee_reference: v.payee_reference });
    try {
      setReview({ ...v, submitting: true });
      const t = await cfg.call(body);
      setResult(t); setReview(null); accounts.reload();
      idem.current = newIdempotencyKey();
    } catch (e) { setError(apiError(e)); setReview(v); }
  };
  const again = () => { setResult(null); reset({ account_id: selected?.id, channel: CHANNELS[kind][0], location_country: "IN", payee_category: "UTILITIES" }); };

  if (accounts.error) return <ErrorState error={accounts.error} onRetry={accounts.reload} />;
  return (
    <>
      <PageHeader eyebrow="Move money" title={cfg.title} subtitle={cfg.hint} />
      <div className="grid gap-5 lg:grid-cols-[1.4fr_1fr] items-start">
        <Card className="p-5 md:p-6">
          {accounts.loading ? <Skeleton className="h-64" /> : !active.length ? <Notice tone="warn">You have no active account that can be used for this. <Link to="/app/accounts" className="link">Open an account</Link>.</Notice>
          : result ? <Result t={result} kind={kind} onAgain={again} />
          : review ? (
            <div>
              <h3 className="font-semibold text-[16px]">Review and confirm</h3>
              <dl className="mt-4 divide-y divide-line rounded-xl border border-line">
                {[["From", `${selected?.account_number} · ${money(selected?.balance)}`],
                  kind === "transfer" && ["To account", review.to_account_number],
                  kind === "payment" && ["Payee", `${review.payee_name} · ${titleCase(review.payee_category)} · ${review.payee_reference}`],
                  ["Amount", <span className="num text-[18px] font-bold">{money(review.amount)}</span>], ["Channel", titleCase(review.channel)],
                  review.description && ["Note", review.description]].filter(Boolean).map(([k, v]) => (
                  <div key={k} className="flex justify-between gap-4 px-4 py-3 text-[13.5px]"><dt className="text-muted">{k}</dt><dd className="font-medium text-right">{v}</dd></div>
                ))}
              </dl>
              {error && <ErrorState error={error} className="mt-4" />}
              <div className="flex gap-2 mt-5">
                <Button variant="secondary" onClick={() => setReview(null)} disabled={review.submitting}>Edit</Button>
                <Button className="flex-1" icon={cfg.icon} loading={review.submitting} onClick={confirm}>{cfg.verb} {money(review.amount)}</Button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit(onReview)} className="grid gap-4 sm:grid-cols-2" noValidate>
              <Field label={kind === "deposit" ? "Deposit to" : "Pay from"} htmlFor="acc" className="sm:col-span-2" required>
                <Select id="acc" {...register("account_id", { required: true })}>
                  {active.map((a) => <option key={a.id} value={a.id}>{titleCase(a.account_type)} · {a.account_number} · {money(a.balance)}</option>)}
                </Select>
              </Field>
              {kind === "transfer" && (<>
                {bens.data?.length > 0 && (
                  <Field label="Saved beneficiary" htmlFor="ben" className="sm:col-span-2">
                    <Select id="ben" defaultValue="" onChange={(e) => e.target.value && setValue("to_account_number", e.target.value, { shouldValidate: true })}>
                      <option value="">Choose a saved beneficiary…</option>
                      {bens.data.map((b) => <option key={b.id} value={b.account_number}>{b.nickname} · {b.account_number}{b.holder_name ? ` · ${b.holder_name}` : ""}</option>)}
                    </Select>
                  </Field>
                )}
                <Field label="Recipient account number" htmlFor="to" error={errors.to_account_number?.message} className="sm:col-span-2" required>
                  <Input id="to" inputMode="numeric" maxLength={12} placeholder="12-digit account number" invalid={!!errors.to_account_number}
                    {...register("to_account_number", { required: "Enter the recipient's account number", pattern: { value: /^\d{12}$/, message: "Account numbers have 12 digits" },
                    })} />
                </Field>
              </>)}
              {kind === "payment" && (<>
                <Field label="Payee name" htmlFor="pn" error={errors.payee_name?.message} required>
                  <Input id="pn" invalid={!!errors.payee_name} {...register("payee_name", { required: "Enter the payee", minLength: { value: 2, message: "Too short" } })} />
                </Field>
                <Field label="Category" htmlFor="pc"><Select id="pc" {...register("payee_category")}>{PAYEE_CATEGORIES.map((c) => <option key={c} value={c}>{titleCase(c)}</option>)}</Select></Field>
                <Field label="Consumer / biller reference" htmlFor="pr" error={errors.payee_reference?.message} className="sm:col-span-2" required>
                  <Input id="pr" invalid={!!errors.payee_reference} {...register("payee_reference", { required: "Enter the biller reference", minLength: { value: 3, message: "At least 3 characters" } })} />
                </Field>
              </>)}
              <Field label="Amount" htmlFor="amt" error={errors.amount?.message} required>
                <Input id="amt" type="number" step="0.01" min="1" prefix="₹" invalid={!!errors.amount}
                  {...register("amount", { required: "Enter an amount", min: { value: 1, message: "Minimum ₹1" }, max: { value: 100000000, message: "Amount too large" },
                  })} />
              </Field>
              <Field label="Channel" htmlFor="ch"><Select id="ch" {...register("channel")}>{CHANNELS[kind].map((c) => <option key={c} value={c}>{titleCase(c)}</option>)}</Select></Field>
              <Field label="Note (optional)" htmlFor="desc" className="sm:col-span-2"><Textarea id="desc" rows={2} maxLength={200} {...register("description")} /></Field>
              <details className="sm:col-span-2 text-[13px]">
                <summary className="cursor-pointer text-muted">Location (optional)</summary>
                <div className="grid gap-4 sm:grid-cols-2 mt-3">
                  <Field label="City" htmlFor="city"><Input id="city" {...register("location_city")} /></Field>
                  <Field label="Country code" htmlFor="cc" error={errors.location_country?.message} hint="ISO code, e.g. IN, AE, GB">
                    <Input id="cc" maxLength={2} className="uppercase" {...register("location_country", { required: "Required", pattern: { value: /^[A-Za-z]{2}$/, message: "Two letters" } })} />
                  </Field>
                </div>
              </details>
              {kind === "transfer" && (
                <div className="sm:col-span-2 flex flex-wrap items-center gap-3 text-[13px]">
                  <label className="inline-flex items-center gap-2"><input type="checkbox" className="accent-brand-600" {...register("save_beneficiary")} /> Save as beneficiary</label>
                  {watch("save_beneficiary") && <Input placeholder="Nickname" className="max-w-[200px] h-8" maxLength={50} {...register("beneficiary_nickname")} />}
                </div>
              )}
              <Button type="submit" size="lg" className="sm:col-span-2" icon={cfg.icon}>Review {cfg.verb.toLowerCase()}</Button>
            </form>
          )}
        </Card>
        <div className="space-y-4">
          <Card className="p-5">
            <h3 className="font-semibold">How we keep this safe</h3>
            <ul className="mt-3 space-y-2.5 text-[13px] text-ink/80 list-disc pl-4">
              <li>Every transaction is screened in real time before it is posted.</li>
              <li>Most payments complete instantly. A small number are held for a short review; your money stays reserved, not lost.</li>
              <li>Pressing confirm twice will never charge you twice: each request carries a unique key.</li>
            </ul>
          </Card>
          {selected && <Card className="p-5"><p className="text-[12.5px] text-muted">Available in {selected.account_number}</p><p className="text-[22px] font-bold num mt-1">{money(selected.balance - (selected.held_amount || 0))}</p></Card>}
        </div>
      </div>
    </>
  );
}

function Result({ t, kind, onAgain }) {
  const held = t.status === "ON_HOLD";
  const rejected = t.status === "REJECTED";
  const Icon = held ? Clock : rejected ? XCircle : CheckCircle2;
  return (
    <div className="text-center py-4">
      <span className={`mx-auto h-14 w-14 rounded-full grid place-items-center ${held ? "bg-warn-50 text-warn-700" : rejected ? "bg-risk-50 text-risk-600" : "bg-ok-50 text-ok-700"}`}><Icon size={28} /></span>
      <h3 className="mt-4 text-[18px] font-bold">{held ? "Submitted for review" : rejected ? "Transaction declined" : `${KINDS[kind].verb} successful`}</h3>
      <p className="num text-[28px] font-bold mt-1">{money(t.amount)}</p>
      <p className="text-muted text-[13px] mt-1">Reference <span className="num font-medium text-ink">{t.reference}</span></p>
      {held && <Notice tone="warn" className="mt-4 text-left">{t.status_message || "This transaction is pending review. The amount is reserved and you'll be notified when it completes."}</Notice>}
      {t.balance_after != null && !held && <p className="text-[13px] text-muted mt-2">Balance after: <span className="num font-medium text-ink">{money(t.balance_after)}</span></p>}
      <div className="flex justify-center gap-2 mt-6">
        <Link to={`/app/transactions/${t.id}`}><Button variant="secondary">View receipt</Button></Link>
        <Button onClick={onAgain}>Make another</Button>
      </div>
    </div>
  );
}
