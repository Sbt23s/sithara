import PdfButton from "../components/PdfButton";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import useApi from "../useApi";
import { inr } from "../utils";
import { Alert, Card, ErrorState, PageHeader, ProgressBar, Spinner, StatCard } from "../components/ui";

const dayLabel = (d) => new Date(`${String(d).slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric" });

function BarRow({ label, value, total, tone }) {
  return (
    <div className="type-row">
      <div className="type-head"><span>{label}</span><strong>{value}</strong></div>
      <ProgressBar value={value} max={total} tone={tone} />
    </div>
  );
}

export default function AdminOverview() {
  const { can } = useAuth();
  const { data, loading, error, reload } = useApi("/admin/stats");
  const header = <PageHeader title="Overview" subtitle="What is happening across the platform." actions={<PdfButton path="/reports/overview.pdf" name="system-overview-report">Download report (PDF)</PdfButton>} />;
  if (error && !data) return <>{header}<ErrorState message={error} onRetry={reload} /></>;
  if (loading && !data) return <>{header}<Spinner /></>;

  const { claims, companies } = data;
  const maxDay = Math.max(1, ...data.claims_last_7_days.map((d) => d.count));
  const total = Math.max(1, claims.total);
  const reviewer = can("claims:review");

  return (
    <>
      {header}
      {claims.open_high_risk > 0 && reviewer && (
        <Alert tone="red">
          {claims.open_high_risk} high-risk claim{claims.open_high_risk === 1 ? " is" : "s are"} waiting for review. <Link to="/admin/claims?risk_level=High&status=Under Review">Review now</Link>
        </Alert>
      )}
      <div className="grid-4" style={{ marginTop: 14 }}>
        <StatCard label="Customers" value={data.customers} tone="blue" hint={`${data.staff} staff accounts`} />
        <StatCard label="Policies" value={data.policies} tone="blue" />
        <StatCard label="Claims" value={claims.total} tone="amber" hint={`${inr(claims.approved_amount)} approved`} />
        <StatCard label="Waiting for review" value={claims.pending_review} tone="amber" hint={`${claims.open_high_risk} high risk`} />
      </div>

      <div className="grid-2">
        <Card title="Claims by status" actions={reviewer && <Link to="/admin/claims">Open claims</Link>}>
          <BarRow label="Pending" value={claims.by_status.Pending} total={total} tone="blue" />
          <BarRow label="Under review" value={claims.by_status["Under Review"]} total={total} tone="amber" />
          <BarRow label="Approved" value={claims.by_status.Approved} total={total} tone="green" />
          <BarRow label="Rejected" value={claims.by_status.Rejected} total={total} tone="red" />
        </Card>
        <Card title="Fraud risk levels (AI model)">
          <BarRow label="Low risk" value={claims.by_risk.Low} total={total} tone="green" />
          <BarRow label="Medium risk" value={claims.by_risk.Medium} total={total} tone="amber" />
          <BarRow label="High risk" value={claims.by_risk.High} total={total} tone="red" />
          <p className="muted small" style={{ marginTop: 10 }}>The score is a decision aid. A human reviewer makes the final decision.</p>
        </Card>
      </div>

      <div className="grid-2">
        <Card title="Claims submitted in the last 7 days">
          <div className="chart-cols">
            {data.claims_last_7_days.map((d) => (
              <div className="chart-col" key={d.date} title={`${d.count} claim(s)`}>
                <strong>{d.count}</strong>
                <div className="chart-bar" style={{ height: `${Math.round((d.count / maxDay) * 100)}px` }} />
                <span className="chart-label">{dayLabel(d.date)}</span>
              </div>
            ))}
          </div>
        </Card>
        <Card title="Insurance companies" actions={can("companies:manage") && <Link to="/admin/companies">Manage</Link>}>
          <div className="list-item"><span>Total companies</span><strong>{companies.total}</strong></div>
          <div className="list-item"><span>Verified</span><strong>{companies.verified}</strong></div>
          <div className="list-item"><span>Need attention (unverified or verification required)</span><strong>{companies.need_attention}</strong></div>
        </Card>
      </div>
    </>
  );
}
