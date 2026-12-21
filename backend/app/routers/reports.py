"""Downloadable PDF reports. Customers get their own family/claims reports (never the fraud score);
staff get the claim review report and the system overview."""
import json
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from app.db import query
from app.pdfkit import Report, dt, money
from app.routers.payments import summary as premium_summary
from app.routers.policies import fetch_policies
from app.security import current_user, require_permission

router = APIRouter(prefix="/reports", tags=["reports"])


def pdf(data: bytes, name: str):
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


def family_report(user_id, owner_name):
    pols = fetch_policies(user_id)
    prem = {p["id"]: p for p in premium_summary({"id": user_id})}
    r = Report("Family Insurance Report", owner_name)
    members = query("SELECT full_name, relation FROM family_members WHERE user_id=%s ORDER BY id", (user_id,)) or []
    active = [p for p in pols if p["status"] == "Active"]
    r.h2("Summary")
    r.kv([("Family members", len(members)), ("Policies (active / total)", f"{len(active)} / {len(pols)}"),
          ("Total active cover", money(sum(float(p["coverage_amount"]) for p in active))),
          ("Premium per instalment (active)", money(sum(float(p["premium_amount"]) for p in active)))])
    r.h2("Policies")
    rows = [["Member", "Type", "Policy no.", "Company", "Valid till", "Cover", "Remaining", "Premium status"]]
    for p in pols:
        rows.append([p["member_name"], p["policy_type"], p["policy_number"], p["company_name"] + ("" if p["verification_status"] == "Verified" else f" ({p['verification_status']})"),
                     f"{dt(p['end_date'])} ({p['status']})", money(p["coverage_amount"]),
                     "n/a (Life)" if p["remaining_coverage"] is None else money(p["remaining_coverage"]),
                     prem.get(p["id"], {}).get("status", "-")])
    if len(rows) == 1:
        r.note("No policies added yet.")
    else:
        r.table(rows, [0.12, 0.08, 0.12, 0.2, 0.15, 0.11, 0.11, 0.11])
    soon = [p for p in active if p["days_to_expiry"] <= 60]
    if soon:
        r.h2("Renewals in the next 60 days")
        r.table([["Policy", "Member", "Expires", "Days left"]] + [[p["policy_number"], p["member_name"], dt(p["end_date"]), p["days_to_expiry"]] for p in soon], [0.3, 0.3, 0.25, 0.15])
    r.h2("Claims")
    cl = query("""SELECT cl.id, cl.claim_amount, cl.status, cl.incident_date, p.policy_number, m.full_name AS member_name
                  FROM policy_claims cl JOIN insurance_policies p ON p.id=cl.policy_id JOIN family_members m ON m.id=p.member_id
                  WHERE m.user_id=%s ORDER BY cl.id DESC""", (user_id,)) or []
    if cl:
        r.table([["Claim", "Policy", "Member", "Incident", "Amount", "Status"]] + [[f"#{c['id']}", c["policy_number"], c["member_name"], dt(c["incident_date"]), money(c["claim_amount"]), c["status"]] for c in cl], [0.1, 0.2, 0.22, 0.16, 0.16, 0.16])
    else:
        r.note("No claims filed.")
    r.note("This report is generated from the information entered in ClaimGuard and is for your records.")
    return r.build()


@router.get("/family.pdf")
def my_family_report(user=Depends(current_user)):
    return pdf(family_report(user["id"], user["full_name"]), "family-insurance-report.pdf")


@router.get("/family-insights.pdf")
def family_insights_report(user=Depends(current_user)):
    from app.routers.insights import build_insights
    d = build_insights(user["id"])
    r = Report("AI Family Insights", user["full_name"])
    sm = d["summary"]
    r.h2("Overview")
    r.kv([("Protection score", f"{d['score']} / 100"), ("Members / active policies", f"{sm['members']} / {sm['active']}"),
          ("Total active cover", money(sm["total_cover"])), ("Needs attention (high / medium)", f"{sm['high']} / {sm['medium']}")])
    for sev, title in (("high", "Needs attention now"), ("medium", "Worth a look"), ("info", "For your information")):
        rows = [i for i in d["items"] if i["severity"] == sev]
        if rows:
            r.h2(title)
            r.table([["Area", "Finding", "Why it matters", "Suggested step"]] + [[i["category"], i["title"], i["detail"], i["action"] or "-"] for i in rows], [0.12, 0.3, 0.38, 0.2])
    if not d["items"]:
        r.note("No gaps found. Your family cover looks complete based on the data entered.")
    c = d["claims"]
    r.h2("Claim history")
    r.kv([("Claims filed", c["n"]), ("Approved", c["approved"]), ("Rejected", c["rejected"]), ("Open", c["open_n"]),
          ("Approved amount", money(c["approved_amount"]))])
    r.note(d["note"])
    return pdf(r.build(), "family-ai-insights.pdf")


