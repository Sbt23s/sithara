import { vName } from "../validators";
import { useState } from "react";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { inr, dateText, todayISO } from "../utils";
import { CLAIM_TONE, TYPE_TONE } from "../labels";
import { Alert, Badge, Button, Card, EmptyState, ErrorState, Field, Modal, PageHeader, Select, Spinner } from "../components/ui";

const RELATIONS = ["Father", "Mother", "Spouse", "Son", "Daughter", "Brother", "Sister", "Grandfather", "Grandmother", "Other"];

function ageText(dob) {
  if (!dob) return null;
  const born = new Date(`${String(dob).slice(0, 10)}T00:00:00`);
  const now = new Date();
  let age = now.getFullYear() - born.getFullYear();
  if (now < new Date(now.getFullYear(), born.getMonth(), born.getDate())) age -= 1;
  return `${age} yrs`;
}

// ---- Add / edit form (one pop-up for both) ----
function MemberForm({ member, onClose, onSaved }) {
  const toast = useToast();
  const isNew = !member.id;
  const isSelf = member.relation === "Self";
  const [form, setForm] = useState({
    full_name: member.full_name || "",
    relation: member.relation || "",
    date_of_birth: member.date_of_birth ? String(member.date_of_birth).slice(0, 10) : "",
  });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    const found = {};
    const n = vName(form.full_name, "Full name");
    if (n) found.full_name = n;
    if (!form.relation) found.relation = "Choose the relation.";
    if (form.date_of_birth && form.date_of_birth > todayISO()) found.date_of_birth = "Date of birth cannot be in the future.";
    else if (form.date_of_birth && Number(form.date_of_birth.slice(0, 4)) < new Date().getFullYear() - 120) found.date_of_birth = "Date of birth is not realistic (more than 120 years ago).";
    setErrors(found);
    if (Object.keys(found).length) return;
    setSaving(true);
    const body = { full_name: form.full_name.trim(), relation: form.relation, date_of_birth: form.date_of_birth || null };
    try {
      if (isNew) await api.post("/family", body); else await api.put(`/family/${member.id}`, body);
      toast.success(isNew ? "Family member added" : "Family member updated");
      onSaved();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal title={isNew ? "Add family member" : "Edit family member"} onClose={onClose}
      footer={<>
        <Button variant="secondary" type="button" onClick={onClose}>Cancel</Button>
        <Button type="submit" form="member-form" loading={saving}>{isNew ? "Add member" : "Save changes"}</Button>
      </>}>
      {error && <Alert>{error}</Alert>}
      <form id="member-form" onSubmit={submit} noValidate>
        <Field label="Full name" name="full_name" maxLength={100} value={form.full_name} onChange={change} error={errors.full_name} />
        <Select label="Relation" name="relation" value={form.relation} onChange={change} error={errors.relation} disabled={isSelf}
                hint={isSelf ? "The account holder's relation cannot be changed." : undefined}>
          {isSelf ? <option value="Self">Self</option> : <option value="">Select relation</option>}
          {!isSelf && RELATIONS.map((r) => <option key={r} value={r}>{r}</option>)}
        </Select>
        <Field label="Date of birth (optional)" name="date_of_birth" type="date" max={todayISO()}
               value={form.date_of_birth} onChange={change} error={errors.date_of_birth} />
      </form>
    </Modal>
  );
}

