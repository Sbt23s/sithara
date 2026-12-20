import { vAmount } from "../validators";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { inr, dateText, todayISO } from "../utils";
import { TYPE_TONE } from "../labels";
import { Alert, Badge, Button, Card, EmptyState, ErrorState, Field, Modal, PageHeader, ProgressBar, Select, Spinner, StatCard } from "../components/ui";

const METHODS = ["Online", "UPI", "Card", "Net banking", "Cheque", "Cash", "Auto-debit"];
const STATUS_TONE = { Overdue: "red", "Due soon": "amber", "Up to date": "green", "Paid up": "blue", Completed: "gray" };

function PayForm({ policy, onClose, onSaved }) {
  const toast = useToast();
  const [form, setForm] = useState({ amount: policy.premium_amount, paid_on: todayISO(), method: "Online", reference_no: "" });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    setError("");
    const am = vAmount(form.amount, "Amount paid", { max: 1e8 });
    if (am) return setError(am);
    if (!form.paid_on) return setError("Choose the payment date.");
    if (form.paid_on > todayISO()) return setError("Payment date cannot be in the future.");
    setSaving(true);
    try {
      await api.post("/payments", { policy_id: policy.id, amount: Number(form.amount), paid_on: form.paid_on, method: form.method, reference_no: form.reference_no.trim() || null });
      toast.success("Payment recorded");
      onSaved();
    } catch (err) { setError(errorText(err)); } finally { setSaving(false); }
  };
  return (
    <Modal title={`Record premium: ${policy.policy_number}`} onClose={onClose}
      footer={<><Button variant="secondary" type="button" onClick={onClose}>Cancel</Button><Button type="submit" form="pay-form" loading={saving}>Save payment</Button></>}>
      {error && <Alert>{error}</Alert>}
      <p className="cell-sub">This settles instalment {policy.installments_paid + 1} of {policy.installments_total}
        {policy.next_due && <> (due {dateText(policy.next_due)})</>}.</p>
      <form id="pay-form" onSubmit={submit} noValidate>
        <div className="form-grid">
          <Field label="Amount paid (Rs.)" name="amount" type="number" min="1" step="0.01" value={form.amount} onChange={change} />
          <Field label="Payment date" name="paid_on" type="date" max={todayISO()} value={form.paid_on} onChange={change} />
          <Select label="Method" name="method" value={form.method} onChange={change}>{METHODS.map((m) => <option key={m}>{m}</option>)}</Select>
          <Field label="Reference / receipt no. (optional)" name="reference_no" maxLength={60} value={form.reference_no} onChange={change} />
        </div>
      </form>
    </Modal>
  );
}

function History({ policy, onClose, onChanged }) {
  const toast = useToast();
  const h = useApi(`/payments/policy/${policy.id}`);
  const remove = async (id) => {
    try { await api.delete(`/payments/${id}`); toast.success("Payment removed"); h.reload(); onChanged(); }
    catch (err) { toast.error(errorText(err)); }
  };
  return (
    <Modal title={`Payment history: ${policy.policy_number}`} wide onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      {!h.data ? <Spinner /> : h.data.length === 0 ? <EmptyState title="No payments yet" text="Record your first premium payment." /> : (
        <div className="table-wrap"><table className="table">
          <thead><tr><th>Date</th><th>Instalment</th><th>Amount</th><th>Method</th><th>Reference</th><th></th></tr></thead>
          <tbody>{h.data.map((x) => (
            <tr key={x.id}><td>{dateText(x.paid_on)}</td><td>{x.period_label}</td><td>{inr(x.amount)}</td><td>{x.method}</td><td>{x.reference_no || "-"}</td>
              <td><Button variant="secondary" className="btn-sm" onClick={() => remove(x.id)}>Remove</Button></td></tr>
          ))}</tbody>
        </table></div>
      )}
    </Modal>
  );
}

export default function Payments() {
  const [params] = useSearchParams();
  const sum = useApi("/payments/summary");
  const [paying, setPaying] = useState(null);
  const [viewing, setViewing] = useState(null);
  const focus = params.get("policy");
  const header = <PageHeader title="Premium Payments" subtitle="Track instalments, due dates and payment history of every policy." />;
  if (sum.error && !sum.data) return <>{header}<ErrorState message={sum.error} onRetry={sum.reload} /></>;
  if (!sum.data) return <>{header}<Spinner /></>;

  const rows = [...sum.data].sort((a, b) => (String(a.id) === focus ? -1 : String(b.id) === focus ? 1 : 0));
  const overdue = sum.data.filter((p) => p.status === "Overdue").length;
  const soon = sum.data.filter((p) => p.status === "Due soon").length;
  const total = sum.data.reduce((t, p) => t + p.paid_total, 0);
  const refresh = () => sum.reload();

  return (
    <>
      {header}
      <div className="stats">
        <StatCard label="Overdue" value={overdue} tone={overdue ? "red" : "green"} hint="policies with unpaid instalments" />
        <StatCard label="Due soon" value={soon} tone={soon ? "amber" : "green"} hint="within the reminder window" />
        <StatCard label="Total premium paid" value={inr(total)} tone="blue" hint="all recorded payments" />
      </div>
      {rows.length === 0 && <Card><EmptyState title="No policies yet" text="Add a policy first, then record its premium payments here." /></Card>}
      <div className="cards-grid">
        {rows.map((p) => (
          <div className="item-card" key={p.id} style={String(p.id) === focus ? { outline: "2px solid #2563eb" } : undefined}>
            <div className="item-head">
              <div><div className="item-title">{p.policy_number}</div><div className="cell-sub">{p.member_name} · {p.company_name}</div></div>
              <div className="row" style={{ gap: 6 }}><Badge tone={TYPE_TONE[p.policy_type]}>{p.policy_type}</Badge><Badge tone={STATUS_TONE[p.status]}>{p.status}</Badge></div>
            </div>
            <dl className="kv">
              <dt>Premium</dt><dd>{inr(p.premium_amount)} · {p.premium_frequency.toLowerCase()}</dd>
              <dt>Next due</dt><dd>{p.next_due ? <>{dateText(p.next_due)} <span className="cell-sub">({p.days_to_due < 0 ? `${-p.days_to_due} days late` : p.days_to_due === 0 ? "today" : `in ${p.days_to_due} days`})</span></> : "None"}</dd>
              <dt>Paid so far</dt><dd>{inr(p.paid_total)}{p.last_paid && <span className="cell-sub"> · last on {dateText(p.last_paid)}</span>}</dd>
            </dl>
            <div>
              <div className="cell-sub" style={{ marginBottom: 6 }}>{p.installments_paid} of {p.installments_total} instalments paid{p.overdue_count > 0 && ` · ${p.overdue_count} overdue`}</div>
              <ProgressBar value={p.installments_paid} max={p.installments_total} tone={p.status === "Overdue" ? "red" : "green"} />
            </div>
            <div className="item-actions">
              <Button className="btn-sm" disabled={!p.next_due} onClick={() => setPaying(p)}>Record payment</Button>
              <Button variant="secondary" className="btn-sm" onClick={() => setViewing(p)}>History</Button>
            </div>
          </div>
        ))}
      </div>
      {paying && <PayForm policy={paying} onClose={() => setPaying(null)} onSaved={() => { setPaying(null); refresh(); }} />}
      {viewing && <History policy={viewing} onClose={() => setViewing(null)} onChanged={refresh} />}
    </>
  );
}
