import { vAmount, vName, vPolicyNo, vVehicle } from "../validators";
import { useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { inr, dateText, todayISO } from "../utils";
import { COMPANY_TONE, TYPE_TONE, daysText, daysTone } from "../labels";
import { Alert, Badge, Button, Card, EmptyState, ErrorState, Field, Modal, PageHeader, ProgressBar, Select, Spinner } from "../components/ui";

const TYPES = ["Life", "Health", "Vehicle", "Property"];
const COVER_LABEL = { Life: "Sum assured (Rs.)", Health: "Total sum insured (Rs.)", Vehicle: "Insured value / IDV (Rs.)", Property: "Coverage amount (Rs.)" };

function PolicyForm({ members, companies, policy, onClose, onSaved }) {
  const editing = !!policy;
  const toast = useToast();
  const [form, setForm] = useState(policy ? {
    member_id: policy.member_id, policy_type: policy.policy_type, company_id: policy.company_id, policy_number: policy.policy_number,
    start_date: String(policy.start_date).slice(0, 10), end_date: String(policy.end_date).slice(0, 10),
    premium_amount: policy.premium_amount, coverage_amount: policy.coverage_amount, premium_frequency: policy.premium_frequency || "Yearly",
    nominee: policy.nominee || "", vehicle_number: policy.vehicle_number || "", property_address: policy.property_address || "",
  } : {
    member_id: members[0]?.id || "", policy_type: "Health", company_id: "", policy_number: "", premium_frequency: "Yearly",
    start_date: "", end_date: "", premium_amount: "", coverage_amount: "", nominee: "", vehicle_number: "", property_address: "",
  });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const company = companies.find((c) => String(c.id) === String(form.company_id));
  const type = form.policy_type;
  const [reading, setReading] = useState(false);
  const [extracted, setExtracted] = useState(null);

  // Policy document intelligence: read the document, pre-fill the form. Nothing is saved until the user presses "Add policy".
  const readDocument = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setReading(true); setError(""); setExtracted(null);
    try {
      const fd = new FormData();
      fd.append("document", file);
      const { data } = await api.post("/policies/extract", fd);
      const next = { ...form };
      if (data.policy_type) next.policy_type = data.policy_type;
      if (data.company_id) next.company_id = data.company_id;
      if (data.policy_number) next.policy_number = data.policy_number;
      if (data.start_date) next.start_date = data.start_date;
      if (data.end_date) next.end_date = data.end_date;
      if (data.premium_amount) next.premium_amount = data.premium_amount;
      if (data.coverage_amount) next.coverage_amount = data.coverage_amount;
      if (data.premium_frequency) next.premium_frequency = data.premium_frequency;
      if (data.nominee) next.nominee = data.nominee;
      if (data.vehicle_number) next.vehicle_number = data.vehicle_number;
      const holder = (data.holder_name || "").toLowerCase();
      const who = holder && members.find((m) => { const w = m.full_name.toLowerCase().split(/\s+/)[0]; return w.length > 2 && holder.includes(w); });
      if (who) next.member_id = who.id;
      setForm(next);
      setExtracted({ ...data, member_matched: !!who });
    } catch (err) {
      setError(errorText(err));
    } finally {
      setReading(false);
    }
  };

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    const f = form, found = {};
    if (!f.member_id) found.member_id = "Choose the family member.";
    if (!f.company_id) found.company_id = "Choose the insurance company.";
    const pn = vPolicyNo(f.policy_number);
    if (pn) found.policy_number = pn;
    if (!f.start_date) found.start_date = "Choose the start date.";
    if (!f.end_date) found.end_date = "Choose the end / expiry date.";
    if (f.start_date && f.end_date && f.end_date <= f.start_date) found.end_date = "End date must be after the start date.";
    const pa = vAmount(f.premium_amount, "Premium amount", { max: 1e9 }), ca = vAmount(f.coverage_amount, "Coverage amount");
    if (pa) found.premium_amount = pa;
    if (ca) found.coverage_amount = ca;
    if (!pa && !ca && Number(f.premium_amount) > Number(f.coverage_amount)) found.premium_amount = "Premium per instalment cannot be more than the coverage amount. Please check both amounts.";
    if (f.start_date && f.start_date < "1990-01-01") found.start_date = "Start date is too old (before 1990).";
    if (type === "Life") { const n = vName(f.nominee, "Nominee"); if (n) found.nominee = n; }
    if (type === "Vehicle") { const v = vVehicle(f.vehicle_number); if (v) found.vehicle_number = v; }
    if (type === "Property" && f.property_address.trim().length < 5) found.property_address = "Enter the property address (at least 5 characters).";
    setErrors(found);
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      const body = {
        member_id: Number(f.member_id), company_id: Number(f.company_id), policy_type: type,
        policy_number: f.policy_number.trim(), start_date: f.start_date, end_date: f.end_date,
        premium_amount: Number(f.premium_amount), coverage_amount: Number(f.coverage_amount), premium_frequency: f.premium_frequency,
        nominee: type === "Life" ? f.nominee.trim() : null,
        vehicle_number: type === "Vehicle" ? f.vehicle_number.trim().toUpperCase() : null,
        property_address: type === "Property" ? f.property_address.trim() : null,
      };
      if (editing) await api.put(`/policies/${policy.id}`, body); else await api.post("/policies", body);
      toast.success(editing ? "Policy updated" : "Policy added");
      onSaved();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal title={editing ? "Edit policy" : "Add insurance policy"} wide onClose={onClose}
      footer={<>
        <Button variant="secondary" type="button" onClick={onClose}>Cancel</Button>
        <Button type="submit" form="policy-form" loading={saving}>{editing ? "Save changes" : "Add policy"}</Button>
      </>}>
      {error && <Alert>{error}</Alert>}
      {!editing && (
        <div className="note-box" style={{ marginBottom: 14 }} data-testid="policy-upload">
          <b>Have the policy document?</b> Upload the PDF or photo and we will fill the form for you. You can check and correct everything before saving.
          <div style={{ marginTop: 8 }}>
            <input type="file" id="policy-doc" accept=".pdf,.png,.jpg,.jpeg" onChange={readDocument} disabled={reading} />
            {reading && <span className="cell-sub" style={{ marginLeft: 8 }}>Reading document...</span>}
          </div>
          {extracted && (
            <div style={{ marginTop: 10 }} data-testid="extract-result">
              <Alert tone={extracted.missing.length ? "amber" : "green"}>
                Read {extracted.found_count} of {extracted.total_fields} details from the document{extracted.holder_name ? ` (holder: ${extracted.holder_name})` : ""}.
                Please check the values below. Nothing is saved until you press "Add policy".
                {!extracted.readable && " The document text could not be read clearly - please fill the form manually."}
                {extracted.holder_name && !extracted.member_matched && " The holder name did not match a family member, so please choose the member."}
                {extracted.missing.length > 0 && <div><b>Not found - please fill in:</b> {extracted.missing.join(", ")}</div>}
              </Alert>
            </div>
          )}
        </div>
      )}
      <form id="policy-form" onSubmit={submit} noValidate>
        <div className="form-grid">
          <Select label="Family member" name="member_id" value={form.member_id} onChange={change} error={errors.member_id}>
            {members.map((m) => <option key={m.id} value={m.id}>{m.full_name} ({m.relation})</option>)}
          </Select>
          <Select label="Insurance type" name="policy_type" value={type} onChange={change}>
            {TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
          </Select>
          <Select label="Insurance company" name="company_id" value={form.company_id} onChange={change} error={errors.company_id}>
            <option value="">Select company</option>
            {companies.map((c) => <option key={c.id} value={c.id}>{c.name}{c.verification_status !== "Verified" ? ` (${c.verification_status})` : ""}</option>)}
          </Select>
          <Field label="Policy number" name="policy_number" maxLength={60} value={form.policy_number} onChange={change} error={errors.policy_number} />
          {company && company.verification_status !== "Verified" && (
            <div className="span-2"><Alert tone="amber">{company.name} is marked "{company.verification_status}". Claims on this policy may need extra verification.</Alert></div>
          )}
          <Field label="Start date" name="start_date" type="date" value={form.start_date} onChange={change} error={errors.start_date} />
          <Field label="End / expiry date" name="end_date" type="date" value={form.end_date} onChange={change} error={errors.end_date} />
          <Field label="Premium per instalment (Rs.)" name="premium_amount" type="number" min="1" step="0.01" value={form.premium_amount} onChange={change} error={errors.premium_amount} />
          <Select label="Premium paid" name="premium_frequency" value={form.premium_frequency} onChange={change}>
            {["Monthly", "Quarterly", "Half-yearly", "Yearly"].map((x) => <option key={x}>{x}</option>)}
          </Select>
          <Field label={COVER_LABEL[type]} name="coverage_amount" type="number" min="1" step="0.01" value={form.coverage_amount} onChange={change} error={errors.coverage_amount} />
          {type === "Life" && <div className="span-2"><Field label="Nominee" name="nominee" maxLength={100} value={form.nominee} onChange={change} error={errors.nominee} /></div>}
          {type === "Vehicle" && <div className="span-2"><Field label="Vehicle registration number" name="vehicle_number" placeholder="TN01AB1234" maxLength={20} value={form.vehicle_number} onChange={change} error={errors.vehicle_number} /></div>}
          {type === "Property" && <div className="span-2"><Field label="Property address" name="property_address" value={form.property_address} onChange={change} error={errors.property_address} /></div>}
        </div>
      </form>
    </Modal>
  );
}

