import { useState } from "react";
import { LogOut, Pencil, Search, UserPlus, UserX } from "lucide-react";
import { Badge, Button, Card, DataTable, ErrorState, Field, Input, Modal, PageHeader, Pagination, Select, Skeleton } from "../../components/ui";
import { Admin, Security } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { dateTime, titleCase } from "../../utils/format";
import { PasswordChecklist } from "../public/Register";

const ROLES = ["EMPLOYEE", "COMPLIANCE_OFFICER", "ADMIN"];
export default function Users() {
  const toast = useToast();
  const { user: me } = useAuth();
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState({ q: "", role: "", page: 1 });
  const { data, loading, error, reload } = useAsync(() => Admin.users({ q: filter.q || undefined, role: filter.role || undefined, page: filter.page, page_size: 20 }), [filter]);
  const [modal, setModal] = useState(null);
  const [form, setForm] = useState({});
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const run = async (fn, msg) => { setBusy(true); setErr(null); try { await fn(); toast.success(msg); setModal(null); reload(); } catch (e) { setErr(apiError(e)); } finally { setBusy(false); } };
  return (
    <>
      <PageHeader eyebrow="Administration" title="Users & roles" subtitle="Create staff accounts and manage roles. Customers register themselves; you can disable any login here."
        actions={<Button icon={UserPlus} onClick={() => { setErr(null); setForm({ full_name: "", email: "", role: "EMPLOYEE", password: "" }); setModal({ mode: "create" }); }}>New staff user</Button>} />
      <Card>
        <form className="flex flex-wrap gap-2 p-4 border-b border-line" onSubmit={(e) => { e.preventDefault(); setFilter({ ...filter, q: q.trim(), page: 1 }); }}>
          <div className="relative flex-1 min-w-[220px]"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" /><Input className="pl-9" placeholder="Name or email" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search users" /></div>
          <Select className="w-auto" value={filter.role} onChange={(e) => setFilter({ ...filter, role: e.target.value, page: 1 })} aria-label="Role"><option value="">All roles</option>{["CUSTOMER", ...ROLES].map((r) => <option key={r} value={r}>{titleCase(r)}</option>)}</Select>
          <Button type="submit" variant="secondary">Search</Button>
        </form>
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading && !data ? <Skeleton className="h-80 m-4" /> : (
          <>
            <DataTable rows={data.items} columns={[
              { key: "full_name", label: "Name", render: (u) => <div><p className="font-medium">{u.full_name}{u.id === me.id && <Badge tone="brand" className="ml-2">You</Badge>}</p><p className="text-[12px] text-muted">{u.email}</p></div> },
              { key: "role", label: "Role", render: (u) => <Badge tone={u.role === "ADMIN" ? "navy" : u.role === "CUSTOMER" ? "neutral" : "brand"}>{titleCase(u.role)}</Badge> },
              { key: "is_active", label: "Status", render: (u) => <Badge tone={u.is_active ? "ok" : "risk"} dot>{u.is_active ? "Active" : "Disabled"}</Badge> },
              { key: "last_login_at", label: "Last sign-in", render: (u) => <span className="text-[12.5px]">{dateTime(u.last_login_at)}</span> },
              { key: "act", label: "", align: "right", render: (u) => u.id === me.id ? null : <div className="flex justify-end gap-1">
                {u.role !== "CUSTOMER" && <Button size="sm" variant="ghost" icon={Pencil} aria-label={`Edit ${u.full_name}`} onClick={() => { setErr(null); setForm({ full_name: u.full_name, role: u.role, is_active: u.is_active }); setModal({ mode: "edit", u }); }} />}
                <Button size="sm" variant="ghost" icon={LogOut} aria-label={`Sign ${u.full_name} out everywhere`} title="Sign out of all sessions"
                  onClick={async () => { try { const r = await Security.signOutEverywhere(u.id); toast.success(`${u.full_name} was signed out (${r.sessions_revoked} active session${r.sessions_revoked === 1 ? "" : "s"}).`); } catch (e) { toast.error(apiError(e).message); } }} />
                {u.is_active ? <Button size="sm" variant="ghost" icon={UserX} aria-label={`Disable ${u.full_name}`} onClick={() => { setErr(null); setModal({ mode: "disable", u }); }} />
                  : <Button size="sm" variant="secondary" onClick={() => run(() => Admin.updateUser(u.id, { is_active: true }), "User re-enabled.")}>Enable</Button>}</div> },
            ]} />
            <Pagination page={data.page} pages={data.pages} total={data.total} pageSize={20} onChange={(p) => setFilter({ ...filter, page: p })} />
          </>
        )}
      </Card>
      <Modal open={modal?.mode === "create"} onClose={() => setModal(null)} title="New staff user"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy} onClick={() => run(() => Admin.createUser(form), "Staff user created.")}>Create</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <div className="grid gap-4">
          <Field label="Full name" htmlFor="fn"><Input id="fn" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></Field>
          <Field label="Email" htmlFor="em"><Input id="em" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
          <Field label="Role" htmlFor="rl"><Select id="rl" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>{ROLES.map((r) => <option key={r} value={r}>{titleCase(r)}</option>)}</Select></Field>
          <Field label="Temporary password" htmlFor="pw" hint="Share it securely; ask the user to change it after first sign-in."><Input id="pw" type="password" autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /><PasswordChecklist value={form.password} /></Field>
        </div>
      </Modal>
      <Modal open={modal?.mode === "edit"} onClose={() => setModal(null)} title={`Edit ${modal?.u?.email}`}
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button loading={busy} onClick={() => run(() => Admin.updateUser(modal.u.id, { full_name: form.full_name, role: form.role }), "User updated.")}>Save</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <div className="grid gap-4">
          <Field label="Full name" htmlFor="efn"><Input id="efn" value={form.full_name || ""} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></Field>
          <Field label="Role" htmlFor="erl" hint="Role changes sign the user out of existing sessions."><Select id="erl" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>{ROLES.map((r) => <option key={r} value={r}>{titleCase(r)}</option>)}</Select></Field>
        </div>
      </Modal>
      <Modal open={modal?.mode === "disable"} onClose={() => setModal(null)} title="Disable user" size="sm"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button variant="danger" loading={busy} onClick={() => run(() => Admin.deactivateUser(modal.u.id), "User disabled.")}>Disable</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <p className="text-[14px]">Disable <b>{modal?.u?.full_name}</b>? They are signed out immediately and cannot sign in. Records are kept; you can re-enable them later.</p>
      </Modal>
    </>
  );
}
