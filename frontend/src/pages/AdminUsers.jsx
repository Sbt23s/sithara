import { useState } from "react";
import api, { errorText } from "../api";
import { useAuth } from "../auth/AuthContext";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { dateTimeText, qs } from "../utils";
import { ROLE_TONE } from "../labels";
import { Alert, Badge, Button, Card, EmptyState, ErrorState, Field, Modal, PageHeader, Pagination, Select, Spinner } from "../components/ui";

const LIMIT = 15;

export default function AdminUsers() {
  const { user: me } = useAuth();
  const toast = useToast();
  const [filters, setFilters] = useState({ role: "", active: "" });
  const [qInput, setQInput] = useState("");
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [pending, setPending] = useState(null);   // { user, role? , is_active? } waiting for confirmation
  const [busy, setBusy] = useState(false);
  const { data, loading, error, reload } = useApi(`/admin/users${qs({ ...filters, q, limit: LIMIT, offset })}`);

  const setF = (e) => { setFilters({ ...filters, [e.target.name]: e.target.value }); setOffset(0); };
  const search = (e) => { e.preventDefault(); setQ(qInput.trim()); setOffset(0); };

  const confirm = async () => {
    setBusy(true);
    const { user, ...change } = pending;
    try {
      await api.patch(`/admin/users/${user.id}`, change);
      toast.success(`${user.full_name} updated`);
      setPending(null);
      reload();
    } catch (err) {
      toast.error(errorText(err));
      setPending(null);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Users & Roles" subtitle="Control who can sign in and what they can do." />
      <form className="filters" onSubmit={search}>
        <Select label="Role" name="role" value={filters.role} onChange={setF}>
          <option value="">All roles</option><option value="user">Customer</option><option value="reviewer">Reviewer</option><option value="admin">Admin</option>
        </Select>
        <Select label="Account" name="active" value={filters.active} onChange={setF}>
          <option value="">All</option><option value="true">Active</option><option value="false">Disabled</option>
        </Select>
        <div className="grow"><Field label="Search" placeholder="Name or email" value={qInput} onChange={(e) => setQInput(e.target.value)} /></div>
        <Button type="submit" variant="secondary">Search</Button>
      </form>

      {error && !data && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <Spinner />}
      {data && (
        <div className={loading ? "dim" : ""}>
          {data.items.length === 0 ? <Card><EmptyState title="No users found" text="No user matches these filters." /></Card> : (
            <Card>
              <div className="table-wrap"><table>
                <thead><tr><th>User</th><th>Mobile</th><th>Role</th><th>Account</th><th className="num">Policies</th><th className="num">Claims</th><th>Last login</th><th></th></tr></thead>
                <tbody>
                  {data.items.map((u) => {
                    const self = u.id === me.id;
                    return (
                      <tr key={u.id}>
                        <td><strong>{u.full_name}</strong>{self && <span className="cell-sub"> (you)</span>}<div className="cell-sub">{u.email}</div></td>
                        <td>{u.mobile}</td>
                        <td><Badge tone={ROLE_TONE[u.role]}>{u.role}</Badge></td>
                        <td><Badge tone={u.is_active ? "green" : "gray"}>{u.is_active ? "Active" : "Disabled"}</Badge></td>
                        <td className="num">{u.policy_count}</td>
                        <td className="num">{u.claim_count}</td>
                        <td className="nowrap">{u.last_login ? dateTimeText(u.last_login) : <span className="cell-sub">Never</span>}</td>
                        <td>
                          {self ? <span className="cell-sub">-</span> : (
                            <div className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
                              <select className="input" style={{ width: 120, padding: "6px 8px" }} value={u.role} aria-label={`Role of ${u.full_name}`}
                                      onChange={(e) => e.target.value !== u.role && setPending({ user: u, role: e.target.value })}>
                                <option value="user">Customer</option><option value="reviewer">Reviewer</option><option value="admin">Admin</option>
                              </select>
                              <Button variant={u.is_active ? "danger" : "secondary"} className="btn-sm" onClick={() => setPending({ user: u, is_active: !u.is_active })}>
                                {u.is_active ? "Disable" : "Enable"}
                              </Button>
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table></div>
            </Card>
          )}
          <Pagination total={data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </div>
      )}

      {pending && (
        <Modal title="Confirm change" onClose={() => setPending(null)}
          footer={<><Button variant="secondary" onClick={() => setPending(null)}>Cancel</Button><Button loading={busy} onClick={confirm}>Confirm</Button></>}>
          {pending.role !== undefined
            ? <p>Change the role of <strong>{pending.user.full_name}</strong> from <strong>{pending.user.role}</strong> to <strong>{pending.role}</strong>?</p>
            : <p>{pending.is_active ? "Enable" : "Disable"} the account of <strong>{pending.user.full_name}</strong>?</p>}
          {pending.role === "admin" && <Alert tone="amber">Admins can manage companies, users and the audit log.</Alert>}
          {pending.is_active === false && <Alert tone="amber">They cannot log in until you enable the account again.</Alert>}
        </Modal>
      )}
    </>
  );
}
