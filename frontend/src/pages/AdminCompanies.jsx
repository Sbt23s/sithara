import { vUrl } from "../validators";
import { useState } from "react";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { dateText } from "../utils";
import { COMPANY_TONE } from "../labels";
import { Alert, Badge, Button, Card, EmptyState, ErrorState, Field, Modal, PageHeader, Select, Spinner, Textarea } from "../components/ui";

const STATUSES = ["Verified", "Verification Required", "Unverified"];
const isUrl = (v) => /^https?:\/\//i.test(v);

function AddCompany({ onClose, onSaved }) {
  const toast = useToast();
  const [form, setForm] = useState({ name: "", registration_no: "", website: "" });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const submit = async (e) => {
    e.preventDefault(); setError("");
    const found = {};
    if (form.name.trim().length < 2) found.name = "Enter the company name (at least 2 characters).";
    else if (form.name.trim().length > 150) found.name = "Company name must be at most 150 characters.";
    if (vUrl(form.website)) found.website = vUrl(form.website);
    if (form.registration_no.trim().length > 60) found.registration_no = "Registration number must be at most 60 characters.";
    setErrors(found);
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      await api.post("/admin/companies", { name: form.name.trim(), registration_no: form.registration_no.trim() || null, website: form.website.trim() || null });
      toast.success("Company added (Verification Required)");
      onSaved();
    } catch (err) { setError(errorText(err)); } finally { setSaving(false); }
  };
  return (
    <Modal title="Add insurance company" onClose={onClose}
      footer={<><Button variant="secondary" type="button" onClick={onClose}>Cancel</Button><Button type="submit" form="company-form" loading={saving}>Add company</Button></>}>
      {error && <Alert>{error}</Alert>}
      <form id="company-form" onSubmit={submit} noValidate>
        <Field label="Company name" name="name" value={form.name} onChange={change} error={errors.name} />
        <Field label="Registration number (optional)" name="registration_no" value={form.registration_no} onChange={change} />
        <Field label="Official website (optional)" name="website" placeholder="https://" value={form.website} onChange={change} error={errors.website} />
        <p className="muted small">New companies start as "Verification Required" until you verify them.</p>
      </form>
    </Modal>
  );
}

function ReviewCompany({ company, onClose, onSaved }) {
  const toast = useToast();
  const [form, setForm] = useState({
    verification_status: company.verification_status, registration_no: company.registration_no || "",
    website: company.website || "", notes: company.notes || "",
  });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const submit = async (e) => {
    e.preventDefault(); setError("");
    const found = {};
    if (form.verification_status === "Verified" && !form.registration_no.trim()) found.registration_no = "Add the registration number before marking as Verified.";
    if (form.verification_status === "Unverified" && form.notes.trim().length < 5) found.notes = "Give the reason (at least 5 characters).";
    if (vUrl(form.website)) found.website = vUrl(form.website);
    if (form.notes.length > 255) found.notes = "Notes must be at most 255 characters.";
    setErrors(found);
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      await api.patch(`/admin/companies/${company.id}/verification`, {
        verification_status: form.verification_status, notes: form.notes.trim() || null,
        registration_no: form.registration_no.trim() || undefined, website: form.website.trim() || undefined,
      });
      toast.success(`${company.name}: ${form.verification_status}`);
      onSaved();
    } catch (err) { setError(errorText(err)); } finally { setSaving(false); }
  };
  return (
    <Modal title={`Verify: ${company.name}`} onClose={onClose}
      footer={<><Button variant="secondary" type="button" onClick={onClose}>Cancel</Button><Button type="submit" form="verify-form" loading={saving}>Save</Button></>}>
      {error && <Alert>{error}</Alert>}
      <form id="verify-form" onSubmit={submit} noValidate>
        <Select label="Verification status" name="verification_status" value={form.verification_status} onChange={change}>
          {STATUSES.map((s) => <option key={s}>{s}</option>)}
        </Select>
        <Field label="Registration number" name="registration_no" value={form.registration_no} onChange={change} error={errors.registration_no}
               hint="Check it against the regulator's official register before marking Verified." />
        <Field label="Official website" name="website" placeholder="https://" value={form.website} onChange={change} error={errors.website} />
        <Textarea label="Notes" name="notes" value={form.notes} onChange={change} error={errors.notes} maxLength={255}
                  hint="Required when marking a company as Unverified." />
      </form>
    </Modal>
  );
}

