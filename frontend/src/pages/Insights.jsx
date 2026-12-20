import useApi from "../useApi";
import PdfButton from "../components/PdfButton";
import { inr } from "../utils";
import { Alert, Badge, Card, EmptyState, ErrorState, PageHeader, Spinner, StatCard } from "../components/ui";

const TONE = { high: "red", medium: "amber", info: "blue" };
const LABEL = { high: "Needs attention", medium: "Worth a look", info: "For your information" };

export default function Insights() {
  const { data, error, reload } = useApi("/insights/family");
  const header = (extra) => <PageHeader title="AI Insights" subtitle="Gaps, renewals and premium alerts found in your family's insurance."
    actions={extra} />;
  if (error && !data) return <>{header()}<ErrorState message={error} onRetry={reload} /></>;
  if (!data) return <>{header()}<Spinner /></>;
  const s = data.summary, c = data.claims;
  return (
    <>
      {header(<PdfButton path="/reports/family-insights.pdf" name="family-ai-insights.pdf">Download insights PDF</PdfButton>)}
      <div className="grid-4">
        <StatCard label="Protection score" value={`${data.score}/100`} hint="100 = no gaps found" tone={data.score >= 80 ? "green" : data.score >= 50 ? "amber" : "red"} />
        <StatCard label="Active policies" value={s.active} hint={`${s.members} family members`} />
        <StatCard label="Total active cover" value={inr(s.total_cover)} tone="blue" />
        <StatCard label="Needs attention" value={s.high} hint={`${s.medium} more worth a look`} tone={s.high ? "red" : "green"} />
      </div>
      {data.items.length === 0 ? (
        <Card><EmptyState title="No gaps found" text="Based on the data you entered, your family cover looks complete." /></Card>
      ) : ["high", "medium", "info"].map((sev) => {
        const rows = data.items.filter((i) => i.severity === sev);
        return rows.length > 0 && (
          <Card key={sev} title={LABEL[sev]}>
            <div className="insight-list" data-testid={`insights-${sev}`}>
              {rows.map((i, k) => (
                <div key={k} className="insight">
                  <div><Badge tone={TONE[sev]}>{i.category}</Badge> <strong>{i.title}</strong></div>
                  <div className="cell-sub">{i.detail}</div>
                  {i.action && <div className="small"><em>Suggested step: {i.action}</em></div>}
                </div>))}
            </div>
          </Card>);
      })}
      <Card title="Your claim history">
        <div className="grid-4">
          <StatCard label="Claims filed" value={c.n} />
          <StatCard label="Approved" value={c.approved} hint={inr(c.approved_amount)} tone="green" />
          <StatCard label="Rejected" value={c.rejected} tone="red" />
          <StatCard label="Open" value={c.open_n} tone="amber" />
        </div>
      </Card>
      <Alert tone="amber">{data.note}</Alert>
    </>
  );
}
