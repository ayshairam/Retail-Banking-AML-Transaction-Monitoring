import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Button, Card, ErrorState, Field, Input, KV, PageHeader, Skeleton, StatusBadge, SyntheticTag } from "../../components/ui";
import { Me } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { date, money } from "../../utils/format";

const PREFS = [["transactions", "Transaction alerts", "A notification for every credit and debit"], ["security", "Security alerts", "Sign-ins and password changes"], ["marketing", "Product news", "Occasional updates about new features"]];

export default function Profile() {
  const toast = useToast();
  const { data, loading, error, reload, setData } = useAsync(() => Me.profile(), []);
  const [err, setErr] = useState(null);
  const { register, handleSubmit, reset, formState: { errors, isSubmitting, isDirty } } = useForm();
  useEffect(() => { if (data) reset({ phone: data.phone, address: data.address, city: data.city, occupation: data.occupation, prefs: { ...data.notification_preferences } }); }, [data, reset]);
  const save = async (v) => {
    setErr(null);
    try {
      const out = await Me.updateProfile({ phone: v.phone, address: v.address, city: v.city, occupation: v.occupation, notification_preferences: v.prefs });
      setData(out); toast.success("Profile updated.");
    } catch (e) { setErr(apiError(e)); }
  };
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading) return <Skeleton className="h-80" />;
  return (
    <>
      <PageHeader eyebrow="Settings" title="Profile & settings" actions={data.is_synthetic && <SyntheticTag />} />
      <div className="grid gap-5 lg:grid-cols-[1fr_1.4fr] items-start">
        <Card className="p-5">
          <div className="flex items-center gap-3 mb-5">
            <span className="h-12 w-12 rounded-full bg-brand-500 text-charcoal grid place-items-center font-bold">{data.full_name.split(" ").map((p) => p[0]).slice(0, 2).join("")}</span>
            <div><p className="font-semibold">{data.full_name}</p><p className="text-[13px] text-muted">{data.email}</p></div>
          </div>
          <KV cols={1} items={[["Customer number", <span className="num">{data.customer_number}</span>], ["KYC status", <StatusBadge status={data.kyc_status} />],
            ["Date of birth", date(data.date_of_birth)], ["Declared annual income", money(data.annual_income, 0)], ["Customer since", date(data.created_at)]]} />
          <p className="text-[12px] text-muted mt-4">To change your name, date of birth or declared income, visit a branch with ID proof (KYC re-verification).</p>
        </Card>
        <Card className="p-5">
          <form onSubmit={handleSubmit(save)} className="grid gap-4 sm:grid-cols-2" noValidate>
            <h3 className="font-semibold sm:col-span-2">Contact details</h3>
            <Field label="Mobile number" htmlFor="ph" error={errors.phone?.message}><Input id="ph" invalid={!!errors.phone} {...register("phone", { pattern: { value: /^\+?[0-9]{10,15}$/, message: "10–15 digits" } })} /></Field>
            <Field label="Occupation" htmlFor="oc" error={errors.occupation?.message}><Input id="oc" {...register("occupation", { minLength: { value: 2, message: "Too short" } })} /></Field>
            <Field label="Address" htmlFor="ad" error={errors.address?.message} className="sm:col-span-2"><Input id="ad" {...register("address", { minLength: { value: 5, message: "Too short" } })} /></Field>
            <Field label="City" htmlFor="ci" error={errors.city?.message}><Input id="ci" {...register("city", { minLength: { value: 2, message: "Too short" } })} /></Field>
            <h3 className="font-semibold sm:col-span-2 mt-2">Notification preferences</h3>
            <div className="sm:col-span-2 space-y-3">
              {PREFS.map(([k, l, h]) => (
                <label key={k} className="flex items-start gap-3 text-[13.5px]"><input type="checkbox" className="mt-1 accent-brand-600" {...register(`prefs.${k}`)} /><span><span className="font-medium">{l}</span><br /><span className="text-muted text-[12.5px]">{h}</span></span></label>
              ))}
            </div>
            {err && <ErrorState error={err} className="sm:col-span-2" />}
            <div className="sm:col-span-2"><Button type="submit" loading={isSubmitting} disabled={!isDirty}>Save changes</Button></div>
          </form>
        </Card>
      </div>
    </>
  );
}
