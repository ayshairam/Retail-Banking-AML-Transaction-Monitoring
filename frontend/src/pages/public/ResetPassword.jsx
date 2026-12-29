import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import AuthLayout from "./AuthLayout";
import { Button, ErrorState, Field, Notice } from "../../components/ui";
import { PasswordInput } from "../../components/PasswordInput";
import { PASSWORD_RULES, PasswordStrength } from "../../components/PasswordStrength";
import { Auth } from "../../api/services";
import { apiError } from "../../api/client";
import { useToast } from "../../context/ToastContext";

export default function ResetPassword() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const nav = useNavigate();
  const toast = useToast();
  const [error, setError] = useState(null);
  const { register, handleSubmit, watch, formState: { errors, isSubmitting } } = useForm();
  const onSubmit = async ({ password }) => {
    setError(null);
    try {
      await Auth.reset(token, password);
      toast.success("Password updated. Please log on with your new password.");
      nav("/login", { replace: true });
    } catch (e) { setError(apiError(e)); }
  };
  return (
    <AuthLayout title="Choose a new password" subtitle="Reset links expire after 30 minutes and can only be used once. All other sessions are signed out." eyebrow="Account recovery">
      {!token ? <Notice tone="risk">This page needs a reset link. <Link to="/forgot-password" className="link">Request a new one</Link>.</Notice> : (<>
        {error && <ErrorState error={error} className="mb-4" />}
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <Field label="New password" htmlFor="pw" error={errors.password?.message}>
            <PasswordInput id="pw" autoComplete="new-password" invalid={!!errors.password} {...register("password", PASSWORD_RULES)} />
            <PasswordStrength value={watch("password")} />
          </Field>
          <Field label="Confirm new password" htmlFor="pw2" error={errors.confirm?.message}>
            <PasswordInput id="pw2" autoComplete="new-password" invalid={!!errors.confirm} {...register("confirm", { validate: (v) => v === watch("password") || "Passwords do not match" })} />
          </Field>
          <Button type="submit" variant="accent" className="w-full" size="lg" loading={isSubmitting}>Update password</Button>
        </form>
      </>)}
    </AuthLayout>
  );
}
