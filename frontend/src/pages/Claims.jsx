import { vAmount, vInvoice } from "../validators";
import PdfButton from "../components/PdfButton";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { inr, dateText, dateTimeText, downloadFile, todayISO } from "../utils";
import { CLAIM_TONE, TYPE_TONE } from "../labels";
import { Alert, Badge, Button, Card, EmptyState, ErrorState, Field, Modal, PageHeader, Select, Spinner, Textarea } from "../components/ui";

const MAX_BYTES = 5 * 1024 * 1024;

// ---- Submit a claim ----
function ClaimForm({ policies, presetPolicy, onClose, onSaved }) {
  const toast = useToast();
  const active = policies.filter((p) => p.status === "Active");
  const [form, setForm] = useState({
    policy_id: presetPolicy && active.some((p) => String(p.id) === String(presetPolicy)) ? String(presetPolicy) : "",
    claim_amount: "", incident_date: "", reason: "", invoice_no: "",
  });
  const [file, setFile] = useState(null);
  const [ocr, setOcr] = useState(null);
  const [reading, setReading] = useState(false);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const policy = active.find((p) => String(p.id) === form.policy_id);
  const total = policy ? Number(policy.coverage_amount) : 0;
  const isLife = policy?.policy_type === "Life";
  const used = policy && !isLife ? Math.max(total - Number(policy.remaining_coverage), 0) : 0;
  const usedPct = total > 0 ? Math.min(100, Math.round((used / total) * 100)) : 0;
  const limit = policy ? (policy.policy_type === "Life" ? Number(policy.coverage_amount) : Number(policy.remaining_coverage)) : null;
  // live check while typing: block amounts above the available coverage
  const liveAmountErr = form.claim_amount !== "" && limit !== null
    ? (Number(form.claim_amount) <= 0 ? "Enter an amount greater than zero."
      : Number(form.claim_amount) > limit ? `Too high: you can claim at most ${inr(limit)} on this policy (${isLife ? "sum assured" : "remaining coverage"}).` : "")
    : "";

  const pickFile = (e) => {
    const f = e.target.files[0];
    setErrors((x) => ({ ...x, file: undefined }));
    if (!f) return setFile(null);
    if (!(/\.pdf$/i.test(f.name) || f.type.startsWith("image/") || /\.(jpe?g|jfif|png|webp|gif|bmp|tiff?|avif)$/i.test(f.name))) { setFile(null); e.target.value = ""; return setErrors((x) => ({ ...x, file: "Only a PDF or a picture (JPG, PNG, WEBP, GIF, BMP, TIFF) is allowed." })); }
    if (f.size > MAX_BYTES) { setFile(null); e.target.value = ""; return setErrors((x) => ({ ...x, file: "File is larger than 5 MB." })); }
    setFile(f);
    readDocument(f);
  };

  // Real-time document reading: pre-fill amount/date from the uploaded bill
  const readDocument = async (f) => {
    setOcr(null);
    setReading(true);
    try {
      const fd = new FormData();
      fd.append("document", f);
      if (form.policy_id) fd.append("policy_id", form.policy_id);
      const res = await api.post("/claims/ocr", fd);
      setOcr(res.data);
    } catch { setOcr(null); } finally { setReading(false); }
  };
  const useOcr = () => {
    const iso = ocr.dates?.filter((d) => d <= todayISO()).slice(-1)[0];
    setForm((x) => ({ ...x, claim_amount: ocr.amount ?? x.claim_amount, incident_date: iso || x.incident_date, invoice_no: x.invoice_no || ocr.bill_no || "" }));
    toast.success("Values copied from the document. Please check them.");
  };

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    const found = {};
    if (!form.policy_id) found.policy_id = "Choose the policy.";
    const amount = Number(form.claim_amount);
    if (vAmount(form.claim_amount, "Claim amount", { max: 1e9 })) found.claim_amount = vAmount(form.claim_amount, "Claim amount", { max: 1e9 });
    else if (limit !== null && amount > limit) found.claim_amount = `This is more than the available coverage (${inr(limit)}).`;
    if (!form.incident_date) found.incident_date = "Choose the incident date.";
    else if (form.incident_date > todayISO()) found.incident_date = "The incident date cannot be in the future.";
    else if (policy && (form.incident_date < String(policy.start_date).slice(0, 10) || form.incident_date > String(policy.end_date).slice(0, 10))) found.incident_date = "The incident date must be inside the policy period.";
    if (form.reason.trim().length < 5) found.reason = "Describe the reason (at least 5 characters).";
    const iv = vInvoice(form.invoice_no);
    if (iv) found.invoice_no = iv;
    setErrors((x) => ({ ...found, file: x.file }));
    if (Object.keys(found).length || errors.file || liveAmountErr) return;
    setSaving(true);
    const data = new FormData();
    data.append("policy_id", form.policy_id);
    data.append("claim_amount", amount);
    data.append("incident_date", form.incident_date);
    data.append("reason", form.reason.trim());
    if (form.invoice_no.trim()) data.append("invoice_no", form.invoice_no.trim());
    if (file) data.append("document", file);
    try {
      const res = await api.post("/claims", data);
      toast.success(`Claim #${res.data.id} submitted`);
      onSaved();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal title="Submit a claim" wide onClose={onClose}
      footer={<>
        <Button variant="secondary" type="button" onClick={onClose}>Cancel</Button>
        <Button type="submit" form="claim-form" loading={saving} disabled={active.length === 0 || !!liveAmountErr}>Submit claim</Button>
      </>}>
      {error && <Alert>{error}</Alert>}
      {active.length === 0 && <Alert tone="amber">You have no active policy. Add a policy first.</Alert>}
      <form id="claim-form" onSubmit={submit} noValidate>
        <div className="form-grid">
          <div className="span-2">
            <Select label="Policy" name="policy_id" value={form.policy_id} onChange={change} error={errors.policy_id}>
              <option value="">Select policy</option>
              {active.map((p) => <option key={p.id} value={p.id}>{p.policy_number} · {p.policy_type} · {p.member_name}</option>)}
            </Select>
            {policy && (
              <div data-testid="coverage-usage" style={{ marginTop: 8, padding: "10px 12px", background: "#f4f7fb", borderRadius: 8 }}>
                <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
                  <span>Total coverage: <b>{inr(total)}</b></span>
                  {!isLife && <span>Used: <b>{inr(used)}</b></span>}
                  <span>{isLife ? "Max claim" : "Remaining"}: <b style={{ color: "#1f8a4c" }}>{inr(limit)}</b></span>
                </div>
                {!isLife && (
                  <div style={{ height: 8, background: "#dde4ee", borderRadius: 4, marginTop: 8, overflow: "hidden" }}>
                    <div style={{ width: `${usedPct}%`, height: "100%", background: usedPct > 80 ? "#d9534f" : usedPct > 50 ? "#e0a030" : "#3c9a5f" }} />
                  </div>)}
                {!isLife && <div className="cell-sub" style={{ marginTop: 4 }}>{usedPct}% of the coverage is already used by approved claims.</div>}
              </div>)}
          </div>
          <Field label="Claim amount (Rs.)" name="claim_amount" type="number" min="1" step="0.01" value={form.claim_amount} onChange={change} error={liveAmountErr || errors.claim_amount} />
          <Field label="Incident date" name="incident_date" type="date" max={todayISO()}
                 min={policy ? String(policy.start_date).slice(0, 10) : undefined} value={form.incident_date} onChange={change} error={errors.incident_date} />
          <div className="span-2">
            <Textarea label="Reason for claim" name="reason" maxLength={500} value={form.reason} onChange={change} error={errors.reason}
                      hint={`${form.reason.length}/500 characters`} />
          </div>
          <div className="span-2">
            <Field label="Invoice / bill number (optional)" name="invoice_no" maxLength={60} value={form.invoice_no} onChange={change} error={errors.invoice_no}
                   hint="Printed on your bill. If you upload a bill we also read it automatically. The same bill cannot be claimed twice." />
          </div>
          <div className="span-2">
            <Field label="Supporting document (optional)" type="file" accept=".pdf,image/*,.jfif" onChange={pickFile}
                   error={errors.file} hint="PDF or any picture (JPG, PNG, WEBP, GIF...), up to 5 MB. Pictures are converted to JPG automatically." />
            {reading && <p className="muted small">Reading your document...</p>}
            {ocr && (
              <Alert tone={ocr.readable ? "green" : "amber"}>
                {ocr.readable ? (
                  <>
                    <strong>Document read.</strong>{" "}
                    {ocr.amount ? <>Total found: <strong>{inr(ocr.amount)}</strong>. </> : "No total amount found. "}
                    {ocr.dates?.length > 0 && <>Date: {dateText(ocr.dates[ocr.dates.length - 1])}. </>}
                    {ocr.bill_no && <>Bill no: {ocr.bill_no}. </>}
                    {ocr.provider_name && <>Provider: {ocr.provider_name}. </>}
                    {ocr.vehicle_number && <>Vehicle: {ocr.vehicle_number}. </>}
                    {(ocr.amount || ocr.dates?.length > 0) && <button type="button" className="link-btn" onClick={useOcr}>Use these values</button>}
                  </>
                ) : "We could not read text from this document. You can still submit it; a reviewer will check it."}
              </Alert>
            )}
          </div>
        </div>
      </form>
    </Modal>
  );
}

