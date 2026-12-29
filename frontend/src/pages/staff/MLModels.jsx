import { useState } from "react";
import { useForm } from "react-hook-form";
import { BrainCircuit, RefreshCcw } from "lucide-react";
import AuthImage from "../../components/AuthImage";
import MLEvaluation from "./MLEvaluation";
import { Badge, Button, Card, CardHeader, DataTable, ErrorState, Field, Input, Notice, PageHeader, ScoreBar, Select, Skeleton, SyntheticTag, Tabs, cx } from "../../components/ui";
import { ML } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { dateTime, money, number, pct, timeAgo, titleCase } from "../../utils/format";

const FIGS = [
  ["eda_amount_histogram.png", "Histogram: transaction amount distribution (log scale)"], ["eda_rates_bar.png", "Bar: suspicious rate by transaction type and hour"],
  ["eda_monthly_line.png", "Line: monthly volume and suspicious count (two panels)"], ["eda_correlation_heatmap.png", "Correlation heatmap of model features"],
  ["eda_typologies_bar.png", "Bar: synthetic typologies injected"], ["clf_comparison.png", "Classifier comparison"], ["clf_confusion_matrix.png", "Confusion matrix (selected classifier)"],
  ["clf_feature_importance.png", "Feature importance"], ["reg_predicted_vs_actual.png", "Regression: predicted vs actual"], ["cluster_segments.png", "Customer segments"],
];

function Metric({ label, value }) { return <div><p className="text-[11.5px] text-muted">{label}</p><p className="num font-semibold text-[15px]">{value}</p></div>; }

