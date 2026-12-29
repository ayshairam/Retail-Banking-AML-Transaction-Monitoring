import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Archive, ArrowLeft, CheckCircle2, Download, History, Pencil, Send, ShieldCheck, Undo2, XCircle } from "lucide-react";
import { SourcesList } from "../../components/AIUnavailable";
import { Badge, Button, Card, ErrorState, Field, KV, Markdown, Modal, Notice, PageHeader, Skeleton, StatusBadge, Textarea } from "../../components/ui";
import { AI } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { dateTime, titleCase } from "../../utils/format";

const STEPS = [["DRAFT", "AI draft"], ["PENDING_REVIEW", "Submitted"], ["APPROVED", "Approved"]];
const BANNER = {
  DRAFT: ["warn", "AI-generated draft: not approved", "Check every figure against the source data, edit if needed, then submit it for approval by a compliance officer."],
  CHANGES_REQUESTED: ["warn", "Changes requested by the reviewer", null],
  PENDING_REVIEW: ["brand", "Waiting for approval", "A compliance officer who did not generate, edit or submit this report must approve it (four-eyes rule)."],
  APPROVED: ["ok", "Approved by a human reviewer", null],
  REJECTED: ["risk", "Rejected by the reviewer", null],
};

function Stepper({ status }) {
  const idx = status === "APPROVED" ? 2 : status === "PENDING_REVIEW" ? 1 : 0;
  const bad = status === "REJECTED" || status === "CHANGES_REQUESTED";
  return (
    <ol className="flex items-center gap-2 text-[12.5px] mb-5 flex-wrap">
      {STEPS.map(([k, l], i) => (
        <li key={k} className="flex items-center gap-2">
          <span className={`h-6 w-6 rounded-full grid place-items-center text-[11px] font-bold ${i <= idx && !(bad && i > 0) ? "bg-gold/10 text-gold-light border border-gold/30" : "bg-line text-muted"}`}>{i + 1}</span>
          <span className={i <= idx ? "font-semibold" : "text-muted"}>{l}</span>
          {i < STEPS.length - 1 && <span className="w-8 h-px bg-line" />}
        </li>
      ))}
      {bad && <Badge tone={status === "REJECTED" ? "risk" : "warn"} className="ml-2">{titleCase(status)}</Badge>}
    </ol>
  );
}