function History({ company, onClose }) {
  const { data, loading, error } = useApi(`/admin/companies/${company.id}/history`);
  return (
    <Modal title={`Verification history: ${company.name}`} wide onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      {error && <Alert>{error}</Alert>}
      {loading && !data && <Spinner />}
      {data && data.length === 0 && <p className="muted">No verification changes have been recorded for this company yet.</p>}
      {data && data.length > 0 && (
        <div className="table-wrap"><table data-testid="history-table">
          <thead><tr><th>When</th><th>Change</th><th>Registration no.</th><th>Reason / notes</th><th>By</th></tr></thead>
          <tbody>{data.map((h) => (
            <tr key={h.id}>
              <td>{dateText(h.changed_at)}</td>
              <td>{h.previous_status ? `${h.previous_status} → ` : ""}<Badge tone={COMPANY_TONE[h.status]}>{h.status}</Badge></td>
              <td>{h.registration_number || "-"}</td><td className="cell-sub">{h.reason || "-"}</td><td>{h.changed_by || "-"}</td>
            </tr>))}</tbody>
        </table></div>
      )}
    </Modal>
  );
}

export default function AdminCompanies() {
  const { data, loading, error, reload } = useApi("/admin/companies");
  const [adding, setAdding] = useState(false);
  const [reviewing, setReviewing] = useState(null);
  const [history, setHistory] = useState(null);
  const [status, setStatus] = useState("");
  const header = <PageHeader title="Insurance Companies" subtitle="Verify companies before customers rely on their policies."
    actions={<Button onClick={() => setAdding(true)}>+ Add company</Button>} />;
  if (error && !data) return <>{header}<ErrorState message={error} onRetry={reload} /></>;
  if (loading && !data) return <>{header}<Spinner /></>;
  const shown = data.filter((c) => !status || c.verification_status === status);

  return (
    <>
      {header}
      <div className="filters">
        <Select label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All</option>{STATUSES.map((s) => <option key={s}>{s}</option>)}
        </Select>
      </div>
      {shown.length === 0 ? <Card><EmptyState title="No companies" text="No company matches this filter." /></Card> : (
        <Card>
          <div className="table-wrap"><table>
            <thead><tr><th>Company</th><th>Registration no.</th><th>Website</th><th className="num">Policies</th><th>Status</th><th>Last verified</th><th>Notes</th><th></th></tr></thead>
            <tbody>
              {shown.map((c) => (
                <tr key={c.id}>
                  <td><strong>{c.name}</strong></td>
                  <td>{c.registration_no || <span className="cell-sub">-</span>}</td>
                  <td>{c.website ? <a href={c.website} target="_blank" rel="noopener noreferrer">{c.website.replace(/^https?:\/\//, "")}</a> : <span className="cell-sub">-</span>}</td>
                  <td className="num">{c.policy_count}</td>
                  <td><Badge tone={COMPANY_TONE[c.verification_status]}>{c.verification_status}</Badge>
                    {c.recheck_due && <> <Badge tone="amber">Re-check due</Badge></>}</td>
                  <td>{c.last_verified_at ? <>{dateText(c.last_verified_at)}<div className="cell-sub">by {c.last_verified_by || "-"}</div></> : <span className="cell-sub">Never recorded</span>}</td>
                  <td className="cell-sub">{c.notes || ""}</td>
                  <td><Button variant="secondary" className="btn-sm" onClick={() => setReviewing(c)}>Verify</Button>{" "}
                      <Button variant="secondary" className="btn-sm" onClick={() => setHistory(c)}>History</Button></td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}
      {adding && <AddCompany onClose={() => setAdding(false)} onSaved={() => { setAdding(false); reload(); }} />}
      {history && <History company={history} onClose={() => setHistory(null)} />}
      {reviewing && <ReviewCompany company={reviewing} onClose={() => setReviewing(null)} onSaved={() => { setReviewing(null); reload(); }} />}
    </>
  );
}