function Overview({ m, status }) {
  const clf = m.transaction_risk_classifier;
  const reg = m.monthly_outflow_regressor;
  const seg = m.customer_segmentation;
  const sel = clf.candidates[clf.selected_algorithm];
  const cm = sel.confusion_matrix;
  return (
    <div className="space-y-5">
      <Notice tone="warn" title="Metrics come from synthetic data">All three models were trained and evaluated on the synthetic dataset generated for this project ({number(clf.dataset_rows)} transactions from 1,000 synthetic customers). Real-world performance would differ. These numbers are read directly from metrics.json written by the training script.</Notice>
      <div className="grid gap-4 md:grid-cols-3">
        {Object.entries(status).map(([k, s]) => (
          <Card key={k} className="p-5">
            <div className="flex items-center justify-between"><p className="font-semibold">{titleCase(k)}</p><Badge tone={s.available ? "ok" : "risk"} dot>{s.available ? "Loaded" : "Missing"}</Badge></div>
            <p className="text-[12.5px] text-muted mt-1">{s.selected_algorithm} · v{s.version}</p>
            <p className="text-[12px] text-muted">Trained {dateTime(s.trained_at)}</p>
            {!s.available && <p className="text-[12px] text-risk-600 mt-1">{s.reason}</p>}
          </Card>
        ))}
      </div>
      <Card>
        <CardHeader title="1 · Transaction risk classifier" subtitle={`${clf.task} · ${clf.split} · positive rate ${pct(clf.positive_rate, 2)}`} action={<Badge tone="brand">Selected: {clf.selected_algorithm}</Badge>} />
        <div className="px-5 pb-2 grid grid-cols-3 md:grid-cols-6 gap-4">
          <Metric label="Accuracy" value={sel.accuracy.toFixed(4)} /><Metric label="Precision" value={sel.precision.toFixed(4)} /><Metric label="Recall" value={sel.recall.toFixed(4)} />
          <Metric label="F1" value={sel.f1.toFixed(4)} /><Metric label="ROC-AUC" value={sel.roc_auc.toFixed(4)} /><Metric label="5-fold CV F1" value={`${clf.cv_f1_mean} ± ${clf.cv_f1_std}`} />
        </div>
        <p className="px-5 text-[12px] text-muted">Selection: {clf.selection_criterion}. Accuracy alone is misleading at a {pct(clf.positive_rate, 2)} positive rate.</p>
        <div className="grid lg:grid-cols-[1.6fr_1fr] gap-5 p-5">
          <DataTable dense rowKey="name" rows={Object.entries(clf.candidates).map(([name, v]) => ({ name, ...v }))} columns={[
            { key: "name", label: "Algorithm", render: (r) => <span className={cx(r.name === clf.selected_algorithm && "font-semibold")}>{r.name}</span> },
            ...["accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc"].map((k) => ({ key: k, label: k.replace("_", "-").toUpperCase(), align: "right", render: (r) => r[k].toFixed(3) })),
          ]} />
          <div>
            <p className="text-[12.5px] font-semibold mb-2">Confusion matrix (test set)</p>
            <table className="text-[13px] w-full border-separate border-spacing-1">
              <thead><tr><th /><th className="text-muted font-medium text-[12px]">Pred. normal</th><th className="text-muted font-medium text-[12px]">Pred. suspicious</th></tr></thead>
              <tbody>
                <tr><th className="text-left text-muted font-medium text-[12px]">Actual normal</th><td className="bg-brand-50 rounded p-2 text-center num">{number(cm[0][0])}</td><td className="bg-warn-50 rounded p-2 text-center num">{number(cm[0][1])}</td></tr>
                <tr><th className="text-left text-muted font-medium text-[12px]">Actual suspicious</th><td className="bg-warn-50 rounded p-2 text-center num">{number(cm[1][0])}</td><td className="bg-brand-50 rounded p-2 text-center num">{number(cm[1][1])}</td></tr>
              </tbody>
            </table>
            <p className="text-[12.5px] font-semibold mt-4 mb-2">Top features</p>
            <ul className="space-y-1.5">{clf.feature_importance.slice(0, 6).map(([f, v]) => <li key={f} className="text-[12px]"><div className="flex justify-between"><span>{f}</span><span className="num">{v.toFixed(3)}</span></div><ScoreBar value={v} max={clf.feature_importance[0][1]} tone="bg-brand-500" /></li>)}</ul>
          </div>
        </div>
      </Card>
      <Card>
        <CardHeader title="2 · Monthly outflow regressor" subtitle={`${reg.task} · ${number(reg.dataset_rows)} customer-months`} action={<Badge tone="brand">Selected: {reg.selected_algorithm}</Badge>} />
        <div className="px-5 pb-5">
          <DataTable dense rowKey="name" rows={Object.entries(reg.candidates).map(([name, v]) => ({ name, ...v }))} columns={[
            { key: "name", label: "Algorithm", render: (r) => <span className={cx(r.name === reg.selected_algorithm && "font-semibold")}>{r.name}</span> },
            { key: "MAE", label: "MAE", align: "right", render: (r) => money(r.MAE, 0) }, { key: "RMSE", label: "RMSE", align: "right", render: (r) => money(r.RMSE, 0) },
            { key: "MSE", label: "MSE", align: "right", render: (r) => r.MSE.toExponential(3) }, { key: "R2", label: "R²", align: "right", render: (r) => r.R2.toFixed(4) },
          ]} />
          <p className="text-[12px] text-muted mt-2">Selection: {reg.selection_criterion}. Features: {reg.features.join(", ")}. An R² around 0.35 means spending is only partly predictable; the forecast is used as a soft deviation signal, never alone.</p>
        </div>
      </Card>
      <Card>
        <CardHeader title="3 · Customer segmentation (KMeans)" subtitle={`${number(seg.customers)} customers · k chosen by silhouette`} action={<Badge tone="brand">k = {seg.selected_k}</Badge>} />
        <div className="px-5 pb-5 grid lg:grid-cols-[1fr_2fr] gap-5">
          <div><p className="text-[12.5px] font-semibold mb-2">Silhouette score by k</p>
            <ul className="space-y-1.5">{Object.entries(seg.silhouette_by_k).map(([k, v]) => <li key={k} className="text-[12.5px]"><div className="flex justify-between"><span>k = {k}</span><span className="num">{v.toFixed(4)}</span></div><ScoreBar value={v} max={0.5} tone={Number(k) === seg.selected_k ? "bg-brand-500" : "bg-line"} /></li>)}</ul></div>
          <DataTable dense rowKey="cluster" rows={seg.profiles} columns={[
            { key: "name", label: "Segment", render: (r) => <span className="font-medium">{r.name}</span> }, { key: "customers", label: "Customers", align: "right" },
            { key: "avg_amount", label: "Avg txn", align: "right", render: (r) => money(r.avg_amount, 0) }, { key: "txns_per_month", label: "Txns/mo", align: "right" },
            { key: "cash_share", label: "Cash", align: "right", render: (r) => pct(r.cash_share, 0) }, { key: "international_share", label: "Intl", align: "right", render: (r) => pct(r.international_share, 1) },
            { key: "night_share", label: "Night", align: "right", render: (r) => pct(r.night_share, 1) },
          ]} />
        </div>
      </Card>
      {m.anomaly_detection_experiment && (
        <Card className="p-5"><h3 className="font-semibold">Experiment: {m.anomaly_detection_experiment.algorithm} (not deployed)</h3>
          <p className="text-[13px] text-ink/80 mt-1">ROC-AUC against labels {m.anomaly_detection_experiment.roc_auc_vs_labels} · precision@{m.anomaly_detection_experiment.k} {m.anomaly_detection_experiment.precision_at_k}. {m.anomaly_detection_experiment.note}</p></Card>
      )}
    </div>
  );
}

