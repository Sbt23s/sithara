import { useState } from "react";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { dateTimeText } from "../utils";
import { RISK_TONE } from "../labels";
import { Alert, Badge, Button, Card, ErrorState, Field, PageHeader, Select, Spinner, StatCard } from "../components/ui";

const SOURCE = { synthetic: "Demo data", csv: "Uploaded CSV", feedback: "Reviewer decisions" };

function Models({ data, reload }) {
  const toast = useToast();
  const [busy, setBusy] = useState(0);
  const activate = async (m) => {
    if (!window.confirm(`Make model ${m.version} the live model? New claims will be scored with it immediately.`)) return;
    setBusy(m.id);
    try { await api.post(`/admin/ml/activate/${m.id}`); toast.success(`${m.version} is now live`); reload(); }
    catch (e) { toast.error(errorText(e)); } finally { setBusy(0); }
  };
  return (
    <Card title="Model versions">
      <p className="cell-sub">Every training run is saved as a new version. Activating any version switches scoring live; activating an older one is a rollback.</p>
      <div className="table-wrap"><table className="table"><thead><tr><th>Version</th><th>Source</th><th>Claims used</th><th>AUC (RF / LR)</th><th>Precision / Recall</th><th>F1-score</th><th>Trained</th><th></th></tr></thead><tbody>
        {data.models.map((m) => (
          <tr key={m.id}>
            <td><strong>{m.version}</strong> {m.is_active ? <Badge tone="green">Live</Badge> : null}</td>
            <td>{SOURCE[m.source] || m.source}<div className="cell-sub">{m.notes}</div></td>
            <td>{m.samples || "-"}</td>
            <td>{m.rf_auc ?? "-"} / {m.lr_auc ?? "-"}</td>
            <td>{m.precision_at_flag ?? "-"} / {m.recall_at_flag ?? "-"}</td>
            <td data-testid="f1-cell">{m.f1 ?? "-"}</td>
            <td>{dateTimeText(m.created_at)}<div className="cell-sub">{m.trained_by || "system"}</div></td>
            <td>{!m.is_active && <Button variant="secondary" loading={busy === m.id} onClick={() => activate(m)}>Activate</Button>}</td>
          </tr>))}
      </tbody></table></div>
      {data.active?.confusion && (
        <>
          <h4>Confusion matrix of the live model ({data.active.version}, hold-out test data)</h4>
          <ConfusionMatrix c={data.active.confusion} f1={data.active.f1} accuracy={data.active.accuracy} />
        </>
      )}
    </Card>
  );
}

function Train({ data, reload }) {
  const toast = useToast();
  const [busy, setBusy] = useState("");
  const [file, setFile] = useState(null);
  const [blend, setBlend] = useState(true);
  const [activate, setActivate] = useState(false);
  const [result, setResult] = useState(null);
  const d = data.data;

  const done = (m) => { setResult(m); toast.success(`Model ${m.version} trained (AUC ${m.rf_auc})`); reload(); };
  const run = async (key, fn) => { setBusy(key); setResult(null); try { done((await fn()).data); } catch (e) { toast.error(errorText(e)); } finally { setBusy(""); } };
  const fromFeedback = () => run("fb", () => api.post("/admin/ml/train", { source: "feedback", activate }));
  const demo = () => run("demo", () => api.post("/admin/ml/train", { source: "synthetic", activate }));
  const fromCsv = () => {
    if (!file) return toast.error("Choose a CSV file first");
    const fd = new FormData();
    fd.append("file", file); fd.append("blend_feedback", blend); fd.append("activate", activate);
    run("csv", () => api.post("/admin/ml/train-csv", fd));
  };
  const template = async () => {
    const res = await api.get("/admin/ml/template.csv", { responseType: "blob" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(res.data); a.download = "claimguard-training-template.csv";
    document.body.appendChild(a); a.click(); a.remove();
  };
  const ready = d.labelled >= d.min_rows && Math.min(d.fraud, d.genuine) >= d.min_per_class;

  return (
    <Card title="Train a new model">
      <Alert tone="amber">The first model is trained on computer-generated demo data. For real accuracy, train on your insurer's historical claims (CSV) and on your reviewers' own decisions. Real fraud data is confidential, so it must come from your client.</Alert>
      <div className="grid-2">
        <div>
          <h4>1. From reviewer decisions</h4>
          <p className="cell-sub">Every Approve / Reject (with the fraud choice) becomes a labelled example. Labelled so far: <strong>{d.labelled}</strong> of {d.claims_total} claims ({d.fraud} fraud, {d.genuine} genuine). Needs {d.min_rows}+ claims with at least {d.min_per_class} of each kind.</p>
          <Button variant="secondary" disabled={!ready || !!busy} loading={busy === "fb"} onClick={fromFeedback}>Train from reviewer decisions</Button>
        </div>
        <div>
          <h4>2. From a CSV of historical claims</h4>
          <p className="cell-sub">Columns: claim_amount, coverage_amount, policy_start_date, incident_date, prior_claims, days_since_last, insurer_verified, policy_type, duplicate, is_fraud (0/1).</p>
          <input type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files[0] || null)} />
          <label className="check"><input type="checkbox" checked={blend} onChange={(e) => setBlend(e.target.checked)} /> Also include reviewer decisions</label>
          <div className="row">
            <Button loading={busy === "csv"} disabled={!!busy} onClick={fromCsv}>Train from CSV</Button>
            <Button variant="secondary" onClick={template}>Download CSV template</Button>
          </div>
        </div>
      </div>
      <label className="check"><input type="checkbox" checked={activate} onChange={(e) => setActivate(e.target.checked)} /> Make the new model live immediately (otherwise it is saved as a candidate)</label>
      <div className="row"><Button variant="secondary" disabled={!!busy} loading={busy === "demo"} onClick={demo}>Retrain demo model</Button></div>
      {result && (
        <Alert tone="green">
          Trained {result.version} on {result.samples} claims. AUC {result.rf_auc} (cross-validated {result.cv_auc ?? "n/a"}), precision {result.precision_at_flag}, recall {result.recall_at_flag}.
          {result.skipped_rows > 0 && ` ${result.skipped_rows} CSV rows were skipped: ${result.row_errors.slice(0, 3).join("; ")}`}
          {" "}{result.rf_auc < 0.65 && "Accuracy is low: this data may not contain enough signal. Compare before activating."}
        </Alert>)}
    </Card>
  );
}

