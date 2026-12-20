"""AI family insights. Rule-based and explainable: finds coverage gaps, renewals, unpaid premiums and
claim patterns from the customer's own data. It does NOT compare different insurance types with each other
(a vehicle IDV and a health cover are not comparable), only same-type cover against common benchmarks."""
from datetime import date
from fastapi import APIRouter, Depends
from app.db import query
from app.routers.payments import summary as premium_summary
from app.routers.policies import fetch_policies
from app.security import current_user

router = APIRouter(prefix="/insights", tags=["insights"])

HEALTH_MIN = 500_000        # common minimum family-floater benchmark
LIFE_MIN = 1_000_000
CHILD = ("son", "daughter", "child")


def build_insights(user_id: int):
    members = query("SELECT id, full_name, relation, date_of_birth FROM family_members WHERE user_id=%s ORDER BY id", (user_id,)) or []
    pols = fetch_policies(user_id)
    prem = premium_summary({"id": user_id})
    today = date.today()
    items = []

    def add(sev, cat, title, detail, action=None):
        items.append({"severity": sev, "category": cat, "title": title, "detail": detail, "action": action})

    active = [p for p in pols if p["status"] == "Active"]
    if not members:
        add("info", "Setup", "No family members added", "Add your family members first so ClaimGuard can check who is covered.", "Go to Family")
    for m in members:
        mine = [p for p in active if p["member_id"] == m["id"]]
        types = {p["policy_type"] for p in mine}
        is_child = m["relation"].strip().lower() in CHILD
        if "Health" not in types:
            add("high", "Coverage gap", f"{m['full_name']} ({m['relation']}) has no active Health cover",
                "A medical emergency would have to be paid from savings.", "Add a Health policy")
        if "Life" not in types and not is_child:
            add("high", "Coverage gap", f"{m['full_name']} ({m['relation']}) has no active Life cover",
                "Life cover protects the family's income and loans.", "Add a Life policy")
        for p in mine:
            lo = {"Health": HEALTH_MIN, "Life": LIFE_MIN}.get(p["policy_type"])
            if lo and float(p["coverage_amount"]) < lo:
                add("medium", "Low cover", f"{m['full_name']}: {p['policy_type']} cover Rs. {float(p['coverage_amount']):,.0f} looks low",
                    f"Policy {p['policy_number']} is below the usual minimum of Rs. {lo:,.0f} for {p['policy_type']} cover.", "Consider a top-up")
            if p["remaining_coverage"] is not None and float(p["coverage_amount"]) > 0 and p["remaining_coverage"] / float(p["coverage_amount"]) < 0.25:
                add("medium", "Low cover", f"{m['full_name']}: only Rs. {p['remaining_coverage']:,.0f} cover left on {p['policy_number']}",
                    "More than 75% of this policy's cover has already been used by approved claims.", "Plan a top-up or renewal")
        for p in mine:
            if p["policy_type"] == "Life" and not (p.get("nominee") or "").strip():
                add("medium", "Missing details", f"Nominee missing on {p['policy_number']} ({m['full_name']})", "Without a nominee the claim settlement can be delayed.", "Edit the policy and add a nominee")
            if p["policy_type"] == "Vehicle" and not (p.get("vehicle_number") or "").strip():
                add("medium", "Missing details", f"Vehicle number missing on {p['policy_number']}", "The registration number is needed to verify vehicle claims.", "Edit the policy and add it")
        for t in types:
            same = [p for p in mine if p["policy_type"] == t]
            if len(same) > 1:
                add("info", "Multiple policies", f"{m['full_name']} has {len(same)} active {t} policies",
                    "Check that you are not paying twice for the same risk. Multiple policies can be fine if the covers add up.", None)
    for p in pols:
        if p["status"] == "Expired":
            add("high", "Renewal", f"{p['policy_number']} ({p['member_name']}) has expired",
                f"Expired on {p['end_date']:%d %b %Y}. Claims cannot be made for incidents after this date.", "Renew now")
        elif p["days_to_expiry"] <= 30:
            add("high" if p["days_to_expiry"] <= 7 else "medium", "Renewal", f"{p['policy_number']} ({p['member_name']}) expires in {p['days_to_expiry']} days",
                f"Valid till {p['end_date']:%d %b %Y}.", "Renew before expiry")
        if p["verification_status"] != "Verified":
            add("medium", "Company", f"{p['company_name']} is {p['verification_status'].lower()}",
                f"Policy {p['policy_number']} is with a company ClaimGuard has not verified. Claims on it are reviewed more carefully.", "Confirm the company's registration")
    for s in prem:
        if s["status"] == "Overdue":
            add("high", "Premium", f"Premium overdue on {s['policy_number']} ({s['member_name']})",
                f"{s['overdue_count']} instalment(s) unpaid since {s['next_due']:%d %b %Y}. The policy may lapse.", "Pay the premium")
        elif s["status"] == "Due soon":
            add("medium", "Premium", f"Premium due soon on {s['policy_number']}", f"Next instalment due {s['next_due']:%d %b %Y}.", "Pay on time")
    st = query("""SELECT COUNT(*) AS n, COALESCE(SUM(cl.status='Approved'),0) AS approved, COALESCE(SUM(cl.status='Rejected'),0) AS rejected,
                         COALESCE(SUM(cl.status IN ('Pending','Under Review')),0) AS open_n,
                         COALESCE(SUM(CASE WHEN cl.status='Approved' THEN cl.claim_amount END),0) AS approved_amount
                  FROM policy_claims cl JOIN insurance_policies p ON p.id=cl.policy_id JOIN family_members m ON m.id=p.member_id
                  WHERE m.user_id=%s""", (user_id,), one=True)
    claims = {k: (float(v) if k == "approved_amount" else int(v)) for k, v in st.items()}
    if claims["n"] >= 3 and claims["rejected"] / claims["n"] >= 0.5:
        add("medium", "Claims", "Many of your claims were rejected", "Check that bills are clear and the incident date falls inside the policy period.", None)
    order = {"high": 0, "medium": 1, "info": 2}
    items.sort(key=lambda i: order[i["severity"]])
    score = max(0, 100 - 15 * sum(i["severity"] == "high" for i in items) - 6 * sum(i["severity"] == "medium" for i in items))
    return {"generated_on": today.isoformat(), "score": score,
            "summary": {"members": len(members), "policies": len(pols), "active": len(active),
                        "total_cover": sum(float(p["coverage_amount"]) for p in active),
                        "high": sum(i["severity"] == "high" for i in items), "medium": sum(i["severity"] == "medium" for i in items),
                        "info": sum(i["severity"] == "info" for i in items)},
            "claims": claims, "items": items,
            "note": "These are rule-based suggestions from the data you entered. Different insurance types are not compared with each other."}


@router.get("/family")
def family_insights(user=Depends(current_user)):
    return build_insights(user["id"])
