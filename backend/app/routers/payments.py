"""Premium payment tracking. Instalments fall every N months from the policy start date
(Monthly=1, Quarterly=3, Half-yearly=6, Yearly=12); each payment record settles the oldest unpaid instalment."""
import calendar
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app import settings as cfg
from app.audit import log_action
from app.validation import Text
from app.db import execute, query
from app.security import current_user

router = APIRouter(prefix="/payments", tags=["payments"])
STEP = {"Monthly": 1, "Quarterly": 3, "Half-yearly": 6, "Yearly": 12}
METHODS = ("Online", "UPI", "Card", "Net banking", "Cheque", "Cash", "Auto-debit")


def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def installments(start: date, end: date, frequency: str):
    step, out, k = STEP.get(frequency, 12), [], 0
    while True:
        d = add_months(start, k * step)
        if d >= end:
            break
        out.append(d)
        k += 1
    return out or [start]


def payment_state(policy: dict, paid_count: int, paid_total: float, today=None):
    """policy needs start_date, end_date, premium_frequency, premium_amount."""
    today = today or date.today()
    plan = installments(policy["start_date"], policy["end_date"], policy["premium_frequency"])
    due_so_far = sum(1 for d in plan if d <= today)
    next_due = plan[paid_count] if paid_count < len(plan) else None
    if next_due is None:
        status = "Paid up"
    elif next_due < today:
        status = "Overdue"
    elif (next_due - today).days <= cfg.get("payment_due_days"):
        status = "Due soon"
    else:
        status = "Up to date"
    if next_due is None and policy["end_date"] < today:
        status = "Completed"
    return {"installments_total": len(plan), "installments_paid": min(paid_count, len(plan)),
            "installments_due_so_far": due_so_far, "next_due": next_due,
            "days_to_due": (next_due - today).days if next_due else None, "status": status,
            "paid_total": paid_total, "overdue_count": max(due_so_far - paid_count, 0)}


def user_policy(pid, user_id):
    return query("""SELECT p.* FROM insurance_policies p JOIN family_members m ON m.id=p.member_id
                    WHERE p.id=%s AND m.user_id=%s""", (pid, user_id), one=True)


@router.get("/summary")
def summary(user=Depends(current_user)):
    rows = query("""SELECT p.id, p.policy_number, p.policy_type, p.start_date, p.end_date, p.premium_amount,
                           p.premium_frequency, m.full_name AS member_name, c.name AS company_name,
                           (SELECT COUNT(*) FROM premium_payments x WHERE x.policy_id=p.id) AS paid_count,
                           (SELECT COALESCE(SUM(x.amount),0) FROM premium_payments x WHERE x.policy_id=p.id) AS paid_total,
                           (SELECT MAX(x.paid_on) FROM premium_payments x WHERE x.policy_id=p.id) AS last_paid
                    FROM insurance_policies p
                    JOIN family_members m ON m.id=p.member_id
                    JOIN insurance_companies c ON c.id=p.company_id
                    WHERE m.user_id=%s ORDER BY p.end_date""", (user["id"],)) or []
    for r in rows:
        r.update(payment_state(r, int(r["paid_count"]), float(r["paid_total"])))
    return rows


@router.get("/policy/{pid}")
def history(pid: int, user=Depends(current_user)):
    if not user_policy(pid, user["id"]):
        raise HTTPException(404, "Policy not found")
    return query("SELECT * FROM premium_payments WHERE policy_id=%s ORDER BY paid_on DESC, id DESC", (pid,)) or []


class PaymentIn(BaseModel):
    policy_id: int
    amount: float = Field(gt=0, le=100000000)
    paid_on: date
    method: str = "Online"
    reference_no: Optional[Text] = Field(None, max_length=60)


@router.post("", status_code=201)
def add_payment(d: PaymentIn, user=Depends(current_user)):
    p = user_policy(d.policy_id, user["id"])
    if not p:
        raise HTTPException(404, "Policy not found")
    if d.method not in METHODS:
        raise HTTPException(400, "Choose a valid payment method")
    if d.paid_on > date.today():
        raise HTTPException(400, "Payment date cannot be in the future")
    if d.paid_on < p["start_date"]:
        raise HTTPException(400, "Payment date is before the policy start date")
    n = query("SELECT COUNT(*) AS n FROM premium_payments WHERE policy_id=%s", (p["id"],), one=True)["n"]
    plan = installments(p["start_date"], p["end_date"], p["premium_frequency"])
    if n >= len(plan):
        raise HTTPException(400, "All premium instalments of this policy are already paid")
    label = f"Instalment {n + 1} of {len(plan)} (due {plan[n].strftime('%d %b %Y')})"
    pid = execute("""INSERT INTO premium_payments (policy_id, amount, paid_on, period_label, method, reference_no)
                     VALUES (%s,%s,%s,%s,%s,%s)""",
                  (p["id"], round(d.amount, 2), d.paid_on, label, d.method, (d.reference_no or "").strip() or None))
    log_action(user["id"], "premium_paid", "policy", p["id"], f"Rs. {d.amount:,.0f}")
    execute("INSERT INTO notifications (user_id, title, message) VALUES (%s,%s,%s)",
            (user["id"], "Premium payment recorded", f"Rs. {d.amount:,.0f} recorded for policy {p.get('policy_number', '')} - {label}."))
    return {"id": pid, "period_label": label}


@router.delete("/{payment_id}")
def delete_payment(payment_id: int, user=Depends(current_user)):
    row = query("""SELECT x.id FROM premium_payments x JOIN insurance_policies p ON p.id=x.policy_id
                   JOIN family_members m ON m.id=p.member_id WHERE x.id=%s AND m.user_id=%s""",
                (payment_id, user["id"]), one=True)
    if not row:
        raise HTTPException(404, "Payment not found")
    execute("DELETE FROM premium_payments WHERE id=%s", (payment_id,))
    return {"ok": True}
