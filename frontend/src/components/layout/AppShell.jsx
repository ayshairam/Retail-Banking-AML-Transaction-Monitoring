import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Bell, LogOut, Menu, X, ChevronDown, UserCog, ShieldCheck } from "lucide-react";
import Logo, { BRAND } from "./Logo";
import { CUSTOMER_NAV, STAFF_NAV } from "./nav";
import { useAuth } from "../../context/AuthContext";
import { Me } from "../../api/services";
import { cx, Disclaimer } from "../ui";
import { titleCase } from "../../utils/format";

const ROLE_LABEL = { CUSTOMER: "Personal banking", EMPLOYEE: "AML analyst", COMPLIANCE_OFFICER: "Compliance officer", ADMIN: "Administrator" };

function Sidebar({ nav, role, onNavigate }) {
  return (
    <nav className="flex-1 overflow-y-auto sidebar-scroll px-3 pb-6" aria-label="Main">
      {nav.filter((s) => !s.roles || s.roles.includes(role)).map((s) => (
        <div key={s.section} className="mt-5">
          <p className="px-3 mb-2 text-[9.5px] font-semibold uppercase tracking-[0.22em] text-gold/60">{s.section}</p>
          {s.items.filter((i) => !i.roles || i.roles.includes(role)).map((i) => (
            <NavLink key={i.to} to={i.to} end={i.end} onClick={onNavigate}
              className={({ isActive }) => cx("group relative flex items-center gap-3 rounded-lg px-3 py-[7px] text-[13px] font-medium transition-all duration-200",
                isActive ? "bg-gradient-to-r from-gold/[0.14] to-transparent text-ink" : "text-white/55 hover:text-ink hover:bg-white/[0.035]")}>
              {({ isActive }) => (<>
                {isActive && <span className="absolute left-0 top-1.5 bottom-1.5 w-[2px] rounded-r bg-gradient-to-b from-gold-light to-gold-deep shadow-[0_0_10px_rgba(214,179,106,.7)]" />}
                <i.icon size={16} strokeWidth={1.75} className={isActive ? "text-gold-light" : "text-white/40 group-hover:text-white/75"} />
                {i.label}
              </>)}
            </NavLink>
          ))}
        </div>
      ))}
    </nav>
  );
}