@router.get("/claims.pdf")
def my_claims_report(user=Depends(current_user)):
    r = Report("My Claims Report", user["full_name"], wide=True)
    cl = query("""SELECT cl.id, cl.claim_amount, cl.reason, cl.status, cl.incident_date, cl.created_at, cl.reviewer_note,
                         p.policy_number, p.policy_type, m.full_name AS member_name
                  FROM policy_claims cl JOIN insurance_policies p ON p.id=cl.policy_id JOIN family_members m ON m.id=p.member_id
                  WHERE m.user_id=%s ORDER BY cl.id DESC""", (user["id"],)) or []
    tot = {s: sum(float(c["claim_amount"]) for c in cl if c["status"] == s) for s in ("Pending", "Under Review", "Approved", "Rejected")}
    r.kv([("Claims filed", len(cl))] + [(f"{s} (amount)", f"{sum(1 for c in cl if c['status'] == s)} claims, {money(v)}") for s, v in tot.items()])
    if cl:
        r.table([["Claim", "Filed", "Member", "Policy", "Incident", "Amount", "Status", "Reason", "Reviewer note"]] +
                [[f"#{c['id']}", dt(c["created_at"]), c["member_name"], f"{c['policy_number']} ({c['policy_type']})", dt(c["incident_date"]),
                  money(c["claim_amount"]), c["status"], c["reason"], c["reviewer_note"] or "-"] for c in cl],
                [0.05, 0.08, 0.1, 0.14, 0.08, 0.09, 0.08, 0.2, 0.18])
    return pdf(r.build(), "my-claims-report.pdf")


@router.get("/claim/{claim_id}.pdf")
def claim_review_report(claim_id: int, staff=Depends(require_permission("claims:review"))):
    c = query("""SELECT cl.*, p.policy_number, p.policy_type, p.coverage_amount, p.start_date, p.end_date,
                        m.full_name AS member_name, u.full_name AS customer_name, u.email,
                        co.name AS company_name, co.verification_status, f.risk_score, f.risk_level, f.anomaly_flag, f.reasons,
                        rv.full_name AS reviewer
                 FROM policy_claims cl JOIN insurance_policies p ON p.id=cl.policy_id JOIN family_members m ON m.id=p.member_id
                 JOIN users u ON u.id=m.user_id JOIN insurance_companies co ON co.id=p.company_id
                 LEFT JOIN fraud_predictions f ON f.claim_id=cl.id LEFT JOIN users rv ON rv.id=cl.reviewed_by
                 WHERE cl.id=%s""", (claim_id,), one=True)
    if not c:
        raise HTTPException(404, "Claim not found")
    r = Report(f"Claim #{claim_id} Review Report", f"Prepared by {staff['full_name']}")
    r.h2("Claim")
    r.kv([("Customer", f"{c['customer_name']} ({c['email']})"), ("Claimant (member)", c["member_name"]),
          ("Policy", f"{c['policy_number']} · {c['policy_type']} · {c['company_name']} ({c['verification_status']})"),
          ("Policy period", f"{dt(c['start_date'])} to {dt(c['end_date'])}"), ("Sum insured", money(c["coverage_amount"])),
          ("Incident date", dt(c["incident_date"])), ("Claimed amount", money(c["claim_amount"])), ("Reason", c["reason"]),
          ("Status", c["status"]), ("Decision by", f"{c['reviewer']} on {dt(c['reviewed_at'])}" if c["reviewer"] else "Not decided yet"),
          ("Reviewer note", c["reviewer_note"] or "-")])
    r.h2("AI fraud risk analysis")
    reasons = c["reasons"]
    reasons = json.loads(reasons) if isinstance(reasons, str) else (reasons or [])
    r.kv([("Risk score", f"{c['risk_score']} / 100 ({c['risk_level']})" if c["risk_score"] is not None else "n/a"),
          ("Anomaly model", "Unusual pattern" if c["anomaly_flag"] else "Normal")])
    from app.routers import admin as adm
    full = query(adm.CLAIM_SELECT + adm.CLAIM_FROM + " WHERE cl.id=%s", (claim_id,), one=True)
    full = adm.tidy(full) if full else {}
    if full.get("factors"):
        r.table([["Risk check", "This claim", "Result", "Score effect"]] +
                [[x["label"], str(x["value"]), "RISK" if x["flagged"] else "OK",
                  "-" if x["points"] is None else f"{x['points']:+} pts"] for x in full["factors"]], [0.4, 0.28, 0.14, 0.18])
        extra = full.get("extra_reasons") or []
        if extra:
            r.table([["Other findings"]] + [[x] for x in extra], [1])
    else:
        r.table([["Reasons"]] + [[x] for x in reasons] if reasons else [["Reasons"], ["No specific risk factors found"]], [1])
    o = c.get("ocr_json")
    o = json.loads(o) if isinstance(o, str) else o
    if o:
        r.h2("Document check (OCR)")
        r.kv([("Engine", o.get("engine")), ("Total found", money(o["amount"]) if o.get("amount") else "not found"),
              ("Dates found", ", ".join(o.get("dates") or []) or "none"), ("Bill number", o.get("bill_no") or "not found"), ("Confidence", o.get("confidence"))])
    r.note("The AI score only supports the decision; the final decision belongs to the reviewer.")
    return pdf(r.build(), f"claim-{claim_id}-review.pdf")