export default function Family() {
  const toast = useToast();
  const fam = useApi("/family");
  const pol = useApi("/policies");
  const clm = useApi("/claims");
  const [editing, setEditing] = useState(null);   // null = closed, {} = new member, member = edit
  const [deleting, setDeleting] = useState(null);
  const [busy, setBusy] = useState(false);

  const reloadAll = () => { fam.reload(); pol.reload(); clm.reload(); };
  const header = (
    <PageHeader title="Family Members" subtitle="Manage every family member's insurance in one account."
      actions={<Button onClick={() => setEditing({})}>+ Add member</Button>} />
  );

  const failed = fam.error || pol.error || clm.error;
  if (failed && !fam.data) return <>{header}<ErrorState message={failed} onRetry={reloadAll} /></>;
  if (!fam.data || !pol.data || !clm.data) return <>{header}<Spinner /></>;

  const remove = async () => {
    setBusy(true);
    try {
      await api.delete(`/family/${deleting.id}`);
      toast.success(`${deleting.full_name} removed`);
      setDeleting(null);
      reloadAll();
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {header}
      {fam.data.length === 0 && <Card><EmptyState title="No family members" text="Add a family member to start." /></Card>}
      <div className="cards-grid">
        {fam.data.map((m) => {
          const policies = pol.data.filter((p) => p.member_id === m.id);
          const active = policies.filter((p) => p.status === "Active");
          const ids = new Set(policies.map((p) => p.id));
          const claims = clm.data.filter((c) => ids.has(c.policy_id));
          const coverage = active.reduce((s, p) => s + Number(p.coverage_amount), 0);
          return (
            <div className="item-card" key={m.id}>
              <div className="item-head">
                <div>
                  <div className="item-title">{m.full_name}</div>
                  <div className="cell-sub">{m.date_of_birth ? `Born ${dateText(m.date_of_birth)} · ${ageText(m.date_of_birth)}` : "Date of birth not added"}</div>
                </div>
                <Badge tone={m.relation === "Self" ? "blue" : "gray"}>{m.relation}</Badge>
              </div>
              <dl className="kv">
                <dt>Active policies</dt><dd>{active.length} of {policies.length}</dd>
                <dt>Total coverage</dt><dd>{inr(coverage)}</dd>
                <dt>Claims</dt><dd>{claims.length}</dd>
              </dl>

              {policies.length > 0 && (
                <div>
                  <div className="section-title" style={{ margin: "0 0 4px" }}>Policies</div>
                  <ul className="mini-list">
                    {policies.map((p) => (
                      <li key={p.id}><span>{p.policy_number} <Badge tone={TYPE_TONE[p.policy_type]}>{p.policy_type}</Badge></span>
                        <Badge tone={p.status === "Active" ? "green" : "gray"}>{p.status}</Badge></li>
                    ))}
                  </ul>
                </div>
              )}
              {claims.length > 0 && (
                <div>
                  <div className="section-title" style={{ margin: "0 0 4px" }}>Claim history</div>
                  <ul className="mini-list">
                    {claims.slice(0, 4).map((c) => (
                      <li key={c.id}><span>#{c.id} · {inr(c.claim_amount)}</span><Badge tone={CLAIM_TONE[c.status]}>{c.status}</Badge></li>
                    ))}
                    {claims.length > 4 && <li><span className="muted">+ {claims.length - 4} more</span></li>}
                  </ul>
                </div>
              )}

              <div className="item-actions">
                <Button variant="secondary" className="btn-sm" onClick={() => setEditing(m)}>Edit</Button>
                {m.relation !== "Self"
                  ? <Button variant="danger" className="btn-sm" onClick={() => setDeleting({ ...m, policies: policies.length, claims: claims.length })}>Delete</Button>
                  : <span className="cell-sub" style={{ alignSelf: "center" }}>Account holder</span>}
              </div>
            </div>
          );
        })}
      </div>

      {editing && <MemberForm member={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reloadAll(); }} />}
      {deleting && (
        <Modal title="Delete family member?" onClose={() => setDeleting(null)}
          footer={<>
            <Button variant="secondary" onClick={() => setDeleting(null)}>Cancel</Button>
            <Button variant="danger" loading={busy} onClick={remove}>Yes, delete</Button>
          </>}>
          <p>You are about to delete <strong>{deleting.full_name}</strong>.</p>
          {(deleting.policies > 0 || deleting.claims > 0) && (
            <Alert tone="amber">This will also permanently delete {deleting.policies} polic{deleting.policies === 1 ? "y" : "ies"} and {deleting.claims} claim{deleting.claims === 1 ? "" : "s"} of this member.</Alert>
          )}
        </Modal>
      )}
    </>
  );
}