function Result({ r, children }) {
  if (!r) return null;
  if (r.error) return <ErrorState error={r.error} className="mt-4" />;
  if (!r.data) return null;
  return <div className="mt-4 rounded-xl border border-brand-100 bg-brand-50/50 p-4">{children(r.data)}</div>;
}

function F({ form, name, label, type = "number", step = "any", children }) {
  return <Field label={label} htmlFor={name}>{children || <Input id={name} type={type} step={step} {...form.register(name, { required: true })} />}</Field>;
}

function Predict() {
  const [tr, setTr] = useState(null); const [orr, setOr] = useState(null); const [sr, setSr] = useState(null);
  const t = useForm({ defaultValues: { amount: 950000, txn_type: "DEPOSIT", channel: "BRANCH", hour: 14, is_weekend: false, country_risk: 0, is_international: false, txn_count_1h: 1, txn_count_24h: 3, amount_to_avg_ratio: 6, account_age_days: 400, customer_risk: "LOW", monthly_income: 60000, days_since_last_activity: 2, inflow_48h: 0 } });
  const o = useForm({ defaultValues: { lag1_outflow: 45000, lag2_outflow: 42000, lag3_outflow: 51000, lag1_inflow: 90000, lag1_txn_count: 14, annual_income: 1200000, risk_num: 0 } });
  const s = useForm({ defaultValues: { avg_amount: 25000, txns_per_month: 9, international_share: 0, cash_share: 0.3, night_share: 0, annual_income: 900000 } });
  const num = (v) => Object.fromEntries(Object.entries(v).map(([k, x]) => [k, typeof x === "string" && x !== "" && !Number.isNaN(Number(x)) ? Number(x) : x]));
  const call = (fn, set) => async (v) => { set({ loading: true }); try { set({ data: await fn(num(v)) }); } catch (e) { set({ error: apiError(e) }); } };
  return (
    <div className="grid gap-5 xl:grid-cols-3">
      <Card className="p-5 xl:col-span-2">
        <h3 className="font-semibold">Classify a transaction</h3>
        <p className="text-[12.5px] text-muted mb-4">Builds the same 16 features the AML engine uses and calls the deployed classifier.</p>
        <form onSubmit={t.handleSubmit(call(ML.predictTxn, setTr))} className="grid gap-3 sm:grid-cols-3">
          <F form={t} name="amount" label="Amount (₹)" />
          <F form={t} name="txn_type" label="Type"><Select id="txn_type" {...t.register("txn_type")}>{["DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT"].map((x) => <option key={x}>{x}</option>)}</Select></F>
          <F form={t} name="channel" label="Channel"><Select id="channel" {...t.register("channel")}>{["WEB", "MOBILE", "BRANCH", "ATM"].map((x) => <option key={x}>{x}</option>)}</Select></F>
          <F form={t} name="hour" label="Hour (0–23)" /><F form={t} name="country_risk" label="Country risk (0–15)" />
          <F form={t} name="customer_risk" label="Customer risk"><Select id="customer_risk" {...t.register("customer_risk")}>{["LOW", "MEDIUM", "HIGH", "CRITICAL"].map((x) => <option key={x}>{x}</option>)}</Select></F>
          <F form={t} name="txn_count_1h" label="Txns in last hour" /><F form={t} name="txn_count_24h" label="Txns in last 24h" /><F form={t} name="amount_to_avg_ratio" label="Amount ÷ 90d average" />
          <F form={t} name="account_age_days" label="Account age (days)" /><F form={t} name="monthly_income" label="Monthly income (₹)" /><F form={t} name="days_since_last_activity" label="Days since last activity" />
          <F form={t} name="inflow_48h" label="Inflow in last 48h (₹)" />
          <label className="flex items-center gap-2 text-[13px] mt-6"><input type="checkbox" className="accent-brand-600" {...t.register("is_international")} />International</label>
          <label className="flex items-center gap-2 text-[13px] mt-6"><input type="checkbox" className="accent-brand-600" {...t.register("is_weekend")} />Weekend</label>
          <div className="sm:col-span-3"><Button type="submit" icon={BrainCircuit} loading={tr?.loading}>Predict</Button></div>
        </form>
        <Result r={tr}>{(d) => (
          <div>
            <div className="flex flex-wrap items-baseline gap-3"><span className="num text-[26px] font-bold">{pct(d.probability_suspicious)}</span><span className="text-muted text-[13px]">probability suspicious</span>
              <Badge tone={d.predicted_label === "SUSPICIOUS" ? "risk" : "ok"}>{titleCase(d.predicted_label)}</Badge><Badge>{titleCase(d.risk_band)} band</Badge></div>
            <p className="text-[12.5px] mt-1">Confidence in predicted class: <b className="num">{pct(Math.max(d.probability_suspicious, 1 - d.probability_suspicious))}</b> · {d.algorithm} v{d.version}</p>
            <details className="mt-2 text-[12.5px]"><summary className="cursor-pointer text-muted">Engineered features sent to the model</summary><pre className="mt-2 whitespace-pre-wrap text-[11.5px]">{JSON.stringify(d.features, null, 1)}</pre></details>
            <p className="text-[12px] text-muted mt-2">Limitations: {d.limitations}</p>
          </div>
        )}</Result>
      </Card>
      <div className="space-y-5">
        <Card className="p-5">
          <h3 className="font-semibold">Forecast next month's outflow</h3>
          <form onSubmit={o.handleSubmit(call(ML.predictOutflow, setOr))} className="grid gap-3 grid-cols-2 mt-3">
            <F form={o} name="lag1_outflow" label="Outflow last month" /><F form={o} name="lag2_outflow" label="2 months ago" /><F form={o} name="lag3_outflow" label="3 months ago" />
            <F form={o} name="lag1_inflow" label="Inflow last month" /><F form={o} name="lag1_txn_count" label="Txns last month" /><F form={o} name="annual_income" label="Annual income" />
            <F form={o} name="risk_num" label="Risk"><Select id="risk_num" {...o.register("risk_num")}><option value={0}>Low</option><option value={1}>Medium</option><option value={2}>High</option><option value={3}>Critical</option></Select></F>
            <div className="col-span-2"><Button type="submit" loading={orr?.loading}>Forecast</Button></div>
          </form>
          <Result r={orr}>{(d) => <><p className="num text-[22px] font-bold">{money(d.predicted_monthly_outflow, 0)}</p><p className="text-[12px] text-muted">{d.algorithm} v{d.version} · typical error ±{money(d.test_mae, 0)} (test MAE) · R² {d.test_r2}</p></>}</Result>
        </Card>
        <Card className="p-5">
          <h3 className="font-semibold">Assign a behaviour segment</h3>
          <form onSubmit={s.handleSubmit(call(ML.predictSegment, setSr))} className="grid gap-3 grid-cols-2 mt-3">
            <F form={s} name="avg_amount" label="Avg txn (₹)" /><F form={s} name="txns_per_month" label="Txns / month" /><F form={s} name="cash_share" label="Cash share (0–1)" />
            <F form={s} name="international_share" label="Intl share (0–1)" /><F form={s} name="night_share" label="Night share (0–1)" /><F form={s} name="annual_income" label="Annual income" />
            <div className="col-span-2"><Button type="submit" loading={sr?.loading}>Assign segment</Button></div>
          </form>
          <Result r={sr}>{(d) => <><p className="font-semibold text-[16px]">{d.segment}</p><p className="text-[12.5px]">{d.description}</p><p className="text-[12px] text-muted mt-1">KMeans cluster {d.cluster} · v{d.version}</p></>}</Result>
        </Card>
      </div>
    </div>
  );
}

