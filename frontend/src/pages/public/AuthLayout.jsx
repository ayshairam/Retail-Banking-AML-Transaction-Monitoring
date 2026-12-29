import { Link } from "react-router-dom";
import { Fingerprint, LineChart, ShieldCheck } from "lucide-react";
import Logo, { BRAND } from "../../components/layout/Logo";
import { cx, Disclaimer } from "../../components/ui";

/* Full-screen authentication layout. The team's building photograph (/images/cba-building-login.png)
   fills the screen under a deep black gradient; the form sits on a dark panel on the right. */
const POINTS = [
  [LineChart, "Intelligent insights", "Spending patterns, forecasts and savings tips from your own activity."],
  [ShieldCheck, "Protected by AML monitoring", "Every transaction is risk-scored before it posts."],
  [Fingerprint, "Secure by design", "Hashed passwords, signed sessions and role-based access."],
];

export default function AuthLayout({ title, subtitle, children, wide, eyebrow }) {
  return (
    <div className="relative min-h-screen auth-photo bg-ground">
      <div className="absolute inset-0 bg-gradient-to-b from-ground/80 via-ground/55 to-ground lg:bg-gradient-to-r lg:from-ground/90 lg:via-ground/60 lg:to-ground" aria-hidden="true" />
      <div className="absolute inset-0 bg-[radial-gradient(50%_60%_at_25%_70%,rgba(214,179,106,0.14),transparent_70%)]" aria-hidden="true" />

      <div className="relative z-10 min-h-screen flex flex-col lg:flex-row">
        <section className="flex flex-col justify-between px-6 pt-6 pb-8 lg:p-12 xl:p-14 lg:flex-1 text-ink">
          <Link to="/" className="inline-flex w-max" aria-label="CBA home"><Logo size="md" /></Link>
          <div className="hidden lg:block max-w-xl animate-rise">
            <p className="eyebrow">{BRAND.tagline}</p>
            <h2 className="mt-5 font-serif font-semibold text-[60px] xl:text-[68px] leading-[0.98] tracking-[-0.02em]">
              Welcome to <span className="italic font-medium text-gold-grad">smarter banking.</span>
            </h2>
            <p className="mt-6 text-[16px] text-ink/70 max-w-md leading-relaxed">Intelligent banking, seamless financial management and advanced security, in one place.</p>
            <ul className="mt-10 grid gap-px max-w-md rounded-2xl overflow-hidden border border-white/10 bg-white/[0.06]">
              {POINTS.map(([I, t, d]) => (
                <li key={t} className="flex gap-4 bg-ground/80 backdrop-blur-md px-5 py-4">
                  <span className="h-9 w-9 shrink-0 rounded-full border border-gold/30 bg-gold/[0.08] text-gold-light grid place-items-center"><I size={16} strokeWidth={1.6} /></span>
                  <span><span className="block text-[14px] font-semibold">{t}</span><span className="block text-[12.5px] text-muted">{d}</span></span>
                </li>
              ))}
            </ul>
          </div>
          <div className="lg:hidden mt-16 sm:mt-28">
            <p className="eyebrow">{BRAND.tagline}</p>
            <h2 className="mt-2 font-serif font-semibold text-[38px] leading-[1.02]">Welcome to <span className="italic text-gold-grad">smarter banking.</span></h2>
          </div>
          <Disclaimer className="hidden lg:block max-w-md" />
        </section>

        <section className="flex items-start lg:items-center justify-center px-4 pb-10 lg:p-10 lg:w-[560px] xl:w-[600px] shrink-0">
          <div className={cx("glass-panel w-full rounded-[22px] p-6 sm:p-9 animate-rise relative overflow-hidden", wide ? "max-w-[580px]" : "max-w-[460px]")}>
            <div className="absolute inset-x-8 top-0 gold-rule" aria-hidden="true" />
            <p className="eyebrow">{eyebrow || "CBA · Commonwealth Bank Australia"}</p>
            <h1 className="mt-3 font-serif text-[38px] font-semibold leading-[1.02]">{title}</h1>
            {subtitle && <p className="text-muted mt-2 text-[13.5px]">{subtitle}</p>}
            <div className="mt-7">{children}</div>
            <div className="mt-7 pt-5 border-t border-line">
              <Disclaimer />
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
