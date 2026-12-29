import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, Check } from "lucide-react";
import AuthLayout from "./AuthLayout";
import { Button, ErrorState, Field, Input, Select, cx } from "../../components/ui";
import { PasswordInput } from "../../components/PasswordInput";
import { PASSWORD_RULES, PasswordStrength } from "../../components/PasswordStrength";
import { Auth } from "../../api/services";
import { apiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";

// Kept for existing imports (Security settings, admin Users, Reset password, tests).
export { PASSWORD_RULES };
export const PasswordChecklist = PasswordStrength;

const STEPS = [
  { title: "About you", fields: ["full_name", "email", "phone", "date_of_birth"] },
  { title: "Your profile", fields: ["address", "city", "occupation", "annual_income", "account_type"] },
  { title: "Security", fields: ["password", "confirm", "terms"] },
];

export default function Register() {
  const nav = useNavigate();
  const toast = useToast();
  const { login } = useAuth();
  const [error, setError] = useState(null);
  const [step, setStep] = useState(0);
  const { register, handleSubmit, watch, trigger, formState: { errors, isSubmitting } } = useForm({
    mode: "onTouched", defaultValues: { account_type: "SAVINGS", country: "IN" } });

  const next = async () => { if (await trigger(STEPS[step].fields)) setStep((s) => s + 1); };

  const onSubmit = async (v) => {
    setError(null);
    try {
      const { confirm, terms, ...body } = v;
      await Auth.register({ ...body, email: body.email.trim(), annual_income: Number(v.annual_income) });
      await login(v.email.trim(), v.password);
      toast.success("Welcome to CBA. Your account has been opened.");
      nav("/app", { replace: true });
    } catch (e) {
      const err = apiError(e);
      setError(err);
      const fields = (err.details || []).map((d) => d.field);
      const s = STEPS.findIndex((st) => st.fields.some((f) => fields.includes(f)));
      if (s >= 0) setStep(s);
    }
  };

  const req = (m) => ({ required: m });
  return (
    <AuthLayout wide title="Open your CBA account" subtitle="Three quick steps. Your first account is opened as soon as you finish."
      eyebrow="New customer registration">
      <ol className="flex items-center gap-2 mb-6" aria-label="Registration progress">
        {STEPS.map((s, i) => (
          <li key={s.title} className="flex-1 flex items-center gap-2 min-w-0">
            <span className={cx("h-7 w-7 shrink-0 rounded-full grid place-items-center text-[12px] font-bold transition-colors",
              i < step ? "bg-gold/15 text-gold-light border border-gold/40" : i === step ? "bg-lime text-ground" : "bg-white/[0.04] text-muted border border-line")}
              aria-current={i === step ? "step" : undefined}>{i < step ? <Check size={14} /> : i + 1}</span>
            <span className={cx("text-[12.5px] font-semibold truncate", i === step ? "text-ink" : "text-muted")}>{s.title}</span>
            {i < STEPS.length - 1 && <span className={cx("h-px flex-1", i < step ? "bg-gold/50" : "bg-line")} />}
          </li>
        ))}
      </ol>
      {error && <ErrorState error={error} className="mb-4" />}
      <form onSubmit={handleSubmit(onSubmit)} noValidate>
        <div className={cx("grid gap-4 sm:grid-cols-2", step !== 0 && "hidden")}>
          <Field label="Full name" htmlFor="full_name" error={errors.full_name?.message} className="sm:col-span-2" required>
            <Input id="full_name" autoComplete="name" invalid={!!errors.full_name} {...register("full_name", { ...req("Enter your full name"), minLength: { value: 2, message: "Too short" } })} />
          </Field>
          <Field label="Email" htmlFor="email" error={errors.email?.message} required>
            <Input id="email" type="email" autoComplete="email" invalid={!!errors.email} {...register("email", { ...req("Enter your email"), pattern: { value: /\S+@\S+\.\S+/, message: "Enter a valid email" } })} />
          </Field>
          <Field label="Mobile number" htmlFor="phone" error={errors.phone?.message} required>
            <Input id="phone" autoComplete="tel" placeholder="0412345678" invalid={!!errors.phone} {...register("phone", { ...req("Enter your mobile number"), pattern: { value: /^\+?[0-9]{10,15}$/, message: "10–15 digits, optional +" } })} />
          </Field>
          <Field label="Date of birth" htmlFor="dob" error={errors.date_of_birth?.message} hint="You must be 18 or older" required>
            <Input id="dob" type="date" invalid={!!errors.date_of_birth} {...register("date_of_birth", req("Enter your date of birth"))} />
          </Field>
        </div>
        <div className={cx("grid gap-4 sm:grid-cols-2", step !== 1 && "hidden")}>
          <Field label="Residential address" htmlFor="address" error={errors.address?.message} className="sm:col-span-2" required>
            <Input id="address" autoComplete="street-address" invalid={!!errors.address} {...register("address", { ...req("Enter your address"), minLength: { value: 5, message: "Too short" } })} />
          </Field>
          <Field label="City" htmlFor="city" error={errors.city?.message} required>
            <Input id="city" invalid={!!errors.city} {...register("city", { ...req("Enter your city"), minLength: { value: 2, message: "Too short" } })} />
          </Field>
          <Field label="Occupation" htmlFor="occupation" error={errors.occupation?.message} required>
            <Input id="occupation" invalid={!!errors.occupation} {...register("occupation", { ...req("Enter your occupation"), minLength: { value: 2, message: "Too short" } })} />
          </Field>
          <Field label="Annual income" htmlFor="income" error={errors.annual_income?.message} hint="Used to check activity matches your profile (demo currency: INR)" required>
            <Input id="income" type="number" min="0" step="1000" invalid={!!errors.annual_income} {...register("annual_income", { ...req("Enter your annual income"), min: { value: 0, message: "Must be 0 or more" } })} />
          </Field>
          <Field label="Account type" htmlFor="account_type">
            <Select id="account_type" {...register("account_type")}><option value="SAVINGS">Savings account</option><option value="CURRENT">Everyday (current) account</option></Select>
          </Field>
          <input type="hidden" {...register("country")} />
        </div>
        <div className={cx("grid gap-4 sm:grid-cols-2", step !== 2 && "hidden")}>
          <Field label="Password" htmlFor="password" error={errors.password?.message} required>
            <PasswordInput id="password" autoComplete="new-password" invalid={!!errors.password} {...register("password", PASSWORD_RULES)} />
          </Field>
          <Field label="Confirm password" htmlFor="confirm" error={errors.confirm?.message} required>
            <PasswordInput id="confirm" autoComplete="new-password" invalid={!!errors.confirm} {...register("confirm", { required: "Confirm your password", validate: (v) => v === watch("password") || "Passwords do not match" })} />
          </Field>
          <div className="sm:col-span-2"><PasswordStrength value={watch("password")} /></div>
          <label className="sm:col-span-2 flex items-start gap-2.5 text-[13px]">
            <input type="checkbox" className="mt-0.5 h-4 w-4 accent-[#C6FF00]" {...register("terms", { required: "Please confirm to continue" })} />
            <span>I understand this is an independent academic demo using synthetic data, not a real Commonwealth Bank of Australia service.
              {errors.terms && <span className="block text-risk-600 text-[12.5px] mt-0.5" role="alert">{errors.terms.message}</span>}</span>
          </label>
        </div>
        <div className="mt-6 flex items-center gap-3">
          {step > 0 && <Button type="button" variant="secondary" icon={ArrowLeft} onClick={() => setStep((s) => s - 1)}>Back</Button>}
          <div className="flex-1" />
          {step < STEPS.length - 1
            ? <Button type="button" variant="primary" onClick={next}>Continue <ArrowRight size={16} /></Button>
            : <Button type="submit" variant="accent" size="lg" loading={isSubmitting}>{isSubmitting ? "Opening your account…" : "Create my account"}</Button>}
        </div>
      </form>
      <p className="mt-5 text-[13.5px] text-muted text-center">Already bank with us? <Link to="/login" className="link">Log on</Link></p>
    </AuthLayout>
  );
}
