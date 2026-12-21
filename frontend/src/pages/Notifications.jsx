import { useEffect, useState } from "react";
import api, { errorText } from "../api";
import useApi from "../useApi";
import { useToast } from "../components/Toast";
import { qs, timeAgo } from "../utils";
import { Badge, Button, Card, EmptyState, ErrorState, PageHeader, Spinner } from "../components/ui";

function kind(title) {
  if (/high-risk/i.test(title)) return ["red", "Alert"];
  if (/expir|overdue|due soon/i.test(title)) return ["amber", "Reminder"];
  if (/payment|premium/i.test(title)) return ["green", "Payment"];
  if (/policy/i.test(title)) return ["green", "Policy"];
  if (/claim/i.test(title)) return ["blue", "Claim"];
  if (/model|retrain|forecast/i.test(title)) return ["blue", "System"];
  return ["gray", "Info"];
}

const changed = () => window.dispatchEvent(new Event("notifications:changed"));   // refreshes the bell number

export default function Notifications() {
  const toast = useToast();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const { data, loading, error, reload } = useApi(`/notifications${qs({ unread_only: unreadOnly ? "true" : "" })}`);

  useEffect(() => {   // live list: refresh every 15 s and whenever the bell notices something new
    const t = setInterval(reload, 15000);
    return () => clearInterval(t);
  }, [reload]);

  const markOne = async (n) => {
    if (n.is_read) return;
    try { await api.post(`/notifications/${n.id}/read`); changed(); reload(); }
    catch (err) { toast.error(errorText(err)); }
  };
  const markAll = async () => {
    try { await api.post("/notifications/read-all"); toast.success("All notifications marked as read"); changed(); reload(); }
    catch (err) { toast.error(errorText(err)); }
  };

  const header = (
    <PageHeader title="Notifications" subtitle="Policy reminders and claim updates."
      actions={<>
        <Button variant="secondary" onClick={() => setUnreadOnly(!unreadOnly)}>{unreadOnly ? "Show all" : "Show unread only"}</Button>
        <Button onClick={markAll} disabled={!data || data.unread === 0}>Mark all as read</Button>
      </>} />
  );
  if (error && !data) return <>{header}<ErrorState message={error} onRetry={reload} /></>;
  if (loading && !data) return <>{header}<Spinner /></>;

  return (
    <>
      {header}
      <Card>
        <div className="muted" style={{ marginBottom: 8 }}>{data.unread} unread</div>
        {data.items.length === 0
          ? <EmptyState title={unreadOnly ? "No unread notifications" : "No notifications yet"} text="You are all caught up." />
          : <div style={{ margin: "0 -18px -18px" }}>
              {data.items.map((n) => {
                const [tone, label] = kind(n.title);
                return (
                  <div key={n.id} className={`notif${n.is_read ? "" : " unread"}`} onClick={() => markOne(n)}>
                    <span className={`notif-dot${n.is_read ? " read" : ""}`} />
                    <div className="notif-body">
                      <div className="notif-title">{n.title} <Badge tone={tone}>{label}</Badge></div>
                      <div>{n.message}</div>
                      <div className="cell-sub">{timeAgo(n.created_at)}</div>
                    </div>
                  </div>
                );
              })}
            </div>}
      </Card>
    </>
  );
}
