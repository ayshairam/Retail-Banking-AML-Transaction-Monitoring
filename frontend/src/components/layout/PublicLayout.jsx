import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { ArrowUpRight, Menu, X } from "lucide-react";
import Logo, { BRAND } from "./Logo";
import { useAuth, homeFor } from "../../context/AuthContext";
import { Button, cx } from "../ui";

const LINKS = [["/about", "About"], ["/features", "Platform"], ["/security", "Security & trust"]];

export default function PublicLayout() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const { pathname } = useLocation();
  useEffect(() => { setOpen(false); window.scrollTo(0, 0); }, [pathname]);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 12);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  return (
    <div className="min-h-screen flex flex-col bg-ground">
      <header className={cx("sticky top-0 z-30 transition-[background-color,border-color] duration-300 border-b",
        scrolled || open ? "bg-ground/85 backdrop-blur-xl border-white/[0.06]" : "bg-transparent border-transparent")}>
        <div className="max-w-[1240px] mx-auto px-5 md:px-8 h-[72px] flex items-center gap-10">
          <Link to="/" aria-label="CBA home"><Logo size="sm" /></Link>
          <nav className="hidden md:flex items-center gap-7 text-[13px]">
            {LINKS.map(([to, label]) => (
              <NavLink key={to} to={to} className={({ isActive }) => cx("relative py-1 transition-colors", isActive ? "text-ink after:absolute after:inset-x-0 after:-bottom-0.5 after:h-px after:bg-gold" : "text-ink/60 hover:text-ink")}>{label}</NavLink>
            ))}
          </nav>
          <div className="flex-1" />
          <div className="hidden md:flex items-center gap-2">
            {user ? <Link to={homeFor(user)}><Button size="sm">Open workspace</Button></Link> : (<>
              <Link to="/login"><Button size="sm" variant="ghost">Sign in</Button></Link>
              <Link to="/register"><Button size="sm" className="bg-ink text-ground hover:bg-white font-semibold">Open an account</Button></Link>
            </>)}
          </div>
          <button className="md:hidden h-9 w-9 grid place-items-center rounded-full border border-white/10" onClick={() => setOpen((o) => !o)} aria-label="Menu" aria-expanded={open}>{open ? <X size={18} /> : <Menu size={18} />}</button>
        </div>
        {open && (
          <div className="md:hidden border-t border-white/[0.06] px-5 py-4 space-y-1 animate-fade-in">
            {LINKS.map(([to, label]) => <Link key={to} to={to} className="block py-2.5 text-[15px] text-ink/85">{label}</Link>)}
            <div className="flex gap-2 pt-3">
              {user ? <Link to={homeFor(user)} className="flex-1"><Button className="w-full">Open workspace</Button></Link> : (<>
                <Link to="/login" className="flex-1"><Button variant="secondary" className="w-full">Sign in</Button></Link>
                <Link to="/register" className="flex-1"><Button className="w-full">Open an account</Button></Link>
              </>)}
            </div>
          </div>
        )}
      </header>
      <main className="flex-1"><Outlet /></main>

      {/* Signature full-width lime footer */}
      <footer className="relative overflow-hidden bg-lime text-ground">
        <div className="max-w-[1240px] mx-auto px-5 md:px-8 pt-14 pb-8">
          <div className="grid gap-10 lg:grid-cols-[1.4fr_1fr_1fr_1fr]">
            <div>
              <p className="font-serif text-[34px] md:text-[40px] leading-[1.05] font-semibold max-w-sm">Banking smarter. <span className="italic font-medium">Protecting better.</span></p>
              <p className="mt-4 max-w-sm text-[13.5px] text-ground/70">Premium digital banking with AI-powered financial crime protection.</p>
            </div>
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] mb-3">Platform</p>
              {LINKS.map(([to, l]) => <Link key={to} to={to} className="block py-1 text-[13.5px] text-ground/75 hover:text-ground">{l}</Link>)}
            </div>
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] mb-3">Access</p>
              <Link to="/login" className="block py-1 text-[13.5px] text-ground/75 hover:text-ground">Sign in</Link>
              <Link to="/register" className="block py-1 text-[13.5px] text-ground/75 hover:text-ground">Open an account</Link>
              <Link to="/forgot-password" className="block py-1 text-[13.5px] text-ground/75 hover:text-ground">Reset password</Link>
            </div>
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] mb-3">Project</p>
              <p className="text-[13px] text-ground/75 leading-relaxed">Independent academic demonstration. Not a licensed bank.</p>
              <Link to="/about" className="mt-2 inline-flex items-center gap-1 text-[13px] font-semibold underline underline-offset-4">About the project <ArrowUpRight size={14} /></Link>
            </div>
          </div>
          <div className="mt-12 pt-5 border-t border-ground/15 flex flex-col md:flex-row gap-3 md:items-center justify-between text-[12px] text-ground/70">
            <p className="max-w-3xl">{BRAND.disclaimer} Not a licensed bank.</p>
            <p className="shrink-0">© CBA demo · {BRAND.tagline}</p>
          </div>
        </div>
        <p aria-hidden="true" className="pointer-events-none select-none font-serif font-semibold leading-[0.78] tracking-[-0.02em] text-ground/[0.08] text-[34vw] md:text-[22vw] -mb-[3vw] px-4 whitespace-nowrap">CBA</p>
      </footer>
    </div>
  );
}
