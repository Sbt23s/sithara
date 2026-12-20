import { useState } from "react";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import PdfButton from "../components/PdfButton";
import { inr, dateText, qs } from "../utils";
import { CLAIM_TONE, RISK_TONE, TYPE_TONE } from "../labels";
import { Alert, Badge, Button, Card, EmptyState, ErrorState, Field, Modal, PageHeader, Pagination, Spinner } from "../components/ui";

const LIMIT = 15;

function MemberEdit({ member, onClose, onSaved }) {
  const toast = useToast();
  const [form, setForm] = useState({ full_name: member.full_name, relation: member.relation });
  const [error, setError] = useState("");
  const save = async (e) => {
    e.preventDefault();
    if (form.full_name.trim().length < 2 || form.relation.trim().length < 2) return setError("Enter the name and the relation.");
    try { await api.patch(`/admin/members/${member.id}`, form); toast.success("Member updated"); onSaved(); }
    catch (err) { setError(errorText(err)); }
  };
  return (
    <Modal title="Edit family member" onClose={onClose} footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button type="submit" form="mem-form">Save</Button></>}>
      {error && <Alert>{error}</Alert>}
      <form id="mem-form" onSubmit={save} noValidate>
        <Field label="Full name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
        <Field label="Relation" value={form.relation} onChange={(e) => setForm({ ...form, relation: e.target.value })} />
      </form>
    </Modal>
  );
}

function Detail({ id, onClose, onChanged }) {
  const toast = useToast();
  const d = useApi(`/admin/families/${id}`);
  const [edit, setEdit] = useState(null);
  const [del, setDel] = useState(null);
  const [delPol, setDelPol] = useState(null);
  const run = async (fn, msg) => { try { await fn(); toast.success(msg); setDel(null); setDelPol(null); d.reload(); onChanged(); } catch (e) { toast.error(errorText(e)); } };
  return (
    <Modal title={d.data ? `${d.data.user.full_name}'s family` : "Family"} wide onClose={onClose} footer={<>
      {d.data && <PdfButton path={`/admin/families/${id}/report.pdf`} name={`family-${id}-report`}>Download family report (PDF)</PdfButton>}
      <Button variant="secondary" onClick={onClose}>Close</Button></>}>
      {!d.data ? <Spinner /> : (
        <>
          <p className="cell-sub">{d.data.user.email} · {d.data.user.mobile} · {d.data.user.is_active ? "Active" : "Disabled"} · Email {d.data.user.email_verified ? "verified" : "not verified"}</p>
          <div className="section-title">Family members ({d.data.members.length})</div>
          <div className="table-wrap"><table className="table"><thead><tr><th>Name</th><th>Relation</th><th></th></tr></thead><tbody>
            {d.data.members.map((m) => (
              <tr key={m.id}><td>{m.full_name}</td><td>{m.relation}</td><td>
                {m.relation !== "Self" && <>
                  <Button variant="secondary" className="btn-sm" onClick={() => setEdit(m)}>Edit</Button>{" "}
                  <Button variant="secondary" className="btn-sm" onClick={() => setDel(m)}>Delete</Button></>}
              </td></tr>))}
          </tbody></table></div>
          <div className="section-title">Policies ({d.data.policies.length})</div>
          {d.data.policies.length === 0 ? <p className="muted small">No policies.</p> : (
            <div className="table-wrap"><table className="table"><thead><tr><th>Policy</th><th>Member</th><th>Type</th><th>Company</th><th>Ends</th><th>Cover</th><th>Premium</th><th></th></tr></thead><tbody>
              {d.data.policies.map((p) => (
                <tr key={p.id}><td>{p.policy_number}</td><td>{p.member_name}</td><td><Badge tone={TYPE_TONE[p.policy_type]}>{p.policy_type}</Badge></td><td>{p.company_name}</td>
                  <td>{dateText(p.end_date)} <span className="cell-sub">({p.status})</span></td><td>{inr(p.coverage_amount)}</td><td>{p.premium_status}</td>
                  <td><Button variant="secondary" className="btn-sm" onClick={() => setDelPol(p)}>Delete</Button></td></tr>))}
            </tbody></table></div>
          )}
          <div className="section-title">Claims ({d.data.claims.length})</div>
          {d.data.claims.length === 0 ? <p className="muted small">No claims.</p> : (
            <div className="table-wrap"><table className="table"><thead><tr><th>Claim</th><th>Policy</th><th>Member</th><th>Amount</th><th>Status</th><th>Risk</th></tr></thead><tbody>
              {d.data.claims.map((c) => (
                <tr key={c.id}><td>#{c.id}</td><td>{c.policy_number}</td><td>{c.member_name}</td><td>{inr(c.claim_amount)}</td>
                  <td><Badge tone={CLAIM_TONE[c.status]}>{c.status}</Badge></td><td>{c.risk_level ? <Badge tone={RISK_TONE[c.risk_level]}>{c.risk_level} ({c.risk_score})</Badge> : "-"}</td></tr>))}
            </tbody></table></div>
          )}
        </>
      )}
      {edit && <MemberEdit member={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); d.reload(); onChanged(); }} />}
      {del && (
        <Modal title="Delete family member?" onClose={() => setDel(null)} footer={<><Button variant="secondary" onClick={() => setDel(null)}>Cancel</Button>
          <Button variant="danger" onClick={() => run(() => api.delete(`/admin/members/${del.id}`), "Member deleted")}>Yes, delete</Button></>}>
          <p>Delete <strong>{del.full_name}</strong>?</p><Alert tone="amber">Their policies and claims are deleted too. This cannot be undone.</Alert>
        </Modal>)}
      {delPol && (
        <Modal title="Delete policy?" onClose={() => setDelPol(null)} footer={<><Button variant="secondary" onClick={() => setDelPol(null)}>Cancel</Button>
          <Button variant="danger" onClick={() => run(() => api.delete(`/admin/policies/${delPol.id}`), "Policy deleted")}>Yes, delete</Button></>}>
          <p>Delete policy <strong>{delPol.policy_number}</strong>?</p><Alert tone="amber">Its claims and payments are deleted too.</Alert>
        </Modal>)}
    </Modal>
  );
}

