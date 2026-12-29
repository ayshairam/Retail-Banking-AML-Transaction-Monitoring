import { LogoMark } from "./layout/Logo";

/* Full-screen branded loading state used for route chunks and session checks. */
export function BrandLoader({ label = "Loading…" }) {
  return (
    <div className="min-h-[60vh] flex flex-col items-center justify-center gap-4" role="status" aria-live="polite">
      <span className="relative">
        <span className="absolute inset-0 rounded-xl bg-brand-500/30 animate-ping" aria-hidden="true" />
        <LogoMark size={44} />
      </span>
      <p className="text-[13px] text-muted">{label}</p>
    </div>
  );
}
