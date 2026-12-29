/* Original metallic-gold illustrations, drawn in SVG (no images, no third-party artwork).
   Each piece builds "3D" forms from flat faces shaded with gold gradients: a lit top face,
   a mid-tone front face and a darker side face, plus soft reflections and a floor glow. */
import { useId } from "react";

function GoldDefs({ id }) {
  return (
    <defs>
      <linearGradient id={`${id}-top`} x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stopColor="#FBF0D2" /><stop offset=".35" stopColor="#E9C982" /><stop offset="1" stopColor="#B8944C" />
      </linearGradient>
      <linearGradient id={`${id}-front`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#E2C27E" /><stop offset=".5" stopColor="#B8944C" /><stop offset="1" stopColor="#6E521F" />
      </linearGradient>
      <linearGradient id={`${id}-side`} x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stopColor="#7A5B24" /><stop offset="1" stopColor="#3B2A0E" />
      </linearGradient>
      <linearGradient id={`${id}-glass`} x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stopColor="#2A2C31" /><stop offset=".6" stopColor="#141518" /><stop offset="1" stopColor="#0B0C0E" />
      </linearGradient>
      <linearGradient id={`${id}-sheen`} x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stopColor="#fff" stopOpacity="0" /><stop offset=".5" stopColor="#fff" stopOpacity=".55" /><stop offset="1" stopColor="#fff" stopOpacity="0" />
      </linearGradient>
      <radialGradient id={`${id}-floor`} cx=".5" cy=".5" r=".5">
        <stop offset="0" stopColor="#D6B36A" stopOpacity=".38" /><stop offset="1" stopColor="#D6B36A" stopOpacity="0" />
      </radialGradient>
      <filter id={`${id}-soft`} x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="10" /></filter>
    </defs>
  );
}

/* A slab seen from slightly above: front face, right side face and top face. */
function Slab({ x, y, w, h, d = 14, id, glass = false, children }) {
  const top = `${x},${y} ${x + d},${y - d * 0.6} ${x + w + d},${y - d * 0.6} ${x + w},${y}`;
  const side = `${x + w},${y} ${x + w + d},${y - d * 0.6} ${x + w + d},${y + h - d * 0.6} ${x + w},${y + h}`;
  return (
    <g>
      <polygon points={side} fill={glass ? "#08090A" : `url(#${id}-side)`} stroke={glass ? `url(#${id}-top)` : "none"} strokeWidth={glass ? 1.2 : 0} />
      <polygon points={top} fill={`url(#${id}-top)`} />
      <rect x={x} y={y} width={w} height={h} fill={glass ? `url(#${id}-glass)` : `url(#${id}-front)`} stroke={`url(#${id}-top)`} strokeWidth={glass ? 1.6 : 0.6} />
      {children}
    </g>
  );
}

/* Classical bank facade embossed on a gold slab. */
function Facade({ cx, y, w, id }) {
  const cols = 4;
  const colW = w * 0.09;
  const gap = (w * 0.74 - cols * colW) / (cols - 1);
  const left = cx - w * 0.37;
  return (
    <g>
      <polygon points={`${cx - w * 0.44},${y + w * 0.16} ${cx},${y} ${cx + w * 0.44},${y + w * 0.16}`} fill="#6E521F" opacity=".9" />
      <polygon points={`${cx - w * 0.38},${y + w * 0.14} ${cx},${y + w * 0.03} ${cx + w * 0.38},${y + w * 0.14}`} fill={`url(#${id}-top)`} />
      <rect x={cx - w * 0.42} y={y + w * 0.17} width={w * 0.84} height={w * 0.035} fill={`url(#${id}-top)`} />
      {Array.from({ length: cols }).map((_, i) => (
        <g key={i}>
          <rect x={left + i * (colW + gap)} y={y + w * 0.22} width={colW} height={w * 0.42} fill={`url(#${id}-front)`} />
          <rect x={left + i * (colW + gap)} y={y + w * 0.22} width={colW * 0.35} height={w * 0.42} fill="#FBF0D2" opacity=".45" />
        </g>
      ))}
      <rect x={cx - w * 0.44} y={y + w * 0.66} width={w * 0.88} height={w * 0.04} fill={`url(#${id}-top)`} />
      <rect x={cx - w * 0.48} y={y + w * 0.71} width={w * 0.96} height={w * 0.04} fill="#8F6E2F" />
    </g>
  );
}

/** Hero: a receding row of glass and gold slabs with a vault facade at the centre. */
export function HeroVault({ className }) {
  const id = useId().replace(/:/g, "");
  const slabs = [
    { x: 40, y: 150, w: 92, h: 150, glass: true, o: 0.55 },
    { x: 120, y: 132, w: 104, h: 172, glass: true, o: 0.75 },
    { x: 214, y: 108, w: 120, h: 204, glass: false, o: 1, gold: "thin" },
    { x: 322, y: 86, w: 150, h: 244, glass: false, o: 1, gold: "vault" },
    { x: 462, y: 108, w: 120, h: 204, glass: false, o: 1, gold: "thin" },
    { x: 572, y: 132, w: 104, h: 172, glass: true, o: 0.75 },
  ];
  return (
    <svg viewBox="0 0 720 420" className={className} role="img" aria-label="Gold vault illustration">
      <GoldDefs id={id} />
      <ellipse cx="380" cy="352" rx="300" ry="34" fill={`url(#${id}-floor)`} />
      {slabs.map((s, i) => (
        <g key={i} opacity={s.o}>
          <Slab {...s} id={id} d={18}>
            {s.glass && (<>
              <rect x={s.x + 14} y={s.y + 18} width={s.w - 28} height={s.h * 0.34} rx="4" fill="none" stroke={`url(#${id}-top)`} strokeOpacity=".7" />
              <rect x={s.x + 14} y={s.y + s.h * 0.48} width={s.w - 28} height="6" rx="3" fill="#D6B36A" opacity=".35" />
              <rect x={s.x + 14} y={s.y + s.h * 0.48 + 14} width={(s.w - 28) * 0.6} height="6" rx="3" fill="#D6B36A" opacity=".2" />
            </>)}
            {s.gold === "thin" && (<>
              <rect x={s.x + 10} y={s.y + 10} width={s.w - 20} height={s.h - 20} fill="none" stroke="#FBF0D2" strokeOpacity=".35" />
              <circle cx={s.x + s.w / 2} cy={s.y + s.h / 2} r={s.w * 0.22} fill="none" stroke="#6E521F" strokeWidth="5" />
              <circle cx={s.x + s.w / 2} cy={s.y + s.h / 2} r={s.w * 0.1} fill="#6E521F" />
            </>)}
            {s.gold === "vault" && <Facade cx={s.x + s.w / 2} y={s.y + 34} w={s.w * 0.82} id={id} />}
          </Slab>
        </g>
      ))}
      <rect x="322" y="86" width="150" height="244" fill={`url(#${id}-sheen)`} opacity=".25" className="animate-sheen" />
      <g opacity=".9">
        <circle cx="610" cy="70" r="2" fill="#E9C982" /><circle cx="96" cy="96" r="1.6" fill="#E9C982" /><circle cx="690" cy="220" r="1.4" fill="#C6FF00" />
      </g>
    </svg>
  );
}

/** Coin / medallion with an embossed facade, sitting on stacked discs. */
export function GoldMedallion({ className }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg viewBox="0 0 320 260" className={className} role="img" aria-label="Gold medallion illustration">
      <GoldDefs id={id} />
      <ellipse cx="160" cy="232" rx="130" ry="18" fill={`url(#${id}-floor)`} />
      {[0, 1, 2].map((i) => (
        <g key={i}>
          <ellipse cx="160" cy={214 - i * 14} rx="92" ry="22" fill={`url(#${id}-side)`} />
          <ellipse cx="160" cy={206 - i * 14} rx="92" ry="22" fill={`url(#${id}-top)`} />
        </g>
      ))}
      <circle cx="160" cy="104" r="78" fill={`url(#${id}-side)`} />
      <circle cx="154" cy="100" r="78" fill={`url(#${id}-front)`} />
      <circle cx="154" cy="100" r="64" fill="none" stroke="#FBF0D2" strokeOpacity=".5" strokeWidth="2" />
      <Facade cx={154} y={58} w={92} id={id} />
      <path d="M100 52 A78 78 0 0 1 200 40" stroke="#fff" strokeOpacity=".55" strokeWidth="3" fill="none" strokeLinecap="round" />
    </svg>
  );
}