@router.get("/overview.pdf")
def overview_report(staff=Depends(require_permission("reports:view"))):
    one = lambda sql: (query(sql, one=True) or {"n": 0})["n"]
    r = Report("System Overview Report", f"Prepared by {staff['full_name']}")
    r.h2("Totals")
    r.kv([("Customers", one("SELECT COUNT(*) n FROM users WHERE role='user'")), ("Staff accounts", one("SELECT COUNT(*) n FROM users WHERE role<>'user'")),
          ("Family members", one("SELECT COUNT(*) n FROM family_members")), ("Policies", one("SELECT COUNT(*) n FROM insurance_policies")),
          ("Active policies", one("SELECT COUNT(*) n FROM insurance_policies WHERE end_date>=CURDATE()")),
          ("Claims", one("SELECT COUNT(*) n FROM policy_claims")),
          ("Premiums recorded", money(one("SELECT COALESCE(SUM(amount),0) n FROM premium_payments")))])
    r.h2("Claims by status")
    r.table([["Status", "Claims", "Amount"]] + [[x["status"], x["n"], money(x["s"])] for x in query("SELECT status, COUNT(*) n, COALESCE(SUM(claim_amount),0) s FROM policy_claims GROUP BY status") or []], [0.4, 0.2, 0.4])
    r.h2("Fraud risk levels")
    r.table([["Level", "Claims", "Avg score"]] + [[x["risk_level"], x["n"], round(float(x["a"]))] for x in query("SELECT risk_level, COUNT(*) n, AVG(risk_score) a FROM fraud_predictions GROUP BY risk_level") or []], [0.4, 0.2, 0.4])
    r.h2("Policies by type")
    r.table([["Type", "Policies", "Total cover"]] + [[x["policy_type"], x["n"], money(x["s"])] for x in query("SELECT policy_type, COUNT(*) n, SUM(coverage_amount) s FROM insurance_policies GROUP BY policy_type") or []], [0.4, 0.2, 0.4])
    r.h2("Insurance companies")
    r.table([["Company", "Status", "Policies"]] + [[x["name"], x["verification_status"], x["n"]] for x in query("""SELECT c.name, c.verification_status, COUNT(p.id) n FROM insurance_companies c
                                                                       LEFT JOIN insurance_policies p ON p.company_id=c.id GROUP BY c.id ORDER BY c.name""") or []], [0.5, 0.3, 0.2])
    return pdf(r.build(), "system-overview-report.pdf")