export default function AppShell({ variant }) {
  const { user, logout } = useAuth();
  const staff = variant !== "customer";
  const nav = staff ? STAFF_NAV : CUSTOMER_NAV;
  const [open, setOpen] = useState(false);
  const [menu, setMenu] = useState(false);
  const [unread, setUnread] = useState(0);
  const location = useLocation();
  const navigate = useNavigate();
  const notifPath = staff ? "/compliance/notifications" : "/app/notifications";

  useEffect(() => {
    let alive = true;
    const load = () => Me.notifications({ unread_only: true, page_size: 1 }).then((r) => alive && setUnread(r.unread)).catch(() => {});
    load();
    const t = setInterval(load, 30000);
    return () => { alive = false; clearInterval(t); };
  }, [location.pathname]);
  useEffect(() => { setMenu(false); }, [location.pathname]);

  const doLogout = async () => { await logout(); navigate("/login"); };
  const initials = user.full_name.split(" ").map((p) => p[0]).slice(0, 2).join("");

  return (
    <div className="min-h-screen lg:pl-[256px] flex flex-col">
      <aside className={cx("fixed inset-y-0 left-0 z-40 w-[256px] flex flex-col transition-transform duration-300 lg:translate-x-0 border-r border-white/[0.06]",
        "bg-[linear-gradient(180deg,#0D0E11_0%,#08090A_100%)]", open ? "translate-x-0 shadow-glass" : "-translate-x-full")}>
        <div className="h-[72px] flex items-center justify-between px-5 border-b border-white/[0.06]">
          <Link to={staff ? "/compliance" : "/app"} aria-label="Home"><Logo light size="sm" /></Link>
          <button className="lg:hidden text-white/60" onClick={() => setOpen(false)} aria-label="Close menu"><X size={20} /></button>
        </div>
        <div className="px-5 pt-4">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-gold/25 bg-gold/[0.07] px-2.5 py-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-gold-light">
            {staff ? <ShieldCheck size={11} /> : <span className="h-1.5 w-1.5 rounded-full bg-lime" />}
            {staff ? "Financial crime workspace" : "Personal banking"}
          </span>
        </div>
        <Sidebar nav={nav} role={user.role} onNavigate={() => setOpen(false)} />
        <div className="border-t border-white/[0.06] px-5 py-4">
          <p className="font-serif italic text-[15px] text-gold-light">{BRAND.tagline}</p>
          <p className="mt-1 text-[10.5px] leading-snug text-white/35">Independent demo · not affiliated with Commonwealth Bank of Australia</p>
        </div>
      </aside>
      {open && <div className="fixed inset-0 z-30 bg-black/70 backdrop-blur-sm lg:hidden" onClick={() => setOpen(false)} />}

      <header className="sticky top-0 z-20 h-[72px] bg-ground/80 backdrop-blur-xl border-b border-white/[0.06] flex items-center gap-3 px-4 md:px-8">
        <button className="lg:hidden h-9 w-9 grid place-items-center rounded-full border border-white/10 text-ink/80" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={18} /></button>
        <div className="lg:hidden"><Logo size="sm" sub={false} /></div>
        <div className="hidden lg:flex items-center gap-2.5 text-[11px] uppercase tracking-[0.18em] text-muted">
          <span className="h-1.5 w-1.5 rounded-full bg-lime shadow-[0_0_8px_rgba(198,255,0,.8)]" />
          {staff ? "AML & financial crime intelligence" : "CBA personal banking"}
        </div>
        <div className="flex-1" />
        <span className="hidden md:inline-flex rounded-full border border-gold/30 bg-gold/[0.06] px-2.5 py-1 text-[9.5px] font-semibold tracking-[0.16em] text-gold-light" title={BRAND.disclaimer}>DEMO · SYNTHETIC DATA</span>
        <Link to={notifPath} className="relative h-9 w-9 grid place-items-center rounded-full border border-white/10 hover:border-white/25 hover:bg-white/[0.04] text-ink/75 transition-colors" aria-label={`Notifications, ${unread} unread`}>
          <Bell size={16} />
          {unread > 0 && <span className="absolute -top-1 -right-1 min-w-[17px] h-[17px] rounded-full bg-risk text-white text-[10px] font-bold grid place-items-center px-1 num ring-2 ring-ground">{unread > 99 ? "99+" : unread}</span>}
        </Link>
        <div className="relative">
          <button onClick={() => setMenu((m) => !m)} className="flex items-center gap-2.5 rounded-full pl-1 pr-2.5 py-1 border border-transparent hover:border-white/10 hover:bg-white/[0.03] transition-colors" aria-haspopup="menu" aria-expanded={menu}>
            <span className="h-8 w-8 rounded-full grid place-items-center text-[12px] font-semibold text-ground bg-gradient-to-br from-gold-light via-gold to-gold-deep">{initials}</span>
            <span className="hidden sm:block text-left leading-tight">
              <span className="block text-[13px] font-semibold">{user.full_name}</span>
              <span className="block text-[11.5px] text-muted">{ROLE_LABEL[user.role] || titleCase(user.role)}</span>
            </span>
            <ChevronDown size={15} className="text-muted" />
          </button>
          {menu && (
            <div className="absolute right-0 mt-2 w-56 card shadow-lift py-1.5 animate-fade-in" role="menu">
              <div className="px-3.5 py-2 border-b border-line mb-1"><p className="text-[12.5px] font-semibold truncate">{user.email}</p><p className="text-[11.5px] text-muted">{ROLE_LABEL[user.role]}</p></div>
              <Link to={staff ? "/compliance/security" : "/app/profile"} className="flex items-center gap-2 px-3.5 py-2 text-[13.5px] hover:bg-white/[0.05]" role="menuitem">
                <UserCog size={15} /> {staff ? "Security settings" : "Profile & settings"}
              </Link>
              <button onClick={doLogout} className="w-full text-left px-3.5 py-2 text-[13.5px] hover:bg-white/[0.05] flex items-center gap-2 text-risk-600" role="menuitem">
                <LogOut size={15} /> Sign out
              </button>
            </div>
          )}
        </div>
      </header>
      <main className="flex-1 w-full min-w-0 px-4 md:px-8 lg:px-10 py-7 md:py-10 max-w-[1480px] mx-auto animate-fade-in" key={location.pathname}>
        <Outlet />
      </main>
      <footer className="border-t border-white/[0.06] px-4 md:px-8 lg:px-10 py-5 flex flex-col md:flex-row md:items-center gap-2 justify-between">
        <Disclaimer />
        <p className="text-[11.5px] text-muted shrink-0"><span className="font-serif text-[14px] tracking-[0.12em] text-ink">CBA</span> · <span className="font-serif italic text-gold-light text-[13.5px]">{BRAND.tagline}</span></p>
      </footer>
    </div>
  );
}
