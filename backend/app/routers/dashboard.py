from fastapi import APIRouter, Depends, HTTPException
from app.db import execute, query
from app.security import current_user
from app.routers.policies import fetch_policies

router = APIRouter(tags=["dashboard"])

REMINDER_DAYS = 30    # make a notification when a policy expires within this many days
RENEWAL_WINDOW = 60   # dashboard "upcoming renewals" window (days)
POLICY_TYPES = ["Life", "Health", "Vehicle", "Property"]





def sync_expiry_reminders(user_id, policies):
    """Expiry + premium reminders are created by app.reminders (thresholds are admin settings)."""
    from app.reminders import run_reminders
    run_reminders(user_id)


@router.get("/dashboard")
def dashboard(user=Depends(current_user)):
    policies = fetch_policies(user["id"])
    sync_expiry_reminders(user["id"], policies)
    from app.routers.payments import summary as premium_summary
    prem = premium_summary(user)
    premiums = {"overdue": sum(1 for x in prem if x["status"] == "Overdue"), "due_soon": sum(1 for x in prem if x["status"] == "Due soon"),
                "paid_total": sum(x["paid_total"] for x in prem)}
    active = [p for p in policies if p["status"] == "Active"]

    members = query("SELECT id, full_name, relation FROM family_members WHERE user_id=%s ORDER BY id",
                    (user["id"],)) or []
    rows = query("""SELECT cl.status, COUNT(*) AS n, COALESCE(SUM(cl.claim_amount),0) AS amount
                    FROM policy_claims cl
                    JOIN insurance_policies p ON p.id = cl.policy_id
                    JOIN family_members m ON m.id = p.member_id
                    WHERE m.user_id=%s GROUP BY cl.status""", (user["id"],)) or []
    claims = {r["status"]: r for r in rows}
    n = lambda status: int(claims[status]["n"]) if status in claims else 0

    life_total = sum(float(p["coverage_amount"]) for p in active if p["policy_type"] == "Life")
    all_total = sum(float(p["coverage_amount"]) for p in active)

    return {
        "premiums": premiums,
        "members": len(members),
        "policies": {"total": len(policies), "active": len(active), "expired": len(policies) - len(active)},
        "coverage": {
            "total_active": all_total,
            "life_sum_assured": life_total,
            "non_life_total": all_total - life_total,
            "non_life_remaining": sum(p["remaining_coverage"] for p in active if p["remaining_coverage"] is not None),
        },
        "claims": {
            "total": sum(n(s) for s in ("Pending", "Under Review", "Approved", "Rejected")),
            "pending": n("Pending"), "under_review": n("Under Review"),
            "approved": n("Approved"), "rejected": n("Rejected"),
            "approved_amount": float(claims["Approved"]["amount"]) if "Approved" in claims else 0.0,
        },
        "by_type": [{"type": t,
                     "count": sum(1 for p in active if p["policy_type"] == t),
                     "coverage": sum(float(p["coverage_amount"]) for p in active if p["policy_type"] == t)}
                    for t in POLICY_TYPES],
        "family": [{"id": m["id"], "name": m["full_name"], "relation": m["relation"],
                    "active_policies": sum(1 for p in active if p["member_id"] == m["id"]),
                    "coverage": sum(float(p["coverage_amount"]) for p in active if p["member_id"] == m["id"])}
                   for m in members],
        "renewals": [{"id": p["id"], "policy_number": p["policy_number"], "policy_type": p["policy_type"],
                      "member_name": p["member_name"], "company_name": p["company_name"],
                      "end_date": p["end_date"], "days_to_expiry": p["days_to_expiry"]}
                     for p in sorted(active, key=lambda x: x["days_to_expiry"]) if p["days_to_expiry"] <= RENEWAL_WINDOW],
        "alerts": {"unverified_company_policies":
                   sum(1 for p in active if p["verification_status"] != "Verified")},
    }




    

@router.get("/notifications")
def list_notifications(unread_only: bool = False, limit: int = 50, user=Depends(current_user)):
    sync_expiry_reminders(user["id"], fetch_policies(user["id"]))
    limit = max(1, min(limit, 100))
    items = query("""SELECT id, title, message, is_read, created_at FROM notifications
                     WHERE user_id=%s AND (%s=0 OR is_read=0)
                     ORDER BY id DESC LIMIT %s""", (user["id"], int(unread_only), limit)) or []
    for i in items:
        i["is_read"] = bool(i["is_read"])
    unread = (query("SELECT COUNT(*) AS n FROM notifications WHERE user_id=%s AND is_read=0",
                    (user["id"],), one=True) or {"n": 0})["n"]
    return {"unread": int(unread), "items": items}


@router.get("/notifications/unread-count")
def unread_count(user=Depends(current_user)):
    row = query("SELECT COUNT(*) AS n FROM notifications WHERE user_id=%s AND is_read=0", (user["id"],), one=True)
    return {"unread": int((row or {"n": 0})["n"])}


@router.post("/notifications/read-all")
def read_all(user=Depends(current_user)):
    execute("UPDATE notifications SET is_read=1 WHERE user_id=%s AND is_read=0", (user["id"],))
    return {"ok": True}


@router.post("/notifications/{nid}/read")
def read_one(nid: int, user=Depends(current_user)):
    if not query("SELECT id FROM notifications WHERE id=%s AND user_id=%s", (nid, user["id"]), one=True):
        raise HTTPException(404, "Notification not found")
    execute("UPDATE notifications SET is_read=1 WHERE id=%s", (nid,))
    return {"ok": True}