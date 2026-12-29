import { useState } from "react";
import { Bars, SERIES } from "../../components/charts";
import { COMPONENTS } from "../../components/aml";
import { Card, CardHeader, DataTable, ErrorState, PageHeader, Select, Skeleton, SyntheticTag } from "../../components/ui";
import { Analytics } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { compactMoney, money, number, titleCase } from "../../utils/format";

export default function RiskAnalytics() {
  const [days, setDays] = useState(90);
  const { data, loading, error, reload } = useAsync(() => Analytics.risk(days), [days]);
  if (error) return <ErrorState error={error} onRetry={reload} />;
  const mvr = data?.ml_vs_rules || [];
  const cell = (ml, rule) => mvr.find((r) => !!r.ml_suspicious === ml && !!r.rule_triggered === rule)?.count || 0;
  const hours = data ? Array.from({ length: 24 }, (_, h) => { const r = data.hourly.find((x) => x.hour === h); return { hour: `${String(h).padStart(2, "0")}h`, count: r?.count || 0, flagged: r?.flagged || 0 }; }) : [];
  return (
    <>
      <PageHeader eyebrow="AML analytics" title="Risk analytics" subtitle="How risk is distributed across transaction types, channels, geographies and time. All figures are computed live from MongoDB."
        actions={<><SyntheticTag /><Select className="w-auto" value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="Window">{[30, 90, 180, 365].map((d) => <option key={d} value={d}>Last {d} days</option>)}</Select></>} />
      {loading && !data ? <Skeleton className="h-96" /> : (
        <>
          <div className="grid gap-5 lg:grid-cols-2">
            <Card>
              <CardHeader title="Risk score distribution" subtitle="Number of transactions in each 10-point band" />
              <div className="px-3 pb-4"><Bars data={data.score_histogram} x="bucket" series={[{ key: "count", name: "Transactions" }]} colorBy={(d) => (parseInt(d.bucket, 10) >= 75 ? "#F0524F" : parseInt(d.bucket, 10) >= 55 ? "#FF7A45" : SERIES[0])} /></div>
            </Card>
            <Card>
              <CardHeader title="What drives flagged transactions" subtitle="Average points per risk component, flagged transactions only" />
              <div className="px-3 pb-4"><Bars horizontal data={COMPONENTS.map(([k, label, max]) => ({ label: `${label} (max ${max})`, value: data.flagged_component_avg[k] || 0 }))} x="label" series={[{ key: "value", name: "Avg points", color: "#7FA6CF" }]} height={260} /></div>
            </Card>
          </div>
          <div className="grid gap-5 lg:grid-cols-2 mt-5">
            <Card>
              <CardHeader title="Activity by hour of day" subtitle="All transactions (teal) and flagged (amber), server time UTC" />
              <div className="px-3 pb-4"><Bars data={hours} x="hour" series={[{ key: "count", name: "All transactions", color: SERIES[0] }, { key: "flagged", name: "Flagged", color: SERIES[2] }]} /></div>
            </Card>
            <Card>
              <CardHeader title="ML model vs rule engine" subtitle="Do the two detection methods agree?" />
              <div className="px-5 pb-5">
                <table className="w-full text-[13px] border-separate border-spacing-1.5">
                  <thead><tr><th /><th className="text-muted font-medium">Rule triggered</th><th className="text-muted font-medium">No rule</th></tr></thead>
                  <tbody>
                    {[[true, "ML: suspicious"], [false, "ML: normal"]].map(([ml, l]) => (
                      <tr key={l}><th className="text-left text-muted font-medium pr-2">{l}</th>
                        {[true, false].map((rule) => <td key={String(rule)} className={`rounded-lg p-4 text-center ${ml === rule ? "bg-brand-50" : "bg-warn-50"}`}><p className="num text-[22px] font-bold">{number(cell(ml, rule))}</p><p className="text-[11.5px] text-muted">{ml === rule ? "agree" : ml ? "ML only" : "rules only"}</p></td>)}
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="text-[12px] text-muted mt-2">"ML only" cases show patterns the rules miss; "rules only" cases are typically policy thresholds the model treats as normal.</p>
              </div>
            </Card>
          </div>
          <div className="grid gap-5 lg:grid-cols-3 mt-5">
            <Card className="lg:col-span-2">
              <CardHeader title="By transaction type" />
              <DataTable dense rowKey="type" rows={data.by_type} columns={[
                { key: "type", label: "Type", render: (r) => titleCase(r.type) }, { key: "count", label: "Count", align: "right", render: (r) => number(r.count) },
                { key: "volume", label: "Volume", align: "right", render: (r) => money(r.volume, 0) }, { key: "avg_risk", label: "Avg risk", align: "right" },
                { key: "flagged", label: "Flagged", align: "right", render: (r) => `${number(r.flagged)} (${r.count ? ((r.flagged / r.count) * 100).toFixed(1) : 0}%)` },
              ]} />
            </Card>
            <Card>
              <CardHeader title="By channel" />
              <DataTable dense rowKey="channel" rows={data.by_channel} columns={[{ key: "channel", label: "Channel", render: (r) => titleCase(r.channel) }, { key: "count", label: "Count", align: "right", render: (r) => number(r.count) }, { key: "avg_risk", label: "Avg risk", align: "right" }]} />
            </Card>
          </div>
          <Card className="mt-5">
            <CardHeader title="By country" subtitle="Location of the transaction; high-risk jurisdictions score higher" />
            <DataTable dense rowKey="country" rows={data.by_country} columns={[{ key: "country", label: "Country" }, { key: "count", label: "Count", align: "right", render: (r) => number(r.count) }, { key: "volume", label: "Volume", align: "right", render: (r) => compactMoney(r.volume) }, { key: "avg_risk", label: "Avg risk", align: "right" }]} />
          </Card>
        </>
      )}
    </>
  );
}