export default function Policies() {
  const toast = useToast();
  const pol = useApi("/policies");
  const fam = useApi("/family");
  const comp = useApi("/companies");
  const [filters, setFilters] = useState({ type: "", status: "", member: "", q: "" });
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [busy, setBusy] = useState(false);
  const setF = (e) => setFilters({ ...filters, [e.target.name]: e.target.value });
  const reloadAll = () => { pol.reload(); fam.reload(); comp.reload(); };

  const header = (
    <PageHeader title="My Policies" subtitle="Life, Health, Vehicle and Property insurance of your family."
      actions={<Button onClick={() => setAdding(true)} disabled={!fam.data || !comp.data}>+ Add policy</Button>} />
  );
  const failed = pol.error || fam.error || comp.error;
  if (failed && !pol.data) return <>{header}<ErrorState message={failed} onRetry={reloadAll} /></>;
  if (!pol.data || !fam.data || !comp.data) return <>{header}<Spinner /></>;

  const q = filters.q.trim().toLowerCase();
  const shown = pol.data.filter((p) =>
    (!filters.type || p.policy_type === filters.type) &&
    (!filters.status || p.status === filters.status) &&
    (!filters.member || String(p.member_id) === filters.member) &&
    (!q || p.policy_number.toLowerCase().includes(q) || p.company_name.toLowerCase().includes(q)));

  const remove = async () => {
    setBusy(true);
    try {
      await api.delete(`/policies/${deleting.id}`);
      toast.success(`Policy ${deleting.policy_number} deleted`);
      setDeleting(null);
      pol.reload();
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {header}
      <div className="filters">
        <Select label="Type" name="type" value={filters.type} onChange={setF}><option value="">All types</option>{TYPES.map((t) => <option key={t}>{t}</option>)}</Select>
        <Select label="Status" name="status" value={filters.status} onChange={setF}><option value="">All</option><option>Active</option><option>Expired</option></Select>
        <Select label="Member" name="member" value={filters.member} onChange={setF}><option value="">Everyone</option>{fam.data.map((m) => <option key={m.id} value={m.id}>{m.full_name}</option>)}</Select>
        <div className="grow"><Field label="Search" name="q" placeholder="Policy number or company" value={filters.q} onChange={setF} /></div>
      </div>

      {pol.data.length === 0 && <Card><EmptyState title="No policies yet" text="Add your first policy to track coverage and renewals." /></Card>}
      {pol.data.length > 0 && shown.length === 0 && <Card><EmptyState title="No matching policies" text="Try changing the filters." /></Card>}

      <div className="cards-grid">
        {shown.map((p) => {
          const life = p.policy_type === "Life";
          const used = Number(p.coverage_amount) - Number(p.remaining_coverage ?? p.coverage_amount);
          return (
            <div className="item-card" key={p.id}>
              <div className="item-head">
                <div>
                  <div className="item-title">{p.policy_number}</div>
                  <div className="cell-sub">{p.member_name} ({p.relation})</div>
                </div>
                <div className="row" style={{ gap: 6 }}>
                  <Badge tone={TYPE_TONE[p.policy_type]}>{p.policy_type}</Badge>
                  <Badge tone={p.status === "Active" ? "green" : "gray"}>{p.status}</Badge>
                </div>
              </div>
              <dl className="kv">
                <dt>Company</dt><dd>{p.company_name} <Badge tone={COMPANY_TONE[p.verification_status]}>{p.verification_status}</Badge></dd>
                <dt>Period</dt><dd>{dateText(p.start_date)} to {dateText(p.end_date)}</dd>
                <dt>Running</dt><dd>{p.years_running} years{p.status === "Active" && <> · <Badge tone={daysTone(p.days_to_expiry)}>{daysText(p.days_to_expiry)}</Badge></>}</dd>
                <dt>Premium</dt><dd>{inr(p.premium_amount)} <span className="cell-sub">({(p.premium_frequency || "Yearly").toLowerCase()})</span></dd>
                <dt>{life ? "Sum assured" : "Coverage"}</dt><dd>{inr(p.coverage_amount)}</dd>
                {p.nominee && <><dt>Nominee</dt><dd>{p.nominee}</dd></>}
                {p.vehicle_number && <><dt>Vehicle no.</dt><dd>{p.vehicle_number}</dd></>}
                {p.property_address && <><dt>Property</dt><dd>{p.property_address}</dd></>}
              </dl>
              {!life ? (
                <div>
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                    <span className="cell-sub">Remaining coverage</span><strong>{inr(p.remaining_coverage)}</strong>
                  </div>
                  <ProgressBar value={used} max={Number(p.coverage_amount)} tone={used / Number(p.coverage_amount) > 0.8 ? "red" : "amber"} />
                  <div className="cell-sub" style={{ marginTop: 4 }}>{inr(used)} claimed (approved claims)</div>
                </div>
              ) : <div className="cell-sub">Life insurance pays the sum assured to the nominee, so there is no running balance.</div>}
              <div className="item-actions">
                {p.status === "Active" && <Link className="btn btn-primary btn-sm" to={`/claims?policy=${p.id}`}>Submit claim</Link>}
                <Link className="btn btn-secondary btn-sm" to={`/payments?policy=${p.id}`}>Premiums</Link>
                <Button variant="secondary" className="btn-sm" onClick={() => setEditing(p)}>Edit</Button>
                <Button variant="secondary" className="btn-sm" onClick={() => setDeleting(p)}>Delete</Button>
              </div>
            </div>
          );
        })}
      </div>

      {adding && <PolicyForm members={fam.data} companies={comp.data} onClose={() => setAdding(false)} onSaved={() => { setAdding(false); pol.reload(); }} />}
      {editing && <PolicyForm members={fam.data} companies={comp.data} policy={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); pol.reload(); }} />}
      {deleting && (
        <Modal title="Delete policy?" onClose={() => setDeleting(null)}
          footer={<>
            <Button variant="secondary" onClick={() => setDeleting(null)}>Cancel</Button>
            <Button variant="danger" loading={busy} onClick={remove}>Yes, delete</Button>
          </>}>
          <p>Delete policy <strong>{deleting.policy_number}</strong> of {deleting.member_name}?</p>
          <Alert tone="amber">All claims made on this policy will be deleted too. This cannot be undone.</Alert>
        </Modal>
      )}
    </>
  );
}
