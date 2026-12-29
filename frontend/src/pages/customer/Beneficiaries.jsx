import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { Pencil, Plus, Send, Trash2, Users } from "lucide-react";
import { Button, Card, DataTable, EmptyState, ErrorState, Field, Input, Modal, PageHeader, Skeleton } from "../../components/ui";
import { Beneficiaries as Api } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { date } from "../../utils/format";

export default function Beneficiaries() {
  const toast = useToast();
  const { data, loading, error, reload } = useAsync(() => Api.list(), []);
  const [modal, setModal] = useState(null); // {mode:'add'|'edit'|'delete', b}
  const [err, setErr] = useState(null);
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm();
  const openAdd = () => { reset({ account_number: "", nickname: "" }); setErr(null); setModal({ mode: "add" }); };
  const openEdit = (b) => { reset({ nickname: b.nickname }); setErr(null); setModal({ mode: "edit", b }); };
  const submit = async (v) => {
    setErr(null);
    try {
      if (modal.mode === "add") { await Api.add(v); toast.success("Beneficiary added."); }
      else { await Api.rename(modal.b.id, v.nickname); toast.success("Beneficiary renamed."); }
      setModal(null); reload();
    } catch (e) { setErr(apiError(e)); }
  };
  const remove = async () => {
    try { await Api.remove(modal.b.id); toast.success("Beneficiary removed."); setModal(null); reload(); } catch (e) { setErr(apiError(e)); }
  };
  const columns = [
    { key: "nickname", label: "Nickname", render: (b) => <span className="font-medium">{b.nickname}</span> },
    { key: "holder_name", label: "Account holder", render: (b) => b.holder_name || "—" },
    { key: "account_number", label: "Account", render: (b) => <span className="num">{b.account_number}</span> },
    { key: "created_at", label: "Added", render: (b) => date(b.created_at) },
    { key: "actions", label: "", align: "right", render: (b) => (
      <div className="flex justify-end gap-1">
        <Link to={`/app/transfer?to=${b.account_number}`}><Button size="sm" variant="secondary" icon={Send}>Pay</Button></Link>
        <Button size="sm" variant="ghost" icon={Pencil} onClick={() => openEdit(b)} aria-label={`Rename ${b.nickname}`} />
        <Button size="sm" variant="ghost" icon={Trash2} onClick={() => { setErr(null); setModal({ mode: "delete", b }); }} aria-label={`Remove ${b.nickname}`} />
      </div>) },
  ];
  return (
    <>
      <PageHeader eyebrow="Move money" title="Payees and beneficiaries" subtitle="Saved CBA accounts you transfer to regularly." actions={<Button icon={Plus} onClick={openAdd}>Add payee</Button>} />
      <Card>
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading ? <Skeleton className="h-40 m-4" /> :
          <DataTable columns={columns} rows={data} empty={<EmptyState icon={Users} title="No beneficiaries yet" message="Add one here, or tick “Save as beneficiary” when you make a transfer." action={<Button icon={Plus} onClick={openAdd}>Add beneficiary</Button>} />} />}
      </Card>
      <Modal open={modal?.mode === "add" || modal?.mode === "edit"} onClose={() => setModal(null)} title={modal?.mode === "add" ? "Add beneficiary" : "Rename beneficiary"}
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button onClick={handleSubmit(submit)} loading={isSubmitting}>Save</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <form className="space-y-4" onSubmit={handleSubmit(submit)}>
          {modal?.mode === "add" && (
            <Field label="Account number" htmlFor="an" error={errors.account_number?.message} hint="We'll check the account exists before saving.">
              <Input id="an" inputMode="numeric" maxLength={12} invalid={!!errors.account_number} {...register("account_number", { required: "Required", pattern: { value: /^\d{12}$/, message: "12 digits" } })} />
            </Field>
          )}
          <Field label="Nickname" htmlFor="nn" error={errors.nickname?.message}>
            <Input id="nn" maxLength={50} invalid={!!errors.nickname} {...register("nickname", { required: "Required" })} />
          </Field>
        </form>
      </Modal>
      <Modal open={modal?.mode === "delete"} onClose={() => setModal(null)} title="Remove beneficiary" size="sm"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button variant="danger" onClick={remove}>Remove</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <p className="text-[14px]">Remove <b>{modal?.b?.nickname}</b> ({modal?.b?.account_number})? Past transfers are not affected.</p>
      </Modal>
    </>
  );
}
