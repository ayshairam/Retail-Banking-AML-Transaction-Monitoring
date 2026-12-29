import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, Lock, Mail } from "lucide-react";
import AuthLayout from "./AuthLayout";
import { Button, ErrorState, Field, Input, Notice } from "../../components/ui";
import { PasswordInput } from "../../components/PasswordInput";
import { useAuth, homeFor } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { apiError } from "../../api/client";

export default function Login() {
  const { login, sessionMessage } = useAuth();
  const toast = useToast();
  const nav = useNavigate();
  const loc = useLocation();
  const [error, setError] = useState(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm();

  const onSubmit = async ({ email, password }) => {
    setError(null);
    try {
      const user = await login(email.trim(), password);
      toast.success(`Signed in. Welcome back, ${user.full_name.split(" ")[0]}.`);
      const from = loc.state?.from;
      const home = homeFor(user);
      nav(from && from.startsWith(home) ? from : home, { replace: true });
    } catch (e) {
      setError(apiError(e));
    }
  };

  return (
    <AuthLayout title="Log on to CBA" subtitle="Customers and bank staff sign in here with their registered email.">
      {sessionMessage && !error && <Notice tone="warn" className="mb-4">{sessionMessage}</Notice>}
      {error && <ErrorState error={error} className="mb-4" />}
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <Field label="Email address" htmlFor="email" error={errors.email?.message}>
          <div className="relative">
            <Mail size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <Input id="email" type="email" autoComplete="email" className="pl-9 h-11" placeholder="you@example.com" invalid={!!errors.email}
              {...register("email", { required: "Enter your email address", pattern: { value: /\S+@\S+\.\S+/, message: "Enter a valid email" } })} />
          </div>
        </Field>
        <Field label="Password" htmlFor="password" error={errors.password?.message}>
          <PasswordInput id="password" autoComplete="current-password" className="pr-10 h-11" invalid={!!errors.password}
            {...register("password", { required: "Enter your password" })} />
        </Field>
        <div className="flex items-center justify-between text-[13px]">
          <span className="inline-flex items-center gap-1.5 text-muted"><Lock size={13} />Encrypted session</span>
          <Link to="/forgot-password" className="link">Forgot password?</Link>
        </div>
        <Button type="submit" variant="accent" className="w-full" size="lg" loading={isSubmitting}>
          {isSubmitting ? "Signing in…" : <>Log on <ArrowRight size={17} /></>}
        </Button>
      </form>
      <div className="mt-6 rounded-full bg-white/[0.03] border border-line px-5 py-3 text-[13.5px] flex items-center justify-between gap-3">
        <span className="text-muted">New to CBA?</span>
        <Link to="/register" className="link">Open an account</Link>
      </div>
    </AuthLayout>
  );
}
