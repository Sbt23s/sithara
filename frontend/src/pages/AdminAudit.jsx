import { useState } from "react";
import useApi from "../useApi";
import { dateTimeText, qs } from "../utils";
import { Badge, Card, EmptyState, ErrorState, Field, PageHeader, Select, Spinner } from "../components/ui";

const tone = (a) => (/failed|disabled|rejected/.test(a) ? "red" : /created|enabled|approved|login$/.test(a) ? "green" : /changed|updated/.test(a) ? "amber" : "gray");

export default function AdminAudit() {
  const [limit, setLimit] = useState("100");
  const [text, setText] = useState("");
  const { data, loading, error, reload } = useApi(`/admin/audit-logs${qs({ limit })}`);
  const header = <PageHeader title="Audit Log" subtitle="A permanent record of who did what." />;
  if (error && !data) return <>{header}<ErrorState message={error} onRetry={reload} /></>;
  if (loading && !data) return <>{header}<Spinner /></>;

  const t = text.trim().toLowerCase();
  const rows = data.filter((r) => !t || [r.action, r.actor_name, r.actor_email, r.details, r.target_type].some((v) => String(v || "").toLowerCase().includes(t)));

  return (
    <>
      {header}
      <div className="filters">
        <div className="grow"><Field label="Filter" placeholder="Action, person or detail" value={text} onChange={(e) => setText(e.target.value)} /></div>
        <Select label="Show last" value={limit} onChange={(e) => setLimit(e.target.value)}>
          <option value="50">50 entries</option><option value="100">100 entries</option><option value="200">200 entries</option><option value="500">500 entries</option>
        </Select>
      </div>
      {rows.length === 0 ? <Card><EmptyState title="No entries" text="Nothing matches this filter." /></Card> : (
        <Card>
          <div className="table-wrap"><table>
            <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Target</th><th>Details</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="nowrap">{dateTimeText(r.created_at)}</td>
                  <td>{r.actor_name || <span className="cell-sub">Anonymous</span>}<div className="cell-sub">{r.actor_email}</div></td>
                  <td><Badge tone={tone(r.action)}>{r.action}</Badge></td>
                  <td>{r.target_type ? `${r.target_type} #${r.target_id}` : <span className="cell-sub">-</span>}</td>
                  <td className="cell-sub">{r.details}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}
    </>
  );
}
