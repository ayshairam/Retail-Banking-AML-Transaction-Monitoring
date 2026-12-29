import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight, ShieldCheck, Activity, BrainCircuit, Sparkles, Wallet, Send, Receipt, FileText, Lock, ScrollText, Fingerprint, Gauge,
  SlidersHorizontal, Database, Plus, Minus,
} from "lucide-react";
import { Button, cx } from "../../components/ui";
import { GoldMedallion, HeroVault, LayerStack, ShieldPrism, TransferBlocks } from "../../components/GoldArt";

const JOURNEY = [
  ["Transaction", "Customer deposits, withdraws, transfers or pays"],
  ["AML rules", "8 configurable detection rules evaluated before funds move"],
  ["Risk score", "Explainable 0–100 score across 7 components"],
  ["ML prediction", "Random Forest estimates probability of suspicious activity"],
  ["Alert", "Correlated alert with severity, SLA and evidence"],
  ["Investigation", "Analysts review, escalate, clear or confirm"],
  ["AI report", "Local LLM drafts a grounded report; a person approves it"],
  ["Audit trail", "Every decision recorded in a tamper-evident log"],
];

const BANKING = [
  [Wallet, "Accounts & balances", "Savings and current accounts with live balances, held funds and account summaries."],
  [Send, "Transfers & beneficiaries", "Instant transfers between CBA accounts, saved beneficiaries and daily limits."],
  [Receipt, "Bill payments", "Pay utilities, telecom, insurance and card bills from one place."],
  [FileText, "Statements", "Download PDF or CSV statements for any period up to a year."],
];
const AML = [
  [SlidersHorizontal, "Configurable rules", "Large transactions, velocity, structuring, high-risk geography, pass-through, dormant accounts, income mismatch and new-account risk, edited from the UI with full version history."],
  [Gauge, "Explainable risk scoring", "Every score shows how many points came from amount, velocity, geography, customer profile, behaviour, rules and the ML model."],
  [BrainCircuit, "Machine learning", "A supervised classifier, a spending forecast and customer segmentation, with documented, reproducible evaluation."],
  [Sparkles, "Generative AI, human approved", "A local LLM drafts investigation reports and letters from live records. Nothing is final until a second officer approves it."],
];
const SECURITY = [
  [Lock, "Modern password hashing & signed JWT sessions"],
  [Fingerprint, "Lockout after repeated failed sign-ins, idle timeout"],
  [ShieldCheck, "Server-side role-based access control"],
  [ScrollText, "Hash-chained, tamper-evident audit trail"],
  [Activity, "Risky transactions held before funds move"],
  [Database, "Encrypted S3 storage when deployed to AWS"],
];
// Facts about this project, not marketing claims.
const FACTS = [["8", "AML detection rules"], ["7", "risk score components"], ["3", "trained ML models"], ["0", "decisions made by AI alone"]];
const STACK = ["React", "FastAPI", "MongoDB", "scikit-learn", "PySpark", "Ollama", "AWS"];
const FAQ = [
  ["Is this a real bank?", "No. CBA is an independent academic demonstration project. It is not affiliated with or endorsed by Commonwealth Bank of Australia, it is not a licensed bank, and all customers, accounts and transactions are synthetic."],
  ["What happens when I make a payment?", "The payment is validated, scored by eight AML rules and a machine-learning model, and either posted or held for review, all before the balance changes. Every step is written to the audit trail."],
  ["Does AI make decisions about customers?", "No. The local language model only drafts reports and answers questions from records you are allowed to see. A compliance officer who did not write the draft must approve it."],
  ["Who can see risk information?", "Only staff. Customers never see internal risk scores or alerts, and every staff view of a customer record is logged."],
  ["Can I try it?", "Yes. Open a demo customer account, or sign in with a staff account to explore the compliance workspace."],
];