function History() {
  const { data, loading, error, reload } = useAsync(() => ML.predictions(), []);
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading) return <Skeleton className="h-40" />;
  return (
    <Card><DataTable rows={data} empty={<p className="p-6 text-muted text-[13px]">No predictions yet. Use the Predict tab.</p>} columns={[
      { key: "created_at", label: "When", render: (p) => timeAgo(p.created_at) }, { key: "model", label: "Model", render: (p) => titleCase(p.model) }, { key: "user", label: "By" },
      { key: "out", label: "Output", render: (p) => <span className="text-[12.5px]">{p.output.probability_suspicious != null ? `${pct(p.output.probability_suspicious)} suspicious` : p.output.predicted_monthly_outflow != null ? money(p.output.predicted_monthly_outflow, 0) : p.output.segment}</span> },
    ]} /></Card>
  );
}

export default function MLModels() {
  const toast = useToast();
  const { isAdmin } = useAuth();
  const [tab, setTab] = useState("overview");
  const { data, loading, error, reload } = useAsync(() => ML.models(), []);
  const [busy, setBusy] = useState(false);
  const reloadModels = async () => { setBusy(true); try { await ML.reload(); toast.success("Model artifacts reloaded from disk."); reload(); } catch (e) { toast.error(apiError(e).message); } finally { setBusy(false); } };
  const ready = data && data.metrics && data.metrics.transaction_risk_classifier;
  return (
    <>
      <PageHeader eyebrow="ML & predictive analytics" title="Machine learning workspace" subtitle="Three scikit-learn models trained offline (python -m ml.run_pipeline), saved with joblib and served by the API."
        actions={<><SyntheticTag />{isAdmin && <Button variant="secondary" icon={RefreshCcw} loading={busy} onClick={reloadModels}>Reload artifacts</Button>}</>} />
      <Tabs className="mb-5" value={tab} onChange={setTab} tabs={[{ value: "overview", label: "Models & metrics" }, { value: "evaluation", label: "Evaluation & monitoring" }, { value: "predict", label: "Predict" }, { value: "eda", label: "EDA & figures" }, { value: "history", label: "Prediction log" }]} />
      {error ? <ErrorState error={error} onRetry={reload} /> : loading ? <Skeleton className="h-96" /> : !ready ? (
        <Notice tone="warn" title="Models have not been trained yet">Run <code>cd backend && python -m ml.run_pipeline</code> to generate the dataset, train the models and write metrics.json.</Notice>
      ) : tab === "overview" ? <Overview m={data.metrics} status={data.status} /> : tab === "evaluation" ? <MLEvaluation /> : tab === "predict" ? <Predict /> : tab === "history" ? <History /> : (
        <div className="grid gap-5 md:grid-cols-2">
          {FIGS.filter(([f]) => (data.metrics.figures || []).includes(f)).map(([f, label]) => (
            <Card key={f} className="p-4"><p className="font-medium text-[13.5px] mb-3">{label}</p><AuthImage src={`/ml/figures/${f}`} alt={label} className="w-full rounded-lg border border-line" /></Card>
          ))}
        </div>
      )}
    </>
  );
}
