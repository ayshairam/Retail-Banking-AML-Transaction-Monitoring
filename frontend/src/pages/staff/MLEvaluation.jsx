import { useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, Bar, BarChart } from "recharts";
import { Activity, Gauge, Scale, Target } from "lucide-react";
import { Badge, Card, CardHeader, DataTable, ErrorState, Notice, Segmented, Skeleton, Stat } from "../../components/ui";
import { ML } from "../../api/services";
import useAsync from "../../hooks/useAsync";
import { compactMoney, number } from "../../utils/format";

const AX = { tick: { fontSize: 11, fill: "#8F8F8B" }, stroke: "#2A2C31" };
const P = (v, d = 1) => (v == null ? "—" : `${(v * 100).toFixed(d)}%`);
const F = (v, d = 3) => (v == null ? "—" : Number(v).toFixed(d));

function Curve({ title, subtitle, points, xLabel, yLabel, diagonal, baseline }) {
  return (
    <Card>
      <CardHeader title={title} subtitle={subtitle} />
      <div className="px-3 pb-4">
        <ResponsiveContainer width="100%" height={240}>
          <LineChart data={points} margin={{ top: 8, right: 16, left: 0, bottom: 14 }}>
            <CartesianGrid stroke="rgba(255,255,255,0.06)" />
            <XAxis dataKey="x" type="number" domain={[0, 1]} {...AX} label={{ value: xLabel, position: "insideBottom", offset: -8, fontSize: 11, fill: "#8F8F8B" }} />
            <YAxis type="number" domain={[0, 1]} {...AX} width={36} label={{ value: yLabel, angle: -90, position: "insideLeft", fontSize: 11, fill: "#8F8F8B" }} />
            <Tooltip formatter={(v) => F(v)} labelFormatter={(v) => `${xLabel} ${F(v)}`} />
            {diagonal && <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#5A5C60" strokeDasharray="4 4" />}
            {baseline != null && <ReferenceLine y={baseline} stroke="#5A5C60" strokeDasharray="4 4" />}
            <Line dataKey="y" stroke="#D6B36A" strokeWidth={2.5} dot={false} isAnimationActive={false} name={yLabel} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

export default function MLEvaluation() {
  const [days, setDays] = useState(30);
  const { data, loading, error, reload } = useAsync(() => ML.evaluation(days), [days]);
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading || !data) return <div className="grid gap-4 md:grid-cols-2">{[0, 1, 2, 3].map((k) => <Skeleton key={k} className="h-64" />)}</div>;
  const off = data.offline;
  if (!off) return <Notice tone="warn" title="No offline evaluation yet">Run <code>python -m ml.evaluate_models</code> in the backend to create <code>evaluation.json</code>.</Notice>;
  const c = off.transaction_risk_classifier;
  const reg = off.monthly_outflow_regressor;
  const seg = off.customer_segmentation;
  const lf = data.live_feedback;
  const dr = data.drift;
  const posRate = c.positives / c.test_rows;

  return (
    <div className="space-y-5">
      <Notice tone="info" title="How these numbers were produced">
        {off.method} Generated {new Date(off.generated_at).toLocaleString()}. All data is synthetic, so these results show how the pipeline is evaluated, not real-world performance.
      </Notice>

      <div className="grid gap-4 grid-cols-2 lg:grid-cols-5">
        <Stat label="ROC-AUC (test)" value={F(c.roc_auc)} sub={`${number(c.test_rows)} held-out transactions`} icon={Target} tone="brand" />
        <Stat label="PR-AUC (test)" value={F(c.pr_auc)} sub={`Positive rate ${P(posRate, 2)}`} icon={Target} />
        <Stat label={`F1 at ${c.deployed_threshold}`} value={F(c.at_threshold.f1)} sub={`Precision ${P(c.at_threshold.precision)} · recall ${P(c.at_threshold.recall)}`} icon={Gauge} />
        <Stat label="Brier score" value={F(c.brier_score, 4)} sub={`Log loss ${F(c.log_loss)} (lower is better)`} icon={Scale} />
        <Stat label="Score drift (PSI)" value={dr.available ? F(dr.score_psi) : "—"} sub={dr.available ? `${dr.score_psi_band} · ${number(dr.transactions)} live txns` : dr.reason} icon={Activity} tone={dr.available && dr.score_psi >= 0.25 ? "risk" : dr.available && dr.score_psi >= 0.1 ? "warn" : "ok"} />
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Curve title="ROC curve" subtitle={`${c.algorithm} v${c.version} · AUC ${F(c.roc_auc)}`} points={c.roc_curve} xLabel="False positive rate" yLabel="True positive rate" diagonal />
        <Curve title="Precision-recall curve" subtitle={`Better than ROC for rare events · AP ${F(c.pr_auc)}; dashed line = base rate`} points={c.pr_curve} xLabel="Recall" yLabel="Precision" baseline={posRate} />
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardHeader title="Decision threshold trade-off" subtitle={`The model flags a transaction when its probability is at or above the threshold. Deployed: ${c.deployed_threshold}.`} />
          <DataTable dense rowKey="threshold" rows={c.threshold_table} columns={[
            { key: "threshold", label: "Threshold", render: (r) => <span className="num font-semibold">{r.threshold.toFixed(1)}{r.threshold === c.deployed_threshold && <Badge tone="brand" className="ml-2">deployed</Badge>}</span> },
            { key: "precision", label: "Precision", align: "right", render: (r) => P(r.precision) },
            { key: "recall", label: "Recall", align: "right", render: (r) => P(r.recall) },
            { key: "f1", label: "F1", align: "right", render: (r) => F(r.f1) },
            { key: "false_positives", label: "False alarms", align: "right", render: (r) => number(r.false_positives) },
            { key: "false_negatives", label: "Missed", align: "right", render: (r) => number(r.false_negatives) },
            { key: "alerts_per_1000", label: "Flags / 1,000", align: "right", render: (r) => r.alerts_per_1000 },
          ]} />
        </Card>
        <Card>
          <CardHeader title="Calibration" subtitle="Average predicted probability vs the share that was actually suspicious, per score band. On the dashed line = well calibrated." />
          <div className="px-3 pb-4">
            <ResponsiveContainer width="100%" height={250}>
              <ScatterChart margin={{ top: 8, right: 16, left: 0, bottom: 14 }}>
                <CartesianGrid stroke="rgba(255,255,255,0.06)" />
                <XAxis dataKey="predicted" type="number" domain={[0, 1]} {...AX} name="Predicted" label={{ value: "Predicted", position: "insideBottom", offset: -8, fontSize: 11, fill: "#8F8F8B" }} />
                <YAxis dataKey="observed" type="number" domain={[0, 1]} {...AX} width={36} name="Observed" />
                <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#5A5C60" strokeDasharray="4 4" />
                <Tooltip formatter={(v) => F(v)} />
                <Scatter data={c.calibration} fill="#7FA6CF" isAnimationActive={false} />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader title="Confusion matrix at the deployed threshold" subtitle="Held-out test set" />
          <div className="grid grid-cols-2 gap-3 px-5 pb-5 text-center">
            {[["True negatives", c.confusion_matrix.tn, "Correctly normal"], ["False positives", c.confusion_matrix.fp, "False alarms"], ["False negatives", c.confusion_matrix.fn, "Missed suspicious"], ["True positives", c.confusion_matrix.tp, "Caught"]].map(([l, v, s]) => (
              <div key={l} className="rounded-xl border border-line p-4"><p className="text-[12px] text-muted">{l}</p><p className="text-[24px] font-display font-bold num">{number(v)}</p><p className="text-[11.5px] text-muted">{s}</p></div>
            ))}
          </div>
        </Card>
        <Card>
          <CardHeader title="Performance by segment" subtitle="Same threshold, split by transaction type and channel (segments with 50+ rows)" />
          <DataTable dense rowKey="segment" rows={[...(c.segments.txn_type || []).map((r) => ({ ...r, kind: "Type" })), ...(c.segments.channel || []).map((r) => ({ ...r, kind: "Channel", segment: r.segment }))].map((r, i) => ({ ...r, segment: r.segment, key: i }))} columns={[
            { key: "kind", label: "", render: (r) => <span className="text-muted text-[12px]">{r.kind}</span> },
            { key: "segment", label: "Segment", render: (r) => <span className="font-medium">{r.segment}</span> },
            { key: "rows", label: "Rows", align: "right", render: (r) => number(r.rows) },
            { key: "positives", label: "Suspicious", align: "right", render: (r) => number(r.positives) },
            { key: "precision", label: "Precision", align: "right", render: (r) => (r.positives || r.flagged ? P(r.precision) : "—") },
            { key: "recall", label: "Recall", align: "right", render: (r) => (r.positives ? P(r.recall) : "—") },
          ]} />
        </Card>
      </div>

      <Card>
        <CardHeader title="Live feedback from investigators" subtitle="The classifier's stored probability compared with the final decision on closed alerts in this database" />
        <div className="px-5 pb-5">
          {lf.closed_alerts_with_ml_score === 0 ? <p className="text-[13px] text-muted">No closed alerts with a model score yet.</p> : (
            <div className="grid gap-4 grid-cols-2 lg:grid-cols-5">
              <Stat label="Closed alerts" value={number(lf.closed_alerts_with_ml_score)} sub={`${lf.confirmed} confirmed · ${lf.cleared} cleared`} />
              <Stat label="Model precision" value={P(lf.ml_precision)} sub="Confirmed ÷ flagged by model" />
              <Stat label="Model recall" value={P(lf.ml_recall)} sub="Confirmed cases the model flagged" />
              <Stat label="Rules precision" value={P(lf.rules_precision)} sub="Confirmed ÷ all closed alerts" />
              <Stat label="Avg score" value={`${F(lf.avg_probability_confirmed, 2)} / ${F(lf.avg_probability_cleared, 2)}`} sub="Confirmed / cleared" />
            </div>
          )}
          <p className={`mt-3 text-[12.5px] ${lf.reliable ? "text-muted" : "text-warn-700"}`}>{lf.note}</p>
        </div>
      </Card>

      <Card>
        <CardHeader title="Drift monitoring" subtitle="Live classifier scores and inputs compared with the test-set baseline" action={<Segmented value={days} onChange={setDays} options={[{ value: 30, label: "30d" }, { value: 90, label: "90d" }, { value: 180, label: "180d" }]} />} />
        {!dr.available ? <p className="px-5 pb-5 text-[13px] text-muted">{dr.reason}</p> : (
          <div className="grid gap-5 lg:grid-cols-2 px-3 pb-5">
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={dr.score_distribution} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
                <XAxis dataKey="bin" {...AX} interval={1} />
                <YAxis {...AX} width={40} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
                <Tooltip formatter={(v) => P(v, 2)} />
                <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="baseline" name="Test baseline" fill="#5B6B80" />
                <Bar dataKey="live" name={`Live, last ${dr.days} days`} fill="#D6B36A" />
              </BarChart>
            </ResponsiveContainer>
            <DataTable dense rowKey="feature" rows={dr.feature_shift.slice(0, 8)} columns={[
              { key: "feature", label: "Feature", render: (r) => <span className="num text-[12.5px]">{r.feature}</span> },
              { key: "baseline_mean", label: "Baseline mean", align: "right", render: (r) => F(r.baseline_mean, 2) },
              { key: "live_mean", label: "Live mean", align: "right", render: (r) => F(r.live_mean, 2) },
              { key: "shift_in_std", label: "Shift (σ)", align: "right", render: (r) => <Badge tone={r.flag ? "warn" : "neutral"}>{Math.abs(r.shift_in_std) > 10 ? `${r.shift_in_std > 0 ? ">" : "<-"}10` : F(r.shift_in_std, 2)}</Badge> },
            ]} />
            <p className="lg:col-span-2 px-2 text-[12.5px] text-muted">{dr.note} A large shift means the demo database was generated differently from the training data, which is a reason to retrain before relying on scores.</p>
          </div>
        )}
      </Card>

      <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
        <Card>
          <CardHeader title="Outflow forecast: predicted vs actual" subtitle={`${reg.algorithm} · ${number(reg.test_rows)} customer-months · R² ${F(reg.r2)} · MAE ${compactMoney(reg.mae)}`} />
          <div className="px-3 pb-4">
            <ResponsiveContainer width="100%" height={260}>
              <ScatterChart margin={{ top: 8, right: 16, left: 8, bottom: 14 }}>
                <CartesianGrid stroke="rgba(255,255,255,0.06)" />
                <XAxis dataKey="actual" type="number" {...AX} tickFormatter={compactMoney} name="Actual" scale="sqrt" />
                <YAxis dataKey="predicted" type="number" {...AX} width={56} tickFormatter={compactMoney} name="Predicted" scale="sqrt" />
                <Tooltip formatter={(v) => compactMoney(v)} />
                <Scatter data={reg.predicted_vs_actual} fill="#7FA6CF" fillOpacity={0.55} isAnimationActive={false} />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card>
          <CardHeader title="Forecast error" subtitle="Held-out test set" />
          <div className="px-5 pb-3 grid grid-cols-2 gap-3 text-[13px]">
            <div><p className="text-muted text-[12px]">Median absolute error</p><p className="num font-semibold">{compactMoney(reg.median_absolute_error)}</p></div>
            <div><p className="text-muted text-[12px]">Mean bias</p><p className="num font-semibold">{compactMoney(reg.bias_mean_error)}</p></div>
            <div><p className="text-muted text-[12px]">Within 20% of actual</p><p className="num font-semibold">{P(reg.within_20_percent)}</p></div>
            <div><p className="text-muted text-[12px]">Within 50% of actual</p><p className="num font-semibold">{P(reg.within_50_percent)}</p></div>
          </div>
          <DataTable dense rowKey="band" rows={reg.error_by_income_band} columns={[
            { key: "band", label: "Annual income" }, { key: "rows", label: "Rows", align: "right", render: (r) => number(r.rows) },
            { key: "mae", label: "MAE", align: "right", render: (r) => compactMoney(r.mae) }, { key: "median_actual", label: "Median actual", align: "right", render: (r) => compactMoney(r.median_actual) },
          ]} />
        </Card>
      </div>

      <Card>
        <CardHeader title="Customer segmentation quality" subtitle={`${seg.algorithm} · ${number(seg.customers)} customers · mean silhouette ${F(seg.silhouette)} (−1 to 1; above 0.25 means weak but real structure)`} />
        <DataTable dense rowKey="cluster" rows={seg.clusters} columns={[
          { key: "name", label: "Segment" }, { key: "customers", label: "Customers", align: "right", render: (r) => number(r.customers) },
          { key: "silhouette", label: "Silhouette", align: "right", render: (r) => <Badge tone={r.silhouette >= 0.25 ? "ok" : r.silhouette >= 0.1 ? "warn" : "risk"}>{F(r.silhouette)}</Badge> },
        ]} />
      </Card>
    </div>
  );
}
