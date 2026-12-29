/* Recharts wrappers with one consistent visual system.
   Categorical order on the dark theme: metallic gold, steel blue, warm ivory, slate, muted grey (distinct in lightness).
   Status colors (ok/warn/risk) are only used for risk/severity semantics. */
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { compactMoney, number } from "../../utils/format";

export const SERIES = ["#D6B36A", "#7FA6CF", "#EDE6D6", "#5B6B80", "#8C8C88"];
export const SEVERITY_COLORS = { LOW: "#34C38F", MEDIUM: "#F2AE40", HIGH: "#FF7A45", CRITICAL: "#F0524F" };
const AXIS = { stroke: "#7D7D7A", fontSize: 11.5, tickLine: false, axisLine: false, tick: { fill: "#8F8F8B", fontSize: 11.5 } };
const GRID = <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />;

function Tip({ active, payload, label, money: isMoney, labelFormat }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-white/10 bg-surface-2/95 backdrop-blur px-3 py-2 shadow-glass text-[12.5px]">
      <p className="font-semibold mb-1">{labelFormat ? labelFormat(label) : label}</p>
      {payload.map((p) => (
        <p key={p.dataKey} className="flex items-center gap-2 text-ink/80">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color || p.payload?.fill }} />
          {p.name}: <span className="num font-semibold text-ink">{isMoney ? compactMoney(p.value) : number(p.value)}</span>
        </p>
      ))}
    </div>
  );
}

const shortDate = (d) => (d && d.length === 10 ? new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short" }) : d);

export function TrendArea({ data, x = "date", series, height = 240, money }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <defs>
          {series.map((s, i) => (
            <linearGradient key={s.key} id={`g-${s.key}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={s.color || SERIES[i]} stopOpacity={0.28} />
              <stop offset="100%" stopColor={s.color || SERIES[i]} stopOpacity={0} />
            </linearGradient>
          ))}
        </defs>
        {GRID}
        <XAxis dataKey={x} {...AXIS} tickFormatter={shortDate} minTickGap={24} />
        <YAxis {...AXIS} width={money ? 64 : 36} tickFormatter={money ? compactMoney : number} allowDecimals={false} />
        <Tooltip content={<Tip money={money} labelFormat={shortDate} />} cursor={{ stroke: "rgba(214,179,106,0.5)", strokeDasharray: "3 3" }} />
        {series.length > 1 && <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />}
        {series.map((s, i) => (
          <Area key={s.key} type="monotone" dataKey={s.key} name={s.name} stroke={s.color || SERIES[i]} strokeWidth={2} fill={`url(#g-${s.key})`} activeDot={{ r: 4, strokeWidth: 2, stroke: "#08090A" }} />
        ))}
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function TrendLine({ data, x, series, height = 240, money, yDomain }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        {GRID}
        <XAxis dataKey={x} {...AXIS} minTickGap={20} tickFormatter={shortDate} />
        <YAxis {...AXIS} width={money ? 64 : 36} tickFormatter={money ? compactMoney : number} domain={yDomain} />
        <Tooltip content={<Tip money={money} labelFormat={shortDate} />} />
        {series.length > 1 && <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />}
        {series.map((s, i) => <Line key={s.key} type="monotone" dataKey={s.key} name={s.name} stroke={s.color || SERIES[i]} strokeWidth={2} dot={false} activeDot={{ r: 4 }} />)}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function Bars({ data, x, series, height = 240, money, horizontal, colorBy, stacked }) {
  const layout = horizontal ? "vertical" : "horizontal";
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout={layout} margin={{ top: 8, right: 12, left: horizontal ? 8 : 0, bottom: 0 }} barCategoryGap="28%">
        <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={!!horizontal} horizontal={!horizontal} />
        {horizontal ? (
          <>
            <XAxis type="number" {...AXIS} tickFormatter={money ? compactMoney : number} allowDecimals={false} />
            <YAxis type="category" dataKey={x} {...AXIS} width={150} tick={{ fontSize: 12, fill: "#C9C7C0" }} />
          </>
        ) : (
          <>
            <XAxis dataKey={x} {...AXIS} interval={0} tick={{ fontSize: 11.5, fill: "#8F8F8B" }} />
            <YAxis {...AXIS} width={money ? 64 : 36} tickFormatter={money ? compactMoney : number} allowDecimals={false} />
          </>
        )}
        <Tooltip content={<Tip money={money} />} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
        {series.length > 1 && <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />}
        {series.map((s, i) => (
          <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color || SERIES[i]} radius={horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]} stackId={stacked ? "a" : undefined} maxBarSize={36} stroke="#101114" strokeWidth={stacked ? 1 : 0}>
            {colorBy && data.map((d, j) => <Cell key={j} fill={colorBy(d)} />)}
          </Bar>
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

export function Donut({ data, nameKey = "name", valueKey = "value", colors, height = 220, center, format = number }) {
  const total = data.reduce((a, d) => a + (d[valueKey] || 0), 0);
  return (
    <div className="flex items-center gap-5">
      <div className="relative" style={{ width: height, height }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} dataKey={valueKey} nameKey={nameKey} innerRadius="64%" outerRadius="92%" paddingAngle={2} stroke="#101114" strokeWidth={2}>
              {data.map((d, i) => <Cell key={i} fill={colors?.[d[nameKey]] || SERIES[i % SERIES.length]} />)}
            </Pie>
            <Tooltip content={<Tip />} />
          </PieChart>
        </ResponsiveContainer>
        <div className="absolute inset-0 grid place-items-center pointer-events-none text-center">
          <div><p className={`${height < 170 ? "text-[15px]" : "text-[20px]"} font-display font-bold num`}>{format(total)}</p><p className="text-[11.5px] text-muted">{center}</p></div>
        </div>
      </div>
      <ul className="space-y-1.5 text-[13px] min-w-0">
        {data.map((d, i) => (
          <li key={d[nameKey]} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-sm shrink-0" style={{ background: colors?.[d[nameKey]] || SERIES[i % SERIES.length] }} />
            <span className="text-ink/80 truncate">{d.label || d[nameKey]}</span>
            <span className="num font-semibold ml-auto pl-3">{format(d[valueKey])}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