// ---- Claim details + status timeline ----
function ClaimDetail({ claim, onClose }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const decided = claim.status === "Approved" || claim.status === "Rejected";
  const download = async () => {
    setBusy(true);
    try { await downloadFile(api, `/claims/${claim.id}/document`, `claim-${claim.id}`); }
    catch (err) { toast.error(errorText(err)); }
    finally { setBusy(false); }
  };
  return (
    <Modal title={`Claim #${claim.id}`} onClose={onClose} wide
      footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      <div className="row" style={{ marginBottom: 14, gap: 8 }}>
        <Badge tone={CLAIM_TONE[claim.status]}>{claim.status}</Badge>
        <Badge tone={TYPE_TONE[claim.policy_type]}>{claim.policy_type}</Badge>
      </div>
      <dl className="kv kv-2" style={{ marginBottom: 14 }}>
        <div><dl className="kv"><dt>Policy</dt><dd>{claim.policy_number}</dd><dt>Family member</dt><dd>{claim.member_name}</dd><dt>Claim amount</dt><dd><strong>{inr(claim.claim_amount)}</strong></dd></dl></div>
        <div><dl className="kv"><dt>Incident date</dt><dd>{dateText(claim.incident_date)}</dd><dt>Submitted</dt><dd>{dateTimeText(claim.created_at)}</dd><dt>Document</dt><dd>{claim.has_document ? <button className="linklike" disabled={busy} onClick={download}>{busy ? "Downloading..." : "Download"}</button> : "Not attached"}</dd></dl></div>
      </dl>
      <div className="section-title">Reason</div>
      <div className="note-box">{claim.reason}</div>

      <div className="section-title">Progress</div>
      <ul className="timeline">
        <li className="done">Claim submitted · {dateTimeText(claim.created_at)}</li>
        {claim.status === "Pending" && <li className="now">Waiting for review</li>}
        {claim.status === "Under Review" && <li className="now">Under review by our team (additional verification)</li>}
        {decided && <li className={claim.status === "Approved" ? "done" : "bad"}>{claim.status === "Approved" ? "Claim approved" : "Claim rejected"}</li>}
      </ul>
      {claim.reviewer_note && (<><div className="section-title">Reviewer's note</div><div className="note-box">{claim.reviewer_note}</div></>)}
    </Modal>
  );
}

export default function Claims() {
  const [params, setParams] = useSearchParams();
  const claims = useApi("/claims");
  const pol = useApi("/policies");
  const [filters, setFilters] = useState({ status: "", q: "" });
  const [showForm, setShowForm] = useState(!!params.get("policy"));
  const [selected, setSelected] = useState(null);
  const setF = (e) => setFilters({ ...filters, [e.target.name]: e.target.value });
  const reloadAll = () => { claims.reload(); pol.reload(); };
  const closeForm = () => { setShowForm(false); if (params.get("policy")) setParams({}, { replace: true }); };

  const header = (
    <PageHeader title="My Claims" subtitle="Submit new claims and track their status."
      actions={<><PdfButton path="/reports/claims.pdf" name="my-claims-report">Download PDF</PdfButton><Button onClick={() => setShowForm(true)} disabled={!pol.data}>+ Submit claim</Button></>} />
  );
  const failed = claims.error || pol.error;
  if (failed && !claims.data) return <>{header}<ErrorState message={failed} onRetry={reloadAll} /></>;
  if (!claims.data || !pol.data) return <>{header}<Spinner /></>;

  const q = filters.q.trim().toLowerCase();
  const shown = claims.data.filter((c) =>
    (!filters.status || c.status === filters.status) &&
    (!q || c.policy_number.toLowerCase().includes(q) || c.member_name.toLowerCase().includes(q) || String(c.id) === q));

  return (
    <>
      {header}
      <div className="filters">
        <Select label="Status" name="status" value={filters.status} onChange={setF}>
          <option value="">All</option><option>Pending</option><option>Under Review</option><option>Approved</option><option>Rejected</option>
        </Select>
        <div className="grow"><Field label="Search" name="q" placeholder="Claim no., policy number or member" value={filters.q} onChange={setF} /></div>
      </div>

      {claims.data.length === 0 ? (
        <Card><EmptyState title="No claims yet" text="Claims you submit will appear here with their status." /></Card>
      ) : shown.length === 0 ? (
        <Card><EmptyState title="No matching claims" text="Try changing the filters." /></Card>
      ) : (
        <Card>
          <div className="table-wrap"><table className="tr-click">
            <thead><tr><th>Claim</th><th>Policy</th><th>Member</th><th className="num">Amount</th><th>Incident</th><th>Status</th></tr></thead>
            <tbody>
              {shown.map((c) => (
                <tr key={c.id} onClick={() => setSelected(c)}>
                  <td><button className="linklike">#{c.id}</button></td>
                  <td>{c.policy_number} <Badge tone={TYPE_TONE[c.policy_type]}>{c.policy_type}</Badge></td>
                  <td>{c.member_name}</td>
                  <td className="num">{inr(c.claim_amount)}</td>
                  <td className="nowrap">{dateText(c.incident_date)}</td>
                  <td><Badge tone={CLAIM_TONE[c.status]}>{c.status}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}

      {showForm && <ClaimForm policies={pol.data} presetPolicy={params.get("policy")} onClose={closeForm} onSaved={() => { closeForm(); reloadAll(); }} />}
      {selected && <ClaimDetail claim={selected} onClose={() => setSelected(null)} />}
    </>
  );
}
