/* CBA (independent demo) — original geometric mark: an open "C" arc enclosing three
   stacked floor lines (a nod to the building on the sign-in screen). It deliberately does
   not reproduce Commonwealth Bank of Australia's official diamond logo. */
export function LogoMark({ size = 30, tile = true, dark = false }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" className="shrink-0">
      <defs>
        <linearGradient id="cba-gold" x1="4" y1="4" x2="28" y2="28" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#F4E5C2" /><stop offset=".45" stopColor="#D6B36A" /><stop offset="1" stopColor="#8F6E2F" />
        </linearGradient>
      </defs>
      {tile && <rect x=".5" y=".5" width="31" height="31" rx="8" fill={dark ? "#121316" : "#0C0D0F"} stroke="url(#cba-gold)" strokeOpacity=".55" />}
      <path d="M22.6 9.4A9 9 0 1 0 22.6 22.6" fill="none" stroke="url(#cba-gold)" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M12.5 12.8h7M12.5 16h9M12.5 19.2h7" stroke="#F5F3EE" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export default function Logo({ light = false, size = "md", sub = true }) {
  const s = size === "sm" ? 28 : size === "lg" ? 40 : 32;
  return (
    <span className="inline-flex items-center gap-2.5" aria-label="CBA – Commonwealth Bank Australia (independent demo)">
      <LogoMark size={s} dark={light} />
      <span className="leading-none">
        <span className={`block font-serif font-semibold tracking-[0.12em] ${size === "lg" ? "text-[28px]" : size === "sm" ? "text-[19px]" : "text-[22px]"} text-ink`}>
          CBA
        </span>
        {sub && (
          <span className={`block mt-0.5 font-medium uppercase tracking-[0.16em] ${size === "lg" ? "text-[10.5px]" : "text-[8.5px]"} ${light ? "text-white/50" : "text-muted"}`}>
            Commonwealth Bank Australia
          </span>
        )}
      </span>
    </span>
  );
}

export const BRAND = {
  short: "CBA",
  name: "Commonwealth Bank Australia",
  tagline: "Banking Smarter. Protecting Better.",
  disclaimer: "Independent academic demonstration project. Not affiliated with or endorsed by Commonwealth Bank of Australia. All data is synthetic.",
};
