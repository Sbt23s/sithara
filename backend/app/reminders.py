"""Automatic reminders: policy expiry and premium due/overdue.
One notification (and one email) per policy+date+stage, never repeated (unique dedupe_key).
Runs at server start, every hour in a background thread, when a customer opens the dashboard,
and on demand from the admin Settings page. Day thresholds come from the admin Settings."""
import threading
import time
from datetime import date
from . import settings as cfg
from .db import execute, query
from .mailer import send_email


def _notify(user, title, message, key, email_subject=None):
    new_id = execute("INSERT IGNORE INTO notifications (user_id, title, message, dedupe_key) VALUES (%s,%s,%s,%s)",
                     (user["id"], title, message, key))
    if new_id and email_subject:
        send_email(user["email"], email_subject, f"Hello {user['full_name']},\n\n{message}\n\nOpen ClaimGuard to manage your policies.")
    return 1 if new_id else 0


def run_reminders(user_id=None):
    from app.routers.payments import payment_state
    today = date.today()
    created = 0
    where, params = ("AND u.id=%s", (user_id,)) if user_id else ("", ())
    rows = query(f"""SELECT p.id, p.policy_number, p.policy_type, p.start_date, p.end_date, p.premium_amount,
                            p.premium_frequency, m.full_name AS member_name,
                            u.id AS uid, u.full_name, u.email,
                            (SELECT COUNT(*) FROM premium_payments x WHERE x.policy_id=p.id) AS paid_count,
                            (SELECT COALESCE(SUM(x.amount),0) FROM premium_payments x WHERE x.policy_id=p.id) AS paid_total
                     FROM insurance_policies p
                     JOIN family_members m ON m.id=p.member_id
                     JOIN users u ON u.id=m.user_id
                     WHERE u.is_active=1 {where}""", params) or []
    thresholds = cfg.get("expiry_days")
    for r in rows:
        user = {"id": r["uid"], "full_name": r["full_name"], "email": r["email"]}
        left = (r["end_date"] - today).days
        label = f"{r['policy_number']} ({r['member_name']})"
        if 0 <= left <= max(thresholds):
            stage = min(t for t in thresholds if t >= left)          # tightest stage reached
            when = "today" if left == 0 else f"in {left} day{'s' if left != 1 else ''}"
            created += _notify(user, "Policy expiring soon",
                               f"Policy {label} expires {when} ({r['end_date']:%d %b %Y}). Renew it to stay covered.",
                               f"exp:{r['id']}:{r['end_date']}:{stage}", "Your policy is expiring soon")
        if left >= -1:                                                # premium reminders only for live policies
            st = payment_state(r, int(r["paid_count"]), float(r["paid_total"]), today)
            if st["status"] == "Overdue":
                created += _notify(user, "Premium overdue",
                                   f"Premium of Rs. {float(r['premium_amount']):,.0f} for {label} was due on {st['next_due']:%d %b %Y}.",
                                   f"pay:{r['id']}:{st['next_due']}:late", "Premium payment overdue")
            elif st["status"] == "Due soon":
                created += _notify(user, "Premium due soon",
                                   f"Premium of Rs. {float(r['premium_amount']):,.0f} for {label} is due on {st['next_due']:%d %b %Y}.",
                                   f"pay:{r['id']}:{st['next_due']}:soon", "Premium payment due soon")
    return created


def start_scheduler(interval_seconds=3600):
    def loop():
        time.sleep(5)
        while True:
            try:
                run_reminders()
            except Exception as e:                                   # a failed run must never stop the loop
                print(f"[reminders] run failed: {type(e).__name__}: {e}")
            time.sleep(interval_seconds)
    threading.Thread(target=loop, daemon=True, name="reminders").start()
