import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { dateTimeText } from "../utils";
import { Alert, Badge, Button, Card, ErrorState, Field, Modal, PageHeader, Spinner } from "../components/ui";

function Outbox({ onClose }) {
  const { data } = useApi("/admin/outbox");
  const [open, setOpen] = useState(null);
  return (
    <Modal title="Email outbox" wide onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      <p className="muted small">Every email the system sends is recorded here. "logged" means no SMTP server is configured, so the email was recorded but not delivered (development mode).</p>
      {!data ? <Spinner /> : data.length === 0 ? <p className="muted">No emails yet.</p> : (
        <div className="table-wrap"><table className="table"><thead><tr><th>When</th><th>To</th><th>Subject</th><th>Status</th></tr></thead><tbody>
          {data.map((m) => (
            <tr key={m.id} className="clickable" onClick={() => setOpen(open === m.id ? null : m.id)}>
              <td>{dateTimeText(m.created_at)}</td><td>{m.to_email}</td>
              <td>{m.subject}{open === m.id && <pre className="mail-body">{m.body}{m.error ? `\n\nError: ${m.error}` : ""}</pre>}</td>
              <td><Badge tone={m.status === "sent" ? "green" : m.status === "failed" ? "red" : "gray"}>{m.status}</Badge></td></tr>))}
        </tbody></table></div>
      )}
    </Modal>
  );
}

function HeroCard() {
  const toast = useToast();
  const { data, reload } = useApi("/public/branding");
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState("");
  const src = data?.custom_hero ? `${import.meta.env.VITE_API_URL}/public/hero-image?v=${encodeURIComponent(data.hero_version || "")}` : "/login-hero.png";
  const upload = async (e) => {
    const f = e.target.files[0];
    e.target.value = "";
    if (!f) return;
    if (!/\.(png|jpe?g|webp)$/i.test(f.name)) return toast.error("Use a PNG, JPG or WEBP image.");
    if (f.size > 8 * 1024 * 1024) return toast.error("Image is larger than 8 MB.");
    setBusy(true);
    try {
      const fd = new FormData(); fd.append("image", f);
      const r = await api.post("/admin/branding/hero", fd);
      setInfo(`Uploaded ${r.data.width} x ${r.data.height}${r.data.four_k ? " (4K, sharp on every screen)" : r.data.width < 1920 ? " (low resolution: may look soft on large screens, 3840 x 2160 is ideal)" : ""}`);
      toast.success("Login image changed. It is live now.");
      reload();
    } catch (err) { toast.error(errorText(err)); } finally { setBusy(false); }
  };
  const reset = async () => {
    setBusy(true);
    try { await api.delete("/admin/branding/hero"); setInfo(""); toast.success("Default login image restored."); reload(); }
    catch (err) { toast.error(errorText(err)); } finally { setBusy(false); }
  };
  return (
    <div style={{ marginTop: 14 }}>
      <div className="field-label">Login page image (left side)</div>
      <img src={src} alt="Login page preview" style={{ width: "100%", maxWidth: 420, aspectRatio: "16/9", objectFit: "cover", borderRadius: 12, border: "1px solid var(--border)", display: "block", margin: "8px 0" }} />
      <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
        <label className="btn btn-secondary" style={{ cursor: "pointer" }}>
          {busy ? "Working..." : "Upload new image"}
          <input type="file" accept=".png,.jpg,.jpeg,.webp" onChange={upload} disabled={busy} hidden />
        </label>
        <Button variant="secondary" disabled={busy || !data?.custom_hero} onClick={reset}>Use default image</Button>
        <a className="btn btn-secondary" href="/login" target="_blank" rel="noreferrer">Open login page</a>
      </div>
      <p className="cell-sub" style={{ marginTop: 6 }}>PNG, JPG or WEBP, up to 8 MB. Best result: wide photo, 3840 x 2160 (4K) or at least 1920 x 1080. {info}</p>
    </div>
  );
}

function MlCard() {
  return (
    <Card title="Fraud model (machine learning)">
      <p className="muted small">Training, versions, rollback, CSV import, simulator and monitoring are on their own page.</p>
      <Link className="btn btn-secondary" to="/admin/ml">Open ML Model page</Link>
    </Card>
  );
}

function ChatbotCard() {
  return (
    <Card title="AI Chatbot &amp; Knowledge Base (RAG)">
      <p className="muted small">Configure AI providers, API keys, models, Tamil/English voice settings, role policies, analytics, and Knowledge Base documents.</p>
      <div className="row" style={{ gap: 8 }}>
        <Link className="btn btn-secondary" to="/admin/chatbot">Open AI Chatbot Config</Link>
        <Link className="btn btn-secondary" to="/admin/knowledge">Open Knowledge Base</Link>
      </div>
    </Card>
  );
}

