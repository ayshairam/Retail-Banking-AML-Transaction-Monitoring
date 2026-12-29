import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { ArrowLeft, Mail, MailCheck } from "lucide-react";
import AuthLayout from "./AuthLayout";
import { Button, ErrorState, Field, Input, Notice } from "../../components/ui";
import { Auth } from "../../api/services";
import { apiError } from "../../api/client";

export default function ForgotPassword() {
  const [done, setDone] = useState(null);
  const [error, setError] = useState(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm();
  const onSubmit = async ({ email }) => {
    setError(null);
    try { setDone(await Auth.forgot(email.trim())); } catch (e) { setError(apiError(e)); }
  };
  return (
    <AuthLayout title="Reset your password" subtitle="Enter the email you registered with. If it matches an account, we'll send a single-use reset link." eyebrow="Account recovery">
      {error && <ErrorState error={error} className="mb-4" />}
      {done ? (
        <div className="space-y-4 animate-fade-in">
          <div className="flex items-start gap-3 rounded-xl bg-ok-50 border border-ok/20 p-4">
            <MailCheck className="text-ok-700 shrink-0" size={20} />
            <div><p className="font-semibold text-[14px]">Check your inbox</p><p className="text-[13px] text-ink/80 mt-0.5">{done.message}</p></div>
          </div>
          {done.dev_reset_url && (
            <Notice tone="warn" title="Development mode (no email server configured)">
              {done.dev_notice}{" "}
              <a href={done.dev_reset_url.replace(/^https?:\/\/[^/]+/, "")} className="link break-all">Open reset link</a>
            </Notice>
          )}
          <Link to="/login" className="link text-[13.5px] inline-flex items-center gap-1"><ArrowLeft size={14} />Back to log on</Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <Field label="Email address" htmlFor="email" error={errors.email?.message}>
            <div className="relative">
              <Mail size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
              <Input id="email" type="email" autoComplete="email" className="pl-9 h-11" invalid={!!errors.email} {...register("email", { required: "Enter your email", pattern: { value: /\S+@\S+\.\S+/, message: "Enter a valid email" } })} />
            </div>
          </Field>
          <Button type="submit" variant="accent" className="w-full" size="lg" loading={isSubmitting}>{isSubmitting ? "Sending…" : "Send reset link"}</Button>
          <p className="text-[12.5px] text-muted">Links expire after 30 minutes and can be used once. For your security we show the same message whether or not the email is registered.</p>
          <p className="text-center text-[13.5px]"><Link to="/login" className="link">Back to log on</Link></p>
        </form>
      )}
    </AuthLayout>
  );
}
