import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { KeyRound, LogOut, MonitorSmartphone, ShieldCheck } from "lucide-react";
import { Badge, Button, Card, CardHeader, DataTable, ErrorState, Field, Input, KV, Notice, PageHeader, Skeleton } from "../../components/ui";
import { Auth, Me, Security } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { dateTime } from "../../utils/format";
import { PASSWORD_RULES, PasswordChecklist } from "../public/Register";

export default function SecuritySettings() {
  const toast = useToast();
  const nav = useNavigate();
  const { logout } = useAuth();
  const { data, loading, error, reload } = useAsync(() => Me.security(), []);
  const [err, setErr] = useState(null);
  const { register, handleSubmit, watch, reset, formState: { errors, isSubmitting } } = useForm();
  const change = async (v) => {
    setErr(null);
    try {
      await Auth.changePassword({ current_password: v.current, new_password: v.password });
      reset(); toast.success("Password changed. Please sign in again.");
      await logout(); nav("/login");
    } catch (e) { setErr(apiError(e)); }
  };
  const columns = [
    { key: "created_at", label: "When", render: (e) => dateTime(e.created_at) },
    { key: "success", label: "Result", render: (e) => e.success ? <Badge tone="ok">Signed in</Badge> : <Badge tone="risk">Failed{e.reason ? ` · ${e.reason}` : ""}</Badge> },
    { key: "ip", label: "IP address", render: (e) => <span className="num">{e.ip || "—"}</span> },
    { key: "user_agent", label: "Device", render: (e) => <span className="text-[12px] text-muted line-clamp-1 max-w-[260px] inline-block">{e.user_agent || "—"}</span> },
  ];
  return (
    <>
      <PageHeader eyebrow="Settings" title="Security" subtitle="Review recent sign-ins and keep your password strong." />
      <div className="grid gap-5 lg:grid-cols-[1fr_1.5fr] items-start">
        <Card className="p-5">
          <h3 className="font-semibold flex items-center gap-2 mb-4"><KeyRound size={16} />Change password</h3>
          {err && <ErrorState error={err} className="mb-3" />}
          <form onSubmit={handleSubmit(change)} className="space-y-4" noValidate>
            <Field label="Current password" htmlFor="cur" error={errors.current?.message}><Input id="cur" type="password" autoComplete="current-password" {...register("current", { required: "Required" })} /></Field>
            <Field label="New password" htmlFor="np" error={errors.password?.message}><Input id="np" type="password" autoComplete="new-password" {...register("password", PASSWORD_RULES)} /><PasswordChecklist value={watch("password")} /></Field>
            <Field label="Confirm new password" htmlFor="cp" error={errors.confirm?.message}><Input id="cp" type="password" autoComplete="new-password" {...register("confirm", { validate: (v) => v === watch("password") || "Passwords do not match" })} /></Field>
            <Button type="submit" loading={isSubmitting}>Update password</Button>
            <p className="text-[12px] text-muted">Changing your password signs you out of every session.</p>
          </form>
        </Card>
        <Card>
          <CardHeader title="Sign-in activity" subtitle="Your 15 most recent sign-in attempts" />
          {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading ? <Skeleton className="h-48 m-4" /> : (
            <>
              <div className="px-5 pb-4">
                <KV cols={3} items={[["Last sign-in", dateTime(data.last_login_at)], ["Password last changed", dateTime(data.password_changed_at)], ["Failed attempts since", String(data.failed_logins_since_last_success)]]} />
                {data.failed_logins_since_last_success > 0 && <Notice tone="warn" className="mt-3">There were failed sign-in attempts. If that wasn't you, change your password.</Notice>}
              </div>
              <DataTable columns={columns} rows={data.login_events} dense />
              <div className="flex items-center gap-2 px-5 py-3 text-[12.5px] text-muted border-t border-line"><ShieldCheck size={14} />Accounts lock for 15 minutes after 5 failed attempts.</div>
            </>
          )}
        </Card>
      </div>
      <MySessions />
    </>
  );
}

function MySessions() {
  const toast = useToast();
  const { data, loading, error, reload } = useAsync(() => Security.mySessions(), []);
  const [busy, setBusy] = useState(false);
  const others = (data || []).filter((x) => !x.current).length;
  const signOut = async () => {
    setBusy(true);
    try { const r = await Security.signOutOthers(); toast.success(`Signed out ${r.sessions_revoked} other session(s).`); reload(); }
    catch (e) { toast.error(apiError(e).message); } finally { setBusy(false); }
  };
  return (
    <Card className="mt-5">
      <CardHeader title={<span className="flex items-center gap-2"><MonitorSmartphone size={16} />Active sessions</span>}
        subtitle="Devices signed in to your account. Sessions end after 30 minutes without activity."
        action={others > 0 && <Button size="sm" variant="secondary" icon={LogOut} loading={busy} onClick={signOut}>Sign out other sessions</Button>} />
      {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading ? <Skeleton className="h-24 m-4" /> : (
        <DataTable dense rows={data} empty={<p className="px-5 pb-4 text-[13px] text-muted">No tracked sessions.</p>} columns={[
          { key: "user_agent", label: "Device", render: (r) => <span className="text-[12.5px] line-clamp-1 max-w-[380px]">{r.user_agent || "Unknown"}{r.current && <Badge tone="brand" className="ml-2">This device</Badge>}</span> },
          { key: "ip", label: "IP", render: (r) => <span className="num text-[12.5px]">{r.ip || "—"}</span> },
          { key: "created_at", label: "Signed in", render: (r) => <span className="text-[12.5px]">{dateTime(r.created_at)}</span> },
          { key: "last_seen_at", label: "Last active", render: (r) => <span className="text-[12.5px]">{dateTime(r.last_seen_at)}</span> },
        ]} />
      )}
    </Card>
  );
}