export default function AdminSettings() {
  const toast = useToast();
  const { data, error, reload } = useApi("/admin/settings");
  const [form, setForm] = useState({});
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [testTo, setTestTo] = useState("");
  const [outbox, setOutbox] = useState(false);
  const [busy, setBusy] = useState("");

  useEffect(() => { if (data) setForm(Object.fromEntries(data.map((s) => [s.key, s.type === "bool" ? !!s.value : s.value]))); }, [data]);
  const header = <PageHeader title="System Settings" subtitle="Changes apply immediately. No restart needed." />;
  if (error && !data) return <>{header}<ErrorState message={error} onRetry={reload} /></>;
  if (!data) return <>{header}<Spinner /></>;

  const groups = [...new Set(data.map((s) => s.group))];
  const dirty = data.some((s) => (s.type === "secret" ? form[s.key] !== "" : form[s.key] !== (s.type === "bool" ? !!s.value : s.value)));
  const set = (k, v) => { setForm({ ...form, [k]: v }); setErrors({ ...errors, [k]: undefined }); };

  const save = async () => {
    setSaving(true); setErrors({});
    try {
      const values = {};
      data.forEach((s) => { const v = form[s.key]; if (s.type === "secret" ? v !== "" : v !== (s.type === "bool" ? !!s.value : s.value)) values[s.key] = v; });
      await api.put("/admin/settings", { values });
      toast.success("Settings saved and active now");
      reload();
    } catch (err) {
      const e = err.response?.data?.detail?.errors;
      if (e) { setErrors(e); toast.error("Please fix the highlighted values."); } else toast.error(errorText(err));
    } finally { setSaving(false); }
  };
  const action = async (name, fn, okMsg) => {
    setBusy(name);
    try { const r = await fn(); toast.success(okMsg(r)); } catch (e) { toast.error(errorText(e)); } finally { setBusy(""); }
  };

  return (
    <>
      {header}
      <Alert tone="blue">ML thresholds, OCR, upload limits, reminders and email are controlled here. Newly submitted claims use the new values straight away; existing claims keep the score they already have.</Alert>
      <MlCard />
      <ChatbotCard />
      {groups.map((g) => (
        <Card key={g} title={g}>
          <div className="form-grid">
            {data.filter((s) => s.group === g).map((s) => s.type === "bool" ? (
              <label key={s.key} className="check-row span-2">
                <input type="checkbox" checked={!!form[s.key]} onChange={(e) => set(s.key, e.target.checked)} />
                <span><strong>{s.label}</strong><br /><span className="cell-sub">{s.help}</span></span>
              </label>
            ) : (
              <Field key={s.key} label={s.label} name={s.key}
                type={s.type === "int" ? "number" : s.type === "secret" ? "password" : "text"}
                min={s.min ?? undefined} max={s.max ?? undefined}
                placeholder={s.type === "secret" ? (s.is_set ? "(saved, type to replace)" : "not set") : undefined}
                value={form[s.key] ?? ""} onChange={(e) => set(s.key, e.target.value)}
                error={errors[s.key]} hint={s.help || undefined} autoComplete={s.type === "secret" ? "new-password" : "off"} data-lpignore="true" />
            ))}
          </div>
          {g === "Branding" && <HeroCard />}
          {g === "Email" && (
            <div className="row" style={{ gap: 8, flexWrap: "wrap", marginTop: 8 }}>
              <input className="input" style={{ maxWidth: 260 }} placeholder="Send test email to..." value={testTo} onChange={(e) => setTestTo(e.target.value)} />
              <Button variant="secondary" loading={busy === "mail"} disabled={dirty} title={dirty ? "Save first" : ""}
                onClick={() => action("mail", () => api.post("/admin/settings/test-email", { to_email: testTo }).then((r) => { if (r.data.status === "failed") throw new Error(r.data.error); return r.data; }),
                  (r) => r.status === "sent" ? "Test email delivered" : "Recorded in outbox (no SMTP configured)")}>Send test email</Button>
              <Button variant="secondary" onClick={() => setOutbox(true)}>View email outbox</Button>
            </div>
          )}
          {g === "Reminders" && (
            <div style={{ marginTop: 8 }}>
              <Button variant="secondary" loading={busy === "rem"} onClick={() => action("rem", () => api.post("/admin/run-reminders").then((r) => r.data), (r) => `${r.created} new reminder${r.created === 1 ? "" : "s"} created`)}>Run reminders now</Button>
              <span className="cell-sub"> Reminders also run automatically every hour.</span>
            </div>
          )}
        </Card>
      ))}
      <div className="sticky-save">
        <Button loading={saving} disabled={!dirty} onClick={save}>Save settings</Button>
        <Button variant="secondary" disabled={!dirty} onClick={() => { setErrors({}); setForm(Object.fromEntries(data.map((s) => [s.key, s.type === "bool" ? !!s.value : s.value]))); }}>Discard changes</Button>
      </div>
      {outbox && <Outbox onClose={() => setOutbox(false)} />}
    </>
  );
}
