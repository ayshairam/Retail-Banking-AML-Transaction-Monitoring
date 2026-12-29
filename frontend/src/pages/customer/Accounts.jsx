import { useState } from "react";
import { Plus } from "lucide-react";
import { AccountCard } from "../../components/banking";
import { Button, ErrorState, Field, Modal, PageHeader, Select, Skeleton } from "../../components/ui";
import { Accounts as AccountsApi } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { money } from "../../utils/format";

export default function Accounts() {
  const toast = useToast();
  const { data, loading, error, reload } = useAsync(() => AccountsApi.list(), []);
  const [open, setOpen] = useState(false);
  const [type, setType] = useState("SAVINGS");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);

  const submit = async () => {
    setBusy(true); setErr(null);
    try {
      const a = await AccountsApi.open(type);
      toast.success(`Account ${a.account_number} opened.`);
      setOpen(false); reload();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  const total = (data || []).reduce((s, a) => s + a.balance, 0);
  return (
    <>
      <PageHeader eyebrow="Accounts" title="Account overview" subtitle={data ? `Combined balance ${money(total)}` : undefined}
        actions={<Button icon={Plus} onClick={() => setOpen(true)} disabled={(data || []).filter((a) => a.status !== "CLOSED").length >= 4}>Open account</Button>} />
      {error ? <ErrorState error={error} onRetry={reload} /> : loading ? <Skeleton className="h-40" /> : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{data.map((a) => <AccountCard key={a.id} a={a} to={`/app/accounts/${a.id}`} />)}</div>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Open a new account"
        footer={<><Button variant="secondary" onClick={() => setOpen(false)}>Cancel</Button><Button onClick={submit} loading={busy}>Open account</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <Field label="Account type" htmlFor="t"><Select id="t" value={type} onChange={(e) => setType(e.target.value)}><option value="SAVINGS">Savings (3.5% p.a.)</option><option value="CURRENT">Current (no interest)</option></Select></Field>
        <p className="text-[12.5px] text-muted mt-3">New accounts open with a zero balance. You can hold up to four accounts.</p>
      </Modal>
    </>
  );
}
