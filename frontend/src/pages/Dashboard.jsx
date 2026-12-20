import PdfButton from "../components/PdfButton";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import useApi from "../useApi";
import { inr, dateText } from "../utils";
import {
  Alert, Badge, Card, EmptyState, ErrorState, PageHeader, ProgressBar, Spinner, StatCard,
} from "../components/ui";

import { TYPE_TONE, daysText, daysTone } from "../labels";

export default function Dashboard() {
  const { user } = useAuth();
  const { data, loading, error, reload } = useApi("/dashboard");

  const header = (
    <PageHeader
      title={`Welcome back, ${user.full_name.split(" ")[0]}`}
      subtitle="A summary of your insurance cover and claims."
      actions={<>
        <PdfButton path="/reports/family.pdf" name="family-insurance-report">Download report (PDF)</PdfButton>
        <Link className="btn btn-secondary" to="/policies">My policies</Link>
        <Link className="btn btn-primary" to="/claims">Submit a claim</Link>
      </>}
    />
  );

  if (loading && !data) return <>{header}<Spinner /></>;
  if (error && !data) return <>{header}<ErrorState message={error} onRetry={reload} /></>;

  const { policies, coverage, claims, by_type, family, renewals, alerts, premiums } = data;
  const nonLifeUsed = coverage.non_life_total - coverage.non_life_remaining;

  return (
    <>
      {header}

      {policies.total === 0 && (
        <Card>
          <EmptyState title="No policies yet" text="Add your first policy to see your coverage here." />
          <div style={{ textAlign: "center" }}><Link className="btn btn-primary" to="/policies">Add a policy</Link></div>
        </Card>
      )}

      {alerts.unverified_company_policies > 0 && (
        <Alert tone="amber">
          {alerts.unverified_company_policies} of your active {alerts.unverified_company_policies === 1 ? "policy is" : "policies are"} with
          an insurance company that is not verified yet. Check the company before you rely on this cover.
        </Alert>
      )}

      {premiums && premiums.overdue > 0 && (
        <Alert tone="red">{premiums.overdue} {premiums.overdue === 1 ? "policy has" : "policies have"} an overdue premium. <Link to="/payments">Open Premium Payments</Link></Alert>
      )}
      {premiums && premiums.due_soon > 0 && (
        <Alert tone="amber">{premiums.due_soon} {premiums.due_soon === 1 ? "premium is" : "premiums are"} due soon. <Link to="/payments">View due dates</Link></Alert>
      )}

      <div className="grid-4" style={{ marginTop: 14 }}>
        <StatCard label="Total active coverage" value={inr(coverage.total_active)} tone="blue"
                  hint={`${policies.active} active · ${policies.expired} expired`} />
        <StatCard label="Life sum assured" value={inr(coverage.life_sum_assured)} tone="blue"
                  hint="Paid to the nominee (no running balance)" />
        <StatCard label="Remaining (Health, Vehicle, Property)" value={inr(coverage.non_life_remaining)} tone="green"
                  hint={`of ${inr(coverage.non_life_total)}`} />
        <StatCard label="Claims" value={claims.total} tone="amber"
                  hint={`${claims.pending + claims.under_review} open · ${inr(claims.approved_amount)} approved`} />
      </div>

      <div className="grid-2" style={{ alignItems: "start" }}>
        <Card title="Coverage used">
          <ProgressBar value={nonLifeUsed} max={coverage.non_life_total} tone="amber" />
          <p className="muted" style={{ marginTop: 10 }}>
            {inr(nonLifeUsed)} used of {inr(coverage.non_life_total)} (approved claims only)
          </p>
        </Card>

        <Card title="Claims overview" actions={<Link to="/claims">View all</Link>}>
          <div className="list-item"><span>Pending</span><Badge tone="blue">{claims.pending}</Badge></div>
          <div className="list-item"><span>Under review</span><Badge tone="amber">{claims.under_review}</Badge></div>
          <div className="list-item"><span>Approved</span><Badge tone="green">{claims.approved}</Badge></div>
          <div className="list-item"><span>Rejected</span><Badge tone="red">{claims.rejected}</Badge></div>
        </Card>
      </div>

      <div className="grid-2" style={{ alignItems: "start" }}>
        <Card title="Coverage by type">
          {by_type.map((t) => (
            <div key={t.type} className="type-row">
              <div className="type-head">
                <span><Badge tone={TYPE_TONE[t.type]}>{t.type}</Badge> <span className="muted">{t.count} {t.count === 1 ? "policy" : "policies"}</span></span>
                <strong>{inr(t.coverage)}</strong>
              </div>
              <ProgressBar value={t.coverage} max={coverage.total_active} tone={TYPE_TONE[t.type]} />
            </div>
          ))}
        </Card>

        <Card title="Family members" actions={<Link to="/family">Manage</Link>}>
          <div className="table-wrap"><table>
            <thead><tr><th>Name</th><th>Relation</th><th>Policies</th><th>Coverage</th></tr></thead>
            <tbody>
              {family.map((m) => (
                <tr key={m.id}><td>{m.name}</td><td>{m.relation}</td><td>{m.active_policies}</td><td>{inr(m.coverage)}</td></tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      </div>

      <Card title="Upcoming renewals (next 60 days)" actions={<Link to="/policies">All policies</Link>}>
        {renewals.length === 0 ? (
          <EmptyState title="Nothing to renew soon" text="No active policy expires in the next 60 days." />
        ) : renewals.map((r) => (
          <div className="list-item" key={r.id}>
            <div>
              <strong>{r.policy_number}</strong> <Badge tone={TYPE_TONE[r.policy_type]}>{r.policy_type}</Badge>
              <div className="muted small">{r.member_name} · {r.company_name} · ends {dateText(r.end_date)}</div>
            </div>
            <Badge tone={daysTone(r.days_to_expiry)}>{daysText(r.days_to_expiry)}</Badge>
          </div>
        ))}
      </Card>
    </>
  );
}