function Simulator() {
  const toast = useToast();
  const [f, setF] = useState({ claim_amount: 100000, coverage_amount: 500000, policy_age_days: 200, prior_claims: 0, days_since_last: "", insurer_verified: "1", duplicate: "0", policy_type: "Health" });
  const [r, setR] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const go = async () => {
    try {
      const res = await api.post("/admin/ml/simulate", {
        claim_amount: Number(f.claim_amount), coverage_amount: Number(f.coverage_amount), policy_age_days: Number(f.policy_age_days),
        prior_claims: Number(f.prior_claims), days_since_last: f.days_since_last === "" ? null : Number(f.days_since_last),
        insurer_verified: f.insurer_verified === "1", duplicate: f.duplicate === "1", policy_type: f.policy_type });
      setR(res.data);
    } catch (e) { toast.error(errorText(e)); }
  };
  return (
    <Card title="Simulator (what-if)">
      <p className="cell-sub">Try a scenario against the live model. Nothing is saved.</p>
      <div className="grid-2">
        <Field label="Claim amount (Rs.)" type="number" value={f.claim_amount} onChange={set("claim_amount")} />
        <Field label="Coverage left (Rs.)" type="number" value={f.coverage_amount} onChange={set("coverage_amount")} />
        <Field label="Policy age at incident (days)" type="number" value={f.policy_age_days} onChange={set("policy_age_days")} />
        <Field label="Earlier claims on this policy" type="number" value={f.prior_claims} onChange={set("prior_claims")} />
        <Field label="Days since last claim (blank = none)" type="number" value={f.days_since_last} onChange={set("days_since_last")} />
        <Select label="Policy type" value={f.policy_type} onChange={set("policy_type")}><option>Life</option><option>Health</option><option>Vehicle</option><option>Property</option></Select>
        <Select label="Insurer verified" value={f.insurer_verified} onChange={set("insurer_verified")}><option value="1">Yes</option><option value="0">No</option></Select>
        <Select label="Duplicate of recent claim" value={f.duplicate} onChange={set("duplicate")}><option value="0">No</option><option value="1">Yes</option></Select>
      </div>
      <Button onClick={go}>Calculate risk</Button>
      {r && (
        <div className="note-box" data-testid="sim-result" style={{ marginTop: 10 }}>
          <strong>Risk score {r.score}/100</strong> <Badge tone={RISK_TONE[r.level]}>{r.level}</Badge> <span className="cell-sub">model {r.model_version}</span>
          <ul>{r.reasons.length ? r.reasons.map((x) => <li key={x}>{x}</li>) : <li>No risk factors found.</li>}</ul>
        </div>)}
    </Card>
  );
}

