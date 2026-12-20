import { useState } from "react";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { inr, dateText, qs } from "../utils";
import { COMPANY_TONE, TYPE_TONE } from "../labels";
import { Alert, Badge, Button, Card, EmptyState, ErrorState, Field, Modal, PageHeader, Pagination, Select, Spinner } from "../components/ui";

const LIMIT = 15;

export default function AdminPolicies() {
  const toast = useToast();
  const [filters, setFilters] = useState({ policy_type: "", status: "", company_id: "" });
  const [qInput, setQInput] = useState("");
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [del, setDel] = useState(null);
  const comp = useApi("/companies");
  const { data, error, reload } = useApi(`/admin/policies${qs({ ...filters, q, limit: LIMIT, offset })}`);
  const setF = (e) => { setFilters({ ...filters, [e.target.name]: e.target.value }); setOffset(0); };
  const remove = async () => {
    try { await api.delete(`/admin/policies/${del.id}`); toast.success("Policy deleted"); setDel(null); reload(); }
    catch (e) { toast.error(errorText(e)); }
  };
  return (
    <>
      <PageHeader title="All Policies" subtitle="Every policy across all customers." />
      <form className="filters" onSubmit={(e) => { e.preventDefault(); setQ(qInput.trim()); setOffset(0); }}>
        <Select label="Type" name="policy_type" value={filters.policy_type} onChange={setF}><option value="">All</option>{["Life", "Health", "Vehicle", "Property"].map((t) => <option key={t}>{t}</option>)}</Select>
        <Select label="Status" name="status" value={filters.status} onChange={setF}><option value="">All</option><option>Active</option><option>Expired</option></Select>
        <Select label="Company" name="company_id" value={filters.company_id} onChange={setF}><option value="">All</option>{(comp.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
        <div className="grow"><Field label="Search" name="q" placeholder="Policy no., customer or member" value={qInput} onChange={(e) => setQInput(e.target.value)} /></div>
        <Button type="submit">Search</Button>
      </form>
      {error && !data ? <ErrorState message={error} onRetry={reload} /> : !data ? <Spinner /> : (
        <Card>
          {data.items.length === 0 ? <EmptyState title="No policies found" text="Try changing the filters." /> : (
            <div className="table-wrap"><table className="table"><thead><tr><th>Policy</th><th>Customer / member</th><th>Type</th><th>Company</th><th>Ends</th><th>Cover</th><th>Claims</th><th></th></tr></thead><tbody>
              {data.items.map((p) => (
                <tr key={p.id}><td><strong>{p.policy_number}</strong></td><td>{p.customer_name}<div className="cell-sub">{p.member_name}</div></td>
                  <td><Badge tone={TYPE_TONE[p.policy_type]}>{p.policy_type}</Badge></td>
                  <td>{p.company_name} <Badge tone={COMPANY_TONE[p.verification_status]}>{p.verification_status}</Badge></td>
                  <td>{dateText(p.end_date)} <Badge tone={p.is_active ? "green" : "gray"}>{p.is_active ? "Active" : "Expired"}</Badge></td>
                  <td>{inr(p.coverage_amount)}</td><td>{p.claims}</td>
                  <td><Button variant="secondary" className="btn-sm" onClick={() => setDel(p)}>Delete</Button></td></tr>))}
            </tbody></table></div>
          )}
          <Pagination total={data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </Card>
      )}
      {del && (
        <Modal title="Delete policy?" onClose={() => setDel(null)} footer={<><Button variant="secondary" onClick={() => setDel(null)}>Cancel</Button><Button variant="danger" onClick={remove}>Yes, delete</Button></>}>
          <p>Delete policy <strong>{del.policy_number}</strong> of {del.customer_name}?</p><Alert tone="amber">Its claims and payments are deleted too. This cannot be undone.</Alert>
        </Modal>)}
    </>
  );
}