export default function AdminFamilies() {
  const [qInput, setQInput] = useState("");
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState(null);
  const { data, loading, error, reload } = useApi(`/admin/families${qs({ q, limit: LIMIT, offset })}`);
  const header = <PageHeader title="Families" subtitle="All customer families, their policies and claims." />;
  return (
    <>
      {header}
      <form className="filters" onSubmit={(e) => { e.preventDefault(); setQ(qInput.trim()); setOffset(0); }}>
        <div className="grow"><Field label="Search" name="q" placeholder="Name, email or mobile" value={qInput} onChange={(e) => setQInput(e.target.value)} /></div>
        <Button type="submit">Search</Button>
        <Button variant="secondary" type="button" onClick={() => { setQInput(""); setQ(""); setOffset(0); }}>Clear</Button>
      </form>
      {error && !data ? <ErrorState message={error} onRetry={reload} /> : !data ? <Spinner /> : (
        <Card>
          {data.items.length === 0 ? <EmptyState title="No customers found" text="Try a different search." /> : (
            <div className="table-wrap"><table className="table"><thead><tr><th>Customer</th><th>Contact</th><th>Members</th><th>Policies</th><th>Active cover</th><th>Claims</th><th>Status</th></tr></thead><tbody>
              {data.items.map((u) => (
                <tr key={u.id} className="clickable" onClick={() => setOpen(u.id)}>
                  <td><strong>{u.full_name}</strong></td><td>{u.email}<div className="cell-sub">{u.mobile}</div></td>
                  <td>{u.members}</td><td>{u.policies}</td><td>{inr(u.active_cover)}</td><td>{u.claims}</td>
                  <td><Badge tone={u.is_active ? "green" : "red"}>{u.is_active ? "Active" : "Disabled"}</Badge></td></tr>))}
            </tbody></table></div>
          )}
          <Pagination total={data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </Card>
      )}
      {open && <Detail id={open} onClose={() => setOpen(null)} onChanged={reload} />}
    </>
  );
}
