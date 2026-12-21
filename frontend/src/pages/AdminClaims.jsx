import PdfButton from "../components/PdfButton";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { dateText, dateTimeText, downloadCSV, downloadFile, inr, qs } from "../utils";
import { CLAIM_TONE, COMPANY_TONE, RISK_TONE, TYPE_TONE } from "../labels";
import { Alert, Badge, Button, Card, EmptyState, ErrorState, Field, Modal, PageHeader, Pagination, ProgressBar, Select, Spinner, Textarea } from "../components/ui";

const LIMIT = 15;

// ---- One claim: facts, AI analysis, decision ----
function ClaimReview({ id, onClose, onDecided }) {
  const toast = useToast();
  const { data: c, error: loadError, reload } = useApi(`/admin/claims/${id}`);
  const [note, setNote] = useState("");
  const [fraudLabel, setFraudLabel] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const decide = async (status) => {
    setError("");
    const text = note.trim();
    if (status === "Rejected" && text.length < 5) return setError("Write the reason for rejection (at least 5 characters).");
    if (status === "Rejected" && !fraudLabel) return setError("Choose why you are rejecting: confirmed/suspected fraud, or another reason.");
    if (status === "Approved" && c.risk_level === "High" && text.length < 10) return setError("This is a high-risk claim. Write why you are approving it (at least 10 characters).");
    setBusy(status);
    try {
      await api.patch(`/admin/claims/${id}/decision`, { status, reviewer_note: text || null, fraud_label: status === "Rejected" ? fraudLabel === "fraud" : null });
      toast.success(`Claim #${id} marked ${status}`);
      onDecided();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy("");
    }
  };
  const download = async () => {
    try { await downloadFile(api, `/admin/claims/${id}/document`, `claim-${id}`); }
    catch (err) { toast.error(errorText(err)); }
  };

  return (
    <Modal title={`Claim #${id}`} wide onClose={onClose}
      footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      {loadError && <ErrorState message={loadError} onRetry={reload} />}
      {!c && !loadError && <Spinner />}
      {c && (() => {
        const open = c.status === "Pending" || c.status === "Under Review";
        return (<>
          <div className="row" style={{ gap: 8, marginBottom: 10 }}>
            <Badge tone={CLAIM_TONE[c.status]}>{c.status}</Badge>
            <Badge tone={TYPE_TONE[c.policy_type]}>{c.policy_type}</Badge>
            <strong style={{ marginLeft: "auto", fontSize: 18 }}>{inr(c.claim_amount)}</strong>
          </div>

          <div className="kv-2">
            <dl className="kv">
              <dt>Customer</dt><dd>{c.customer_name}<div className="cell-sub">{c.customer_email}</div></dd>
              <dt>Family member</dt><dd>{c.member_name}</dd>
              <dt>Policy</dt><dd>{c.policy_number}</dd>
              <dt>Company</dt><dd>{c.company_name} <Badge tone={COMPANY_TONE[c.company_status]}>{c.company_status}</Badge></dd>
            </dl>
            <dl className="kv">
              <dt>Policy period</dt><dd>{dateText(c.start_date)} to {dateText(c.end_date)}</dd>
              <dt>Coverage</dt><dd>{inr(c.coverage_amount)}</dd>
              <dt>Approved so far</dt><dd>{inr(c.approved_so_far)}</dd>
              <dt>Remaining</dt><dd>{c.remaining_coverage === null ? "Not applicable (Life)" : inr(c.remaining_coverage)}</dd>
              <dt>Incident date</dt><dd>{dateText(c.incident_date)}</dd>
              <dt>Submitted</dt><dd>{dateTimeText(c.created_at)}</dd>
            </dl>
          </div>

          <div className="section-title">Reason given by the customer</div>
          <div className="note-box">{c.reason}</div>
          <div style={{ marginTop: 8 }}>
            {c.has_document ? <Button variant="secondary" className="btn-sm" onClick={download}>Download supporting document</Button> : <span className="cell-sub">No document attached</span>}
            {" "}<PdfButton className="btn-sm" path={`/reports/claim/${id}.pdf`} name={`claim-${id}-review`}>Download PDF report</PdfButton>
          </div>

          <div className="section-title">AI fraud risk analysis</div>
          {c.risk_score === null || c.risk_score === undefined ? (
            <div className="note-box">No automated analysis is stored for this claim.</div>
          ) : (
            <div className={`risk-box risk-${c.risk_level}`}>
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                <span><span className="score">{c.risk_score}</span><span className="muted"> / 100</span></span>
                <span className="row" style={{ gap: 8 }}>
                  <Badge tone={RISK_TONE[c.risk_level]}>{c.risk_level} risk</Badge>
                  {c.anomaly_flag && <Badge tone="red">Unusual pattern</Badge>}
                </span>
              </div>
              <ProgressBar value={c.risk_score} max={100} tone={RISK_TONE[c.risk_level]} />
              {(() => {
                const flagged = (c.factors || []).filter((x) => x.flagged);
                const extra = c.extra_reasons || [];
                const main = [...flagged.map((x) => x.detail), ...extra];
                const advice = { Low: "Looks like a normal claim. Usual document checks are enough.",
                  Medium: "Check the documents and the insurer details before approving.",
                  High: "Verify carefully: contact the customer and confirm documents before any approval." }[c.risk_level];
                return (
                  <div data-testid="risk-summary" style={{ marginTop: 12 }}>
                    <p style={{ margin: "0 0 6px" }}>
                      <b>{c.risk_level} risk</b> - {main.length ? "mainly because:" : "no warning signs were found."}
                    </p>
                    {main.length > 0 && <ul className="reasons">{main.map((t, i) => <li key={i}>{t}</li>)}</ul>}
                    {advice && <div className="note-box" style={{ marginTop: 8 }}><b>Suggested action:</b> {advice}</div>}
                  </div>);
              })()}
              {c.factors?.length > 0 && (
                <div data-testid="factors" style={{ marginTop: 14 }}>
                  <strong className="small">All checks done on this claim</strong>
                  <div style={{ display: "grid", gap: 6, marginTop: 6 }}>
                    {c.factors.map((x) => (
                      <div key={x.feature} style={{ display: "flex", gap: 10, alignItems: "center", background: "#fff", borderRadius: 8, padding: "8px 10px",
                        border: `1px solid ${x.flagged ? "#f1b4b0" : "#cfe8d6"}` }}>
                        <span style={{ fontSize: 18 }}>{x.flagged ? "⚠️" : "✅"}</span>
                        <div style={{ flex: 1 }}>
                          <b>{x.label}:</b> {x.value}
                          <div className="cell-sub">{x.detail}</div>
                        </div>
                        <b className={x.points > 0 ? "up" : "down"} style={{ whiteSpace: "nowrap" }}>
                          {x.points == null || Math.abs(x.points) < 0.5 ? "no effect" : `${x.points > 0 ? "raises" : "lowers"} score by ${Math.abs(x.points)}`}
                        </b>
                      </div>))}
                  </div>
                </div>)}
              {!c.factors?.length && c.reasons.length > 0 && <ul className="reasons">{c.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>}
              {c.analysis_note && <div className="note-box" style={{ marginTop: 8 }} data-testid="analysis-note">{c.analysis_note}</div>}
              <details style={{ marginTop: 8 }}>
                <summary className="small" style={{ cursor: "pointer" }}><b>What is this score based on?</b></summary>
                <p className="cell-sub" style={{ marginTop: 6 }}>
                  The score (0-100) comes from a machine-learning model trained on past claims. It looks at: claim amount vs remaining coverage, how old the policy was at the incident,
                  earlier claims on the policy, time since the last claim, whether the insurer is verified, and whether the same amount was claimed recently.
                  A second model flags unusual patterns, and extra rules add points for document/amount mismatch, a repeated invoice or file, and a description that does not match the claim type.
                  0-30 = Low, 31-70 = Medium, above 70 = High (limits set by the admin).
                </p>
              </details>
              {c.model_version && <p className="cell-sub" data-testid="model-version">Scored by ML model {c.model_version}</p>}
              <p className="muted small" style={{ margin: "8px 0 0" }}>This score only supports your decision. The final decision is yours.</p>
            </div>
          )}

          {c.ocr && (
            <div className="detail-block">
              <div className="section-title">Document check (OCR: {c.ocr.engine})</div>
              {c.ocr.readable ? (
                <dl className="kv">
                  <dt>Total on document</dt><dd>{c.ocr.amount ? <>{inr(c.ocr.amount)} {Number(c.claim_amount) > c.ocr.amount * 1.1 && <Badge tone="red">claim is higher</Badge>}</> : "not found"}</dd>
                  <dt>Dates found</dt><dd>{c.ocr.dates?.length ? c.ocr.dates.map(dateText).join(", ") : "none"}</dd>
                  <dt>Bill / invoice no.</dt><dd>{c.ocr.bill_no || "not found"}</dd>
                  <dt>Patient / holder name</dt><dd>{c.ocr.name_found == null ? "-" : c.ocr.name_found ? "matches" : "not found on document"}</dd>
                  <dt>Read confidence</dt><dd>{c.ocr.confidence}</dd>
                </dl>
              ) : <p className="muted small">The document could not be read automatically. Please open it and check manually.</p>}
            </div>
          )}

          {c.policy_claims_history.length > 0 && (<>
            <div className="section-title">Other claims on this policy</div>
            <ul className="mini-list">
              {c.policy_claims_history.map((h) => (
                <li key={h.id}><span>#{h.id} · {inr(h.claim_amount)} · {dateText(h.incident_date)}</span><Badge tone={CLAIM_TONE[h.status]}>{h.status}</Badge></li>
              ))}
            </ul>
          </>)}

          <div className="section-title">Decision</div>
          {!open ? (
            <>
              <Alert tone={c.status === "Approved" ? "green" : "red"}>{c.status} by {c.reviewed_by_name || "a reviewer"} on {dateTimeText(c.reviewed_at)}</Alert>
              {c.reviewer_note && <div className="note-box" style={{ marginTop: 8 }}>{c.reviewer_note}</div>}
            </>
          ) : (
            <>
              {error && <Alert>{error}</Alert>}
              <Textarea label="Reviewer's note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={500}
                        hint="Required to reject (5+ characters) and to approve a high-risk claim (10+ characters). The customer can see this note." />
              <Select label="If rejecting, the reason is" value={fraudLabel} onChange={(e) => setFraudLabel(e.target.value)}
                      hint="Teaches the fraud model. Approved claims are learned as genuine; a rejection is learned as fraud only if you choose fraud.">
                <option value="">Select (only needed to reject)</option>
                <option value="fraud">Fraud / suspected fraud</option>
                <option value="other">Other reason (not fraud)</option>
              </Select>
              <div className="row">
                <Button loading={busy === "Approved"} disabled={!!busy} onClick={() => decide("Approved")}>Approve</Button>
                <Button variant="danger" loading={busy === "Rejected"} disabled={!!busy} onClick={() => decide("Rejected")}>Reject</Button>
                {c.status === "Pending" && <Button variant="secondary" loading={busy === "Under Review"} disabled={!!busy} onClick={() => decide("Under Review")}>Move to Under Review</Button>}
              </div>
            </>
          )}
        </>);
      })()}
    </Modal>
  );
}

export default function AdminClaims() {
  const toast = useToast();
  const [params] = useSearchParams();
  const [filters, setFilters] = useState({
    status: params.get("status") || "", risk_level: params.get("risk_level") || "", policy_type: "", sort: "risk",
  });
  const [qInput, setQInput] = useState("");
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState(null);
  const { data, loading, error, reload } = useApi(`/admin/claims${qs({ ...filters, q, limit: LIMIT, offset })}`);

  const setF = (e) => { setFilters({ ...filters, [e.target.name]: e.target.value }); setOffset(0); };
  const search = (e) => { e.preventDefault(); setQ(qInput.trim()); setOffset(0); };
  const clear = () => { setFilters({ status: "", risk_level: "", policy_type: "", sort: "risk" }); setQInput(""); setQ(""); setOffset(0); };

  const exportCSV = () => {
    downloadCSV(`claims-${new Date().toISOString().slice(0, 10)}.csv`,
      ["Claim", "Customer", "Email", "Family member", "Policy", "Type", "Amount", "Risk score", "Risk level", "Status", "Incident date", "Submitted"],
      data.items.map((c) => [c.id, c.customer_name, c.customer_email, c.member_name, c.policy_number, c.policy_type, c.claim_amount,
        c.risk_score ?? "", c.risk_level ?? "", c.status, String(c.incident_date).slice(0, 10), String(c.created_at).replace("T", " ")]));
    toast.success(`Exported ${data.items.length} claims`);
  };

  return (
    <>
      <PageHeader title="Claims Review" subtitle="Highest AI risk first. Final decisions are made by you."
        actions={<Button variant="secondary" onClick={exportCSV} disabled={!data || data.items.length === 0}>Export this page (CSV)</Button>} />
      <form className="filters" onSubmit={search}>
        <Select label="Status" name="status" value={filters.status} onChange={setF}>
          <option value="">All</option><option>Pending</option><option>Under Review</option><option>Approved</option><option>Rejected</option>
        </Select>
        <Select label="Risk" name="risk_level" value={filters.risk_level} onChange={setF}>
          <option value="">All</option><option>High</option><option>Medium</option><option>Low</option>
        </Select>
        <Select label="Type" name="policy_type" value={filters.policy_type} onChange={setF}>
          <option value="">All</option><option>Life</option><option>Health</option><option>Vehicle</option><option>Property</option>
        </Select>
        <Select label="Sort by" name="sort" value={filters.sort} onChange={setF}>
          <option value="risk">Highest risk</option><option value="newest">Newest</option><option value="amount">Largest amount</option>
        </Select>
        <div className="grow"><Field label="Search" placeholder="Customer, email, member or policy no." value={qInput} onChange={(e) => setQInput(e.target.value)} /></div>
        <Button type="submit" variant="secondary">Search</Button>
        <Button type="button" variant="secondary" onClick={clear}>Clear</Button>
      </form>

      {error && !data && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <Spinner />}
      {data && (
        <div className={loading ? "dim" : ""}>
          {data.items.length === 0 ? (
            <Card><EmptyState title="No claims found" text="No claim matches these filters." /></Card>
          ) : (
            <Card>
              <div className="table-wrap"><table className="tr-click">
                <thead><tr><th>Claim</th><th>Customer</th><th>Policy</th><th className="num">Amount</th><th>Risk</th><th>Status</th><th>Submitted</th></tr></thead>
                <tbody>
                  {data.items.map((c) => (
                    <tr key={c.id} onClick={() => setSelected(c.id)}>
                      <td><button className="linklike">#{c.id}</button></td>
                      <td>{c.customer_name}<div className="cell-sub">{c.member_name}</div></td>
                      <td>{c.policy_number}<div className="cell-sub">{c.policy_type}</div></td>
                      <td className="num">{inr(c.claim_amount)}</td>
                      <td>{c.risk_level ? <span className="nowrap"><Badge tone={RISK_TONE[c.risk_level]}>{c.risk_level}</Badge> <span className="cell-sub">{c.risk_score}</span></span> : <span className="cell-sub">-</span>}</td>
                      <td><Badge tone={CLAIM_TONE[c.status]}>{c.status}</Badge></td>
                      <td className="nowrap">{dateText(c.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
            </Card>
          )}
          <Pagination total={data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </div>
      )}

      {selected && <ClaimReview id={selected} onClose={() => setSelected(null)} onDecided={() => { setSelected(null); reload(); }} />}
    </>
  );
}