/** Steel-blue cubes with gold arrows: money moving between accounts. */
export function TransferBlocks({ className }) {
  const id = useId().replace(/:/g, "");
  const cube = (x, y, s, tone) => (
    <g>
      <polygon points={`${x},${y} ${x + s},${y - s * 0.5} ${x + 2 * s},${y} ${x + s},${y + s * 0.5}`} fill={tone === "gold" ? `url(#${id}-top)` : "#9DB7D3"} />
      <polygon points={`${x},${y} ${x + s},${y + s * 0.5} ${x + s},${y + s * 1.5} ${x},${y + s}`} fill={tone === "gold" ? `url(#${id}-front)` : "#4E6A8C"} />
      <polygon points={`${x + s},${y + s * 0.5} ${x + 2 * s},${y} ${x + 2 * s},${y + s} ${x + s},${y + s * 1.5}`} fill={tone === "gold" ? `url(#${id}-side)` : "#2B3F57"} />
    </g>
  );
  return (
    <svg viewBox="0 0 360 220" className={className} role="img" aria-label="Transfer illustration">
      <GoldDefs id={id} />
      <ellipse cx="180" cy="196" rx="150" ry="16" fill={`url(#${id}-floor)`} />
      {cube(30, 110, 46, "steel")}
      {cube(134, 80, 46, "gold")}
      {cube(238, 110, 46, "steel")}
      <path d="M96 92 C 120 52, 150 46, 170 56" stroke="#E9C982" strokeWidth="3" fill="none" strokeLinecap="round" />
      <path d="M163 48 l10 8 -12 4" stroke="#E9C982" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M200 56 C 222 46, 250 52, 272 92" stroke="#C6FF00" strokeWidth="3" fill="none" strokeLinecap="round" />
      <path d="M262 88 l10 6 2 -12" stroke="#C6FF00" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

/** Gold shield prism with scan rings: the AML layer. */
export function ShieldPrism({ className }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg viewBox="0 0 320 260" className={className} role="img" aria-label="Shield illustration">
      <GoldDefs id={id} />
      <ellipse cx="160" cy="232" rx="120" ry="16" fill={`url(#${id}-floor)`} />
      <ellipse cx="160" cy="218" rx="112" ry="26" fill="none" stroke="#D6B36A" strokeOpacity=".35" />
      <ellipse cx="160" cy="218" rx="80" ry="18" fill="none" stroke="#C6FF00" strokeOpacity=".45" strokeDasharray="4 6" />
      <path d="M160 26 L236 56 L232 132 C 226 176, 196 200, 160 214 Z" fill={`url(#${id}-side)`} />
      <path d="M160 26 L84 56 L88 132 C 94 176, 124 200, 160 214 Z" fill={`url(#${id}-front)`} />
      <path d="M160 46 L104 68 L107 130 C 112 164, 134 184, 160 196 Z" fill={`url(#${id}-top)`} opacity=".9" />
      <path d="M134 118 l18 18 34 -38" stroke="#0B0C0E" strokeWidth="9" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M84 56 L160 26" stroke="#FBF0D2" strokeWidth="2" strokeOpacity=".8" />
    </svg>
  );
}

/** Stacked isometric plates with a floating card: the platform layers. */
export function LayerStack({ className }) {
  const id = useId().replace(/:/g, "");
  const plate = (y, o, glow) => (
    <g opacity={o}>
      <polygon points={`160,${y + 34} 280,${y + 94} 160,${y + 154} 40,${y + 94}`} fill="none" stroke={glow ? "#C6FF00" : `url(#${id}-top)`} strokeWidth="1.5" />
      <polygon points={`160,${y + 46} 256,${y + 94} 160,${y + 142} 64,${y + 94}`} fill={glow ? "rgba(198,255,0,0.05)" : "rgba(214,179,106,0.06)"} stroke={`url(#${id}-top)`} strokeOpacity=".45" />
    </g>
  );
  return (
    <svg viewBox="0 0 320 280" className={className} role="img" aria-label="Platform layers illustration">
      <GoldDefs id={id} />
      <ellipse cx="160" cy="248" rx="120" ry="20" fill={`url(#${id}-floor)`} />
      {plate(96, 0.5)}{plate(64, 0.75)}{plate(32, 1, true)}
      <g className="animate-float">
        <polygon points="160,36 222,66 160,96 98,66" fill={`url(#${id}-top)`} />
        <polygon points="98,66 160,96 160,108 98,78" fill={`url(#${id}-front)`} />
        <polygon points="160,96 222,66 222,78 160,108" fill={`url(#${id}-side)`} />
      </g>
    </svg>
  );
}