function Faq() {
  const [open, setOpen] = useState(0);
  return (
    <div className="divide-y divide-white/[0.08] border-y border-white/[0.08]">
      {FAQ.map(([q, a], i) => (
        <div key={q}>
          <button type="button" onClick={() => setOpen(open === i ? -1 : i)} aria-expanded={open === i}
            className="w-full flex items-center justify-between gap-6 py-5 text-left text-[15px] text-ink/90 hover:text-ink transition-colors">
            {q}
            <span className={cx("h-7 w-7 shrink-0 rounded-full border grid place-items-center transition-colors", open === i ? "border-lime text-lime" : "border-white/15 text-ink/60")}>
              {open === i ? <Minus size={14} /> : <Plus size={14} />}
            </span>
          </button>
          <div className={cx("grid transition-[grid-template-rows] duration-300", open === i ? "grid-rows-[1fr]" : "grid-rows-[0fr]")}>
            <p className="overflow-hidden text-muted text-[14px] leading-relaxed max-w-2xl pr-10">{open === i && <span className="block pb-5">{a}</span>}</p>
          </div>
        </div>
      ))}
    </div>
  );
}

function SectionHead({ eyebrow, title, accent, sub, center }) {
  return (
    <div className={cx(center && "text-center mx-auto", "max-w-3xl")}>
      {eyebrow && <p className="eyebrow">{eyebrow}</p>}
      <h2 className="mt-3 font-serif font-semibold text-[38px] md:text-[54px] leading-[1.02] tracking-[-0.01em]">
        {title} {accent && <span className="block italic font-medium text-gold-grad">{accent}</span>}
      </h2>
      {sub && <p className={cx("mt-5 text-muted text-[15px] leading-relaxed", center && "mx-auto", "max-w-xl")}>{sub}</p>}
    </div>
  );
}