function ConfusionMatrix({ c, f1, accuracy }) {
  const cell = (v, tone) => <td className={`cm-cell cm-${tone}`}><strong>{v}</strong></td>;
  return (
    <div data-testid="confusion">
      <table className="cm">
        <thead><tr><th></th><th>Predicted: Flagged</th><th>Predicted: Not flagged</th></tr></thead>
        <tbody>
          <tr><th>Actually fraud</th>{cell(c.tp, "good")}{cell(c.fn, "bad")}</tr>
          <tr><th>Actually genuine</th>{cell(c.fp, "bad")}{cell(c.tn, "good")}</tr>
        </tbody>
      </table>
      <p className="cell-sub">
        TP {c.tp} fraud caught, FN {c.fn} fraud missed, FP {c.fp} genuine claims wrongly flagged, TN {c.tn} genuine passed.
        F1-score {f1 ?? "n/a"} (balance of precision and recall; 1.0 is perfect){accuracy != null ? `, accuracy ${accuracy}` : ""}.
      </p>
    </div>
  );
}

function Forecast() {
  const { data: f } = useApi("/admin/ml/forecast");
  if (!f) return <Card title="Claim volume forecast"><Spinner /></Card>;
  const max = Math.max(1, ...f.series.map((p) => p.claims));
  return (
    <Card title="Claim volume forecast (predictive analytics)">
      <div data-testid="forecast">
        {f.estimate != null
          ? <p><strong>Estimated claims in {f.next_month}: {f.estimate}</strong> (trend {f.trend}).</p>
          : <p className="cell-sub">{f.note || "No claims yet."}</p>}
        <div className="hist">{f.series.map((p) => (
          <div key={p.month} className="hist-col" title={`${p.claims} claims`}><div className="hist-bar" style={{ height: `${(p.claims / max) * 100}%` }} /><span>{p.month.slice(2)}</span></div>))}</div>
        <p className="cell-sub">{f.method}. This estimates how many claims to expect, it does not detect fraud.</p>
      </div>
    </Card>
  );
}

function Monitor() {
  const { data: m } = useApi("/admin/ml/monitor");
  if (!m) return <Card title="Live monitor"><Spinner /></Card>;
  const max = Math.max(1, ...m.histogram.map((h) => h.count));
  return (
    <Card title="Live monitor">
      <div className="grid-4" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))" }}>
        <StatCard label="Claims scored" value={m.total} />
        <StatCard label="Average score" value={m.avg_score} />
        <StatCard label="Reviewed by staff" value={m.reviewed} hint="with a fraud label" />
        <StatCard label="Flag precision" value={m.precision ?? "n/a"} hint="flagged claims that were fraud" tone="amber" />
        <StatCard label="Fraud caught" value={m.recall ?? "n/a"} hint="share of fraud that was flagged" tone="green" />
        <StatCard label="F1-score (live)" value={m.f1 ?? "n/a"} hint="from reviewer decisions" tone="blue" />
      </div>
      {m.reviewed > 0 ? (<><h4>Live confusion matrix (reviewed claims)</h4><ConfusionMatrix c={m.confusion} f1={m.f1} accuracy={m.accuracy} /></>)
        : <p className="cell-sub">The live confusion matrix appears after reviewers mark claims as fraud or genuine.</p>}
      <h4>Score distribution</h4>
      <div className="hist" data-testid="hist">
        {m.histogram.map((h) => (
          <div key={h.range} className="hist-col" title={`${h.count} claims`}>
            <div className="hist-bar" style={{ height: `${(h.count / max) * 100}%` }} /><span>{h.range}</span>
          </div>))}
      </div>
      <p className="cell-sub">Claims per model version: {m.by_version.map((v) => `${v.version} (${v.count})`).join(", ") || "none yet"}. Levels: {Object.entries(m.levels).map(([k, v]) => `${k} ${v}`).join(", ") || "none"}.</p>
    </Card>
  );
}

export default function AdminMl() {
  const { data, error, reload } = useApi("/admin/ml/status");
  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Spinner />;
  return (
    <>
      <PageHeader title="ML Model" subtitle="Train, version, activate and monitor the fraud-risk model" />
      <Card title="Live model">
        <p><Badge tone={data.loaded ? "green" : "amber"}>{data.mode}</Badge>{" "}
          {data.active ? <>Version <strong>{data.active.version}</strong> ({SOURCE[data.active.source] || data.active.source}), AUC {data.active.rf_auc ?? "n/a"}</> : "No active version"}</p>
        <p className="cell-sub">Auto-training from reviewer decisions is {data.auto.enabled ? `ON (a candidate is trained after every ${data.auto.min_new} new decisions; ${data.auto.activate ? "it goes live automatically only if it clearly beats the live model on decisions it has not seen" : "you choose when to activate it"})` : "OFF"}. Change it in System Settings, ML &amp; Risk.</p>
      </Card>
      <Models data={data} reload={reload} />
      <Train data={data} reload={reload} />
      <Simulator />
      <Monitor />
      <Forecast />
    </>
  );
}