export default function AIReportDetail() {
  const { id } = useParams();
  const toast = useToast();
  const { isCompliance, user } = useAuth();
  const { data: r, loading, error, reload } = useAsync(() => AI.report(id), [id]);
  const [modal, setModal] = useState(null);
  const [notes, setNotes] = useState("");
  const [edited, setEdited] = useState("");
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(null);
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading) return <Skeleton className="h-96" />;
  const content = r.content_reviewed || r.content;
  const status = r.review_status;
  const editable = status === "DRAFT" || status === "CHANGES_REQUESTED";
  const isAuthor = [r.created_by, r.submitted_by, r.last_edited_by].includes(user?.email);
  const reviewable = status === "DRAFT" || status === "PENDING_REVIEW";
  const canReview = isCompliance && reviewable && !isAuthor;
  const notesOk = notes.trim().length >= 5;
  const act = async (key, fn, msg) => { setBusy(key); setErr(null); try { await fn(); toast.success(msg); setModal(null); reload(); } catch (e) { const ae = apiError(e); if (modal) setErr(ae); else toast.error(ae.message); } finally { setBusy(null); } };
  const review = (decision) => notesOk && !busy && act(`review-${decision}`, () => AI.review(r.id, { decision, notes: notes.trim(), edited_content: edited !== content ? edited : undefined }), { APPROVED: "Report approved and locked.", REJECTED: "Report rejected.", CHANGES_REQUESTED: "Returned to the author for changes." }[decision]);
  const download = (fmt) => act(`dl-${fmt}`, () => AI.downloadReport(r.id, fmt), `Downloaded ${fmt.toUpperCase()}.`);
  const open = (m) => { setErr(null); setNotes(""); setEdited(content); setModal(m); };
  const [tone, title, text] = BANNER[status] || BANNER.DRAFT;
  const last = (r.workflow || []).filter((w) => ["APPROVED", "REJECTED", "CHANGES_REQUESTED"].includes(w.action)).at(-1);

  return (
    <>
      <PageHeader back={<Link to="/compliance/reports" className="link text-[13px] inline-flex items-center gap-1 mb-2"><ArrowLeft size={14} />AI reports</Link>}
        eyebrow={titleCase(r.kind)} title={r.title}
        actions={<><StatusBadge status={status} />
          <Button variant="secondary" icon={Download} loading={busy === "dl-pdf"} onClick={() => download("pdf")}>PDF</Button>
          <Button variant="secondary" icon={Download} loading={busy === "dl-md"} onClick={() => download("md")}>Markdown</Button>
          {editable && <Button variant="secondary" icon={Pencil} onClick={() => open("edit")}>Edit</Button>}
          {editable && <Button variant="accent" icon={Send} onClick={() => open("submit")}>Submit for approval</Button>}
          {canReview && <Button icon={ShieldCheck} onClick={() => open("review")}>Review</Button>}
          {isCompliance && reviewable && isAuthor && <Button icon={ShieldCheck} disabled title="Four-eyes rule: another compliance officer or an admin must review a report you generated, edited or submitted.">Review</Button>}
          {isCompliance && status === "APPROVED" && <Button variant="secondary" icon={Archive} loading={busy === "archive"} onClick={() => act("archive", () => AI.archiveReport(r.id), "Archived to report storage.")}>Archive</Button>}</>} />
      <Stepper status={status} />
      <Notice tone={tone} className="mb-5" title={title}>
        {text || (last ? `${last.by_name || last.by} · ${dateTime(last.at)} · ${last.note}` : `${r.reviewed_by || ""} ${r.reviewed_at ? `· ${dateTime(r.reviewed_at)}` : ""} ${r.review_notes ? `· ${r.review_notes}` : ""}`)}
        {reviewable && isCompliance && isAuthor && <p className="mt-1 font-medium">You generated, edited or submitted this report, so you can't approve or reject it yourself (four-eyes rule). Ask another compliance officer or an admin to review it.</p>}
        {status !== "APPROVED" && <p className="mt-1 text-[12px]">Downloads are watermarked "DRAFT - NOT APPROVED" and the report can't be archived until it is approved.</p>}
      </Notice>
      {r.tipping_off_check && (
        <Notice tone={r.tipping_off_check.passed ? "ok" : "risk"} className="mb-5" title={r.tipping_off_check.passed ? "Tipping-off check passed" : "Tipping-off check FAILED"}>
          {r.tipping_off_check.passed ? "The letter does not mention alerts, investigations or suspicion." : `The draft contains: ${r.tipping_off_check.flagged_terms.join(", ")}. Edit before approval; never send as is.`}
        </Notice>
      )}
      <div className="grid gap-5 xl:grid-cols-[1.7fr_1fr] items-start">
        <Card className="p-6">
          <div className="flex gap-2 mb-3">
            {r.edited_by_human && <Badge tone="brand">Edited by a person · v{(r.versions?.length || 0) + 1}</Badge>}
            {r.locked && <Badge tone="ok"><ShieldCheck size={12} />Locked after approval</Badge>}
          </div>
          <Markdown text={content} className="text-[14px]" />
          {r.approved_content_sha256 && <p className="mt-5 text-[11px] text-muted break-all">Approved content SHA-256: {r.approved_content_sha256}</p>}
        </Card>
        <div className="space-y-5">
          <Card className="p-5">
            <h3 className="font-semibold mb-3">Provenance</h3>
            <KV cols={1} items={[["Model", r.model], ["Prompt version", r.prompt_version], ["Techniques", (r.technique || []).join(", ")], ["Latency", r.latency_ms ? `${(r.latency_ms / 1000).toFixed(1)} s` : "—"],
              ["Created", `${dateTime(r.created_at)} by ${r.created_by}`], r.alert_number && ["Alert", <Link to={`/compliance/alerts/${r.alert_id}`} className="link">{r.alert_number}</Link>],
              r.grounding && ["Grounding check", r.grounding.grounded ? <Badge tone="ok"><CheckCircle2 size={12} />All {r.grounding.checked_items} values found in data</Badge> : <Badge tone="warn"><XCircle size={12} />Unverified: {r.grounding.unverified.join(", ")}</Badge>],
              r.archive && ["Archived", <span className="break-all text-[12px]">{r.archive.uri}</span>]]} />
          </Card>
          <Card className="p-5">
            <h3 className="font-semibold mb-3 flex items-center gap-2"><History size={16} />Approval history</h3>
            <ol className="space-y-3 text-[13px]">
              <li><p className="font-medium">Generated by AI</p><p className="text-muted text-[12px]">{r.created_by} · {dateTime(r.created_at)} · {r.model}</p></li>
              {(r.workflow || []).map((w, i) => (
                <li key={i}><p className="font-medium">{titleCase(w.action)}{w.version ? ` (v${w.version})` : ""}</p><p className="text-muted text-[12px]">{w.by_name || w.by} · {dateTime(w.at)}</p>{w.note && <p className="text-[12.5px] mt-0.5">{w.note}</p>}</li>
              ))}
            </ol>
          </Card>
          {r.sources && <Card className="p-5"><SourcesList sources={r.sources} title="Data given to the model" /></Card>}
          {r.prompt && <Card className="p-5"><details><summary className="cursor-pointer font-semibold text-[13.5px]">Prompt sent to the model</summary><pre className="mt-3 text-[11.5px] whitespace-pre-wrap max-h-96 overflow-auto bg-canvas rounded-lg p-3">{r.prompt}</pre></details></Card>}
        </div>
      </div>

      <Modal open={modal === "edit"} onClose={() => setModal(null)} title="Edit draft" size="xl"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button>
          <Button variant="accent" loading={busy === "edit"} disabled={notes.trim().length < 5 || edited.trim() === content.trim()} onClick={() => act("edit", () => AI.editReport(r.id, { content: edited, reason: notes.trim() }), "Draft saved as a new version.")}>Save version</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <Field label="Content" htmlFor="ec"><Textarea id="ec" rows={16} className="font-mono text-[12.5px]" value={edited} onChange={(e) => setEdited(e.target.value)} /></Field>
        <Field label="What did you change and why? (required)" htmlFor="er" className="mt-4"><Textarea id="er" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
        <p className="mt-2 text-[12px] text-muted">Editing a report means you can't approve it yourself later.</p>
      </Modal>

      <Modal open={modal === "submit"} onClose={() => setModal(null)} title="Submit for approval"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button>
          <Button variant="accent" icon={Send} loading={busy === "submit"} onClick={() => act("submit", () => AI.submitReport(r.id, { note: notes.trim() || null }), "Submitted for approval.")}>Submit</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        <p className="text-[13px] text-muted mb-3">A compliance officer who did not work on this report will approve, reject or return it for changes.</p>
        <Field label="Note for the reviewer (optional)" htmlFor="sn"><Textarea id="sn" rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
      </Modal>

      <Modal open={modal === "review"} onClose={() => setModal(null)} title="Review AI draft" size="xl"
        footer={<><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button>
          <Button variant="danger-outline" loading={busy === "review-REJECTED"} disabled={!notesOk || !!busy} onClick={() => review("REJECTED")}>Reject</Button>
          <Button variant="secondary" icon={Undo2} loading={busy === "review-CHANGES_REQUESTED"} disabled={!notesOk || !!busy} onClick={() => review("CHANGES_REQUESTED")}>Request changes</Button>
          <Button variant="accent" loading={busy === "review-APPROVED"} disabled={!notesOk || !!busy} onClick={() => review("APPROVED")}>Approve</Button></>}>
        {err && <ErrorState error={err} className="mb-3" />}
        {r.grounding && !r.grounding.grounded && <Notice tone="warn" className="mb-3" title="Unverified values">The grounding check could not find {r.grounding.unverified.join(", ")} in the source data. Correct them, or explain in at least 20 characters why they are right.</Notice>}
        <Field label="Content (you may correct it before approving; the approved text is locked)" htmlFor="ec2"><Textarea id="ec2" rows={14} className="font-mono text-[12.5px]" value={edited} onChange={(e) => setEdited(e.target.value)} /></Field>
        <Field label="Reviewer notes (required)" htmlFor="rn" className="mt-4"><Textarea id="rn" rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} aria-describedby="rn-hint" /></Field>
        <p id="rn-hint" className={`mt-1.5 text-[12px] ${notesOk ? "text-muted" : "text-warn-700"}`}>{notesOk ? "Your name, the decision and the time are recorded in the audit trail. The original AI draft is kept." : `Write at least 5 characters to enable Approve, Reject or Request changes (${notes.trim().length}/5).`}</p>
      </Modal>
    </>
  );
}