export default function Landing() {
  return (
    <div className="-mt-[72px]">
      {/* ------------------------------------------------------------ Hero */}
      <section className="relative overflow-hidden pt-[72px] noise">
        <div className="absolute inset-0 bg-[radial-gradient(70%_60%_at_78%_38%,rgba(214,179,106,0.16),transparent_70%)]" aria-hidden="true" />
        <div className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-ground to-transparent" aria-hidden="true" />
        <div className="relative max-w-[1240px] mx-auto px-5 md:px-8 pt-14 md:pt-24 pb-16 md:pb-24 grid gap-10 lg:grid-cols-[1fr_1.1fr] items-center">
          <div className="animate-rise">
            <p className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1 text-[11px] uppercase tracking-[0.16em] text-ink/70">
              <span className="h-1.5 w-1.5 rounded-full bg-lime shadow-[0_0_8px_rgba(198,255,0,.9)]" /> Independent demo · synthetic data
            </p>
            <h1 className="mt-7 font-serif font-semibold text-[48px] sm:text-[64px] lg:text-[78px] leading-[0.96] tracking-[-0.02em]">
              Banking smarter.<br />
              <span className="italic font-medium text-gold-grad">Protecting better.</span>
            </h1>
            <p className="mt-7 text-ink/65 text-[16px] md:text-[17px] max-w-lg leading-relaxed">
              Premium digital banking for customers, and an explainable AML command centre for compliance teams, in one secure platform.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              <Link to="/register"><Button size="lg" icon={ArrowRight} className="flex-row-reverse">Open an account</Button></Link>
              <Link to="/login"><Button size="lg" variant="outline-light">Sign in</Button></Link>
            </div>
          </div>
          <div className="relative animate-rise [animation-delay:.15s]">
            <HeroVault className="w-full h-auto drop-shadow-[0_40px_60px_rgba(0,0,0,0.7)] animate-float-slow" />
          </div>
        </div>
      </section>

      {/* ------------------------------------------------------------ Facts + stack */}
      <section className="max-w-[1240px] mx-auto px-5 md:px-8 pb-20">
        <p className="text-center font-serif text-[30px] md:text-[42px] leading-tight">Every transaction screened <span className="italic text-gold-grad">before it posts.</span></p>
        <div className="mt-12 grid grid-cols-2 md:grid-cols-4 gap-px bg-white/[0.06] rounded-2xl overflow-hidden border border-white/[0.06]">
          {FACTS.map(([n, l]) => (
            <div key={l} className="bg-ground px-6 py-7 text-center">
              <p className="font-serif text-[44px] leading-none text-ink">{n}</p>
              <p className="mt-2 text-[12px] uppercase tracking-[0.14em] text-muted">{l}</p>
            </div>
          ))}
        </div>
        <div className="mt-10 flex flex-wrap justify-center gap-x-10 gap-y-3 text-[15px] font-semibold tracking-wide text-white/25">
          {STACK.map((s) => <span key={s}>{s}</span>)}
        </div>
      </section>

      {/* ------------------------------------------------------------ Steel statement panel */}
      <section className="max-w-[1240px] mx-auto px-5 md:px-8 pb-24">
        <div className="relative overflow-hidden rounded-[22px] panel-steel border border-white/10 px-6 py-16 md:py-24 text-center">
          <div className="absolute inset-0 bg-[radial-gradient(60%_80%_at_50%_0%,rgba(255,255,255,0.12),transparent_60%)]" aria-hidden="true" />
          <p className="relative font-serif text-[32px] md:text-[48px] leading-[1.08] max-w-3xl mx-auto">
            The trusted platform for managing money <span className="italic text-[#DCE6F2]">and protecting it.</span>
          </p>
          <Link to="/features" className="relative inline-block mt-8"><Button variant="outline-light" size="md" className="!bg-white !text-ground hover:!bg-white/90 !border-white font-semibold">Explore the platform</Button></Link>
        </div>
      </section>

      {/* ------------------------------------------------------------ Two product cards */}
      <section className="max-w-[1240px] mx-auto px-5 md:px-8 pb-24">
        <SectionHead center title="Everything your money" accent="needs to move safely." />
        <div className="mt-14 grid gap-5 md:grid-cols-2">
          {[
            ["Transaction banking", "Deposits, withdrawals, transfers and bill payments with real balances, limits and holds, and statements on demand.", "/register", "Open an account", TransferBlocks],
            ["Financial crime protection", "Rules, explainable risk scores, machine learning and human-approved AI reports, working on every transaction.", "/features", "See the AML engine", ShieldPrism],
          ].map(([t, d, to, cta, Art]) => (
            <div key={t} className="group relative overflow-hidden rounded-[20px] border border-white/[0.08] panel-steel-soft p-7 md:p-9 card-hover">
              <h3 className="font-serif text-[30px] font-semibold">{t}</h3>
              <p className="mt-2 text-muted text-[14px] max-w-sm">{d}</p>
              <Link to={to} className="inline-block mt-5"><Button size="sm">{cta}</Button></Link>
              <Art className="mt-6 w-full max-w-[380px] h-auto mx-auto transition-transform duration-700 group-hover:-translate-y-1.5" />
            </div>
          ))}
        </div>
      </section>

      {/* ------------------------------------------------------------ Customer features */}
      <section className="max-w-[1240px] mx-auto px-5 md:px-8 pb-24">
        <SectionHead center eyebrow="For customers" title="Everyday banking," accent="effortlessly managed." />
        <div className="mt-14 grid gap-px sm:grid-cols-2 lg:grid-cols-4 bg-white/[0.06] border border-white/[0.06] rounded-2xl overflow-hidden">
          {BANKING.map(([Icon, t, d]) => (
            <div key={t} className="group bg-ground p-7 text-center transition-colors hover:bg-surface">
              <span className="mx-auto h-14 w-14 rounded-2xl border border-gold/25 bg-gradient-to-b from-gold/[0.12] to-transparent grid place-items-center text-gold-light transition-[box-shadow] group-hover:shadow-[0_0_30px_-6px_rgba(214,179,106,.6)]">
                <Icon size={22} strokeWidth={1.5} />
              </span>
              <h3 className="mt-5 font-semibold text-[15px]">{t}</h3>
              <p className="mt-2 text-muted text-[13px] leading-relaxed">{d}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ------------------------------------------------------------ Photo + journey */}
      <section className="relative">
        <div className="max-w-[1240px] mx-auto px-5 md:px-8 pb-24">
          <div className="relative overflow-hidden rounded-[22px] border border-white/[0.08]">
            <div className="absolute inset-0 landing-photo opacity-60" aria-hidden="true" />
            <div className="absolute inset-0 bg-gradient-to-r from-ground via-ground/90 to-ground/40" aria-hidden="true" />
            <div className="relative grid gap-10 lg:grid-cols-[1fr_0.95fr] items-center p-7 md:p-12">
              <div>
                <p className="eyebrow">How it works</p>
                <h2 className="mt-3 font-serif font-semibold text-[38px] md:text-[52px] leading-[1.02]">See every decision <span className="block italic font-medium text-gold-grad">in one place.</span></h2>
                <p className="mt-5 text-ink/65 max-w-md">From the moment a customer presses pay to the final audit record, every step is explainable and attributable.</p>
                <Link to="/login" className="inline-block mt-8"><Button icon={ArrowRight} className="flex-row-reverse">Sign in to the workspace</Button></Link>
              </div>
              <ol className="rounded-2xl border border-white/10 bg-ground/70 backdrop-blur-md p-5 md:p-6">
                {JOURNEY.map(([t, d], i) => (
                  <li key={t} className="relative flex gap-4 pb-4 last:pb-0">
                    {i < JOURNEY.length - 1 && <span className="absolute left-[13px] top-7 bottom-0 w-px bg-gradient-to-b from-gold/40 to-white/5" />}
                    <span className="relative z-10 h-7 w-7 shrink-0 rounded-full border border-gold/40 bg-ground grid place-items-center text-[11px] font-semibold text-gold-light num">{i + 1}</span>
                    <div><p className="text-ink text-[14px] font-semibold">{t}</p><p className="text-muted text-[12.5px]">{d}</p></div>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>
      </section>

      {/* ------------------------------------------------------------ AML */}
      <section className="max-w-[1240px] mx-auto px-5 md:px-8 pb-24 grid gap-12 lg:grid-cols-[0.85fr_1.15fr] items-start">
        <div className="lg:sticky lg:top-28">
          <SectionHead eyebrow="For compliance teams" title="Intelligent AML," accent="explainable by design." sub="Investigators see why every alert was raised, which data supports it and how the decision was reached." />
          <LayerStack className="mt-8 w-full max-w-[340px] h-auto hidden lg:block" />
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          {AML.map(([Icon, t, d]) => (
            <div key={t} className="rounded-2xl border border-white/[0.08] bg-surface p-6 card-hover">
              <Icon size={22} strokeWidth={1.5} className="text-gold-light" />
              <h3 className="mt-4 font-semibold text-[16px]">{t}</h3>
              <p className="mt-2 text-muted text-[13.5px] leading-relaxed">{d}</p>
            </div>
          ))}
          <div className="sm:col-span-2 rounded-2xl border border-white/[0.08] panel-steel-soft p-6 flex flex-col md:flex-row md:items-center gap-6">
            <GoldMedallion className="w-40 h-auto shrink-0 mx-auto md:mx-0" />
            <div>
              <h3 className="font-serif text-[26px] font-semibold">Security is the default, <span className="italic text-gold-grad">not an add-on.</span></h3>
              <ul className="mt-4 grid gap-2.5 sm:grid-cols-2">
                {SECURITY.map(([Icon, t]) => (
                  <li key={t} className="flex items-center gap-2.5 text-[13px] text-ink/80"><Icon size={15} className="text-gold shrink-0" />{t}</li>
                ))}
              </ul>
              <Link to="/security" className="link inline-flex items-center gap-1 mt-5 text-[13.5px]">Read about our controls <ArrowRight size={14} /></Link>
            </div>
          </div>
        </div>
      </section>

      {/* ------------------------------------------------------------ FAQ */}
      <section className="max-w-[880px] mx-auto px-5 md:px-8 pb-24">
        <SectionHead center title="Frequently asked" accent="questions." />
        <div className="mt-12"><Faq /></div>
      </section>

      {/* ------------------------------------------------------------ Closing CTA */}
      <section className="relative overflow-hidden border-t border-white/[0.06]">
        <div className="absolute inset-0 grid-bg opacity-60 [mask-image:radial-gradient(60%_70%_at_50%_50%,black,transparent)]" aria-hidden="true" />
        <div className="relative max-w-[1240px] mx-auto px-5 md:px-8 py-24 md:py-32 text-center">
          <h2 className="font-serif font-semibold text-[42px] md:text-[64px] leading-[1]">Banking that moves <span className="block italic font-medium text-gold-grad">as safely as it moves fast.</span></h2>
          <p className="mt-6 text-muted max-w-lg mx-auto">Open a demo customer account, or sign in to the compliance workspace with a staff account.</p>
          <div className="mt-9 flex flex-wrap justify-center gap-3">
            <Link to="/register"><Button size="lg">Open an account</Button></Link>
            <Link to="/login"><Button size="lg" variant="outline-light">Sign in</Button></Link>
          </div>
        </div>
      </section>
    </div>
  );
}
