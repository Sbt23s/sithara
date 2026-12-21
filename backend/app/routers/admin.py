import json
import os
from datetime import date, datetime, timedelta
from typing import Literal, Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from app.audit import log_action
from app.validation import Email, Name, Relation, Text
from app.db import execute, query
from app.routers.claims import UPLOAD_DIR
from app import settings as cfg
from app.security import require_permission, staff_only

router = APIRouter(prefix="/admin", tags=["admin"])

CLAIM_STATUSES = ("Pending", "Under Review", "Approved", "Rejected")
OPEN_STATUSES = ("Pending", "Under Review")


def like(text):
    """Make a safe LIKE pattern (so user-typed % and _ are not wildcards)."""
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


# ---------------------------------------------------------------- basics
@router.get("/me")
def staff_me(user=Depends(staff_only)):
    """Who am I and what am I allowed to do? (admin or reviewer)"""
    return user


@router.get("/audit-logs", dependencies=[Depends(require_permission("audit:view"))])
def audit_logs(limit: int = 100):
    limit = max(1, min(limit, 500))
    return query("""SELECT a.id, a.action, a.target_type, a.target_id, a.details, a.created_at,
                           u.full_name AS actor_name, u.email AS actor_email
                    FROM audit_logs a LEFT JOIN users u ON u.id = a.actor_id
                    ORDER BY a.id DESC LIMIT %s""", (limit,)) or []


# ---------------------------------------------------------------- stats
@router.get("/stats", dependencies=[Depends(require_permission("reports:view"))])
def stats():
    def count(sql):
        return int((query(sql, one=True) or {"n": 0})["n"])

    by_status = {s: 0 for s in CLAIM_STATUSES}
    for r in query("SELECT status, COUNT(*) AS n FROM policy_claims GROUP BY status") or []:
        by_status[r["status"]] = int(r["n"])
    by_risk = {"Low": 0, "Medium": 0, "High": 0}
    for r in query("SELECT risk_level, COUNT(*) AS n FROM fraud_predictions GROUP BY risk_level") or []:
        by_risk[r["risk_level"]] = int(r["n"])

    today = (query("SELECT CURDATE() AS d", one=True) or {"d": date.today()})["d"]
    per_day = {r["d"]: int(r["n"]) for r in query(
        """SELECT DATE(created_at) AS d, COUNT(*) AS n FROM policy_claims
           WHERE created_at >= CURDATE() - INTERVAL 6 DAY GROUP BY DATE(created_at)""") or []}
    last7 = [{"date": today - timedelta(days=i), "count": per_day.get(today - timedelta(days=i), 0)}
             for i in range(6, -1, -1)]

    approved = (query("SELECT COALESCE(SUM(claim_amount),0) AS s FROM policy_claims WHERE status='Approved'", one=True) or {"s": 0})["s"]
    return {
        "customers": count("SELECT COUNT(*) AS n FROM users WHERE role='user'"),
        "staff": count("SELECT COUNT(*) AS n FROM users WHERE role IN ('reviewer','admin')"),
        "policies": count("SELECT COUNT(*) AS n FROM insurance_policies"),
        "claims": {
            "total": sum(by_status.values()),
            "by_status": by_status,
            "by_risk": by_risk,
            "pending_review": by_status["Pending"] + by_status["Under Review"],
            "open_high_risk": count("""SELECT COUNT(*) AS n FROM fraud_predictions f JOIN policy_claims cl ON cl.id=f.claim_id
                                       WHERE f.risk_level='High' AND cl.status IN ('Pending','Under Review')"""),
            "approved_amount": float(approved),
        },
        "companies": {
            "total": count("SELECT COUNT(*) AS n FROM insurance_companies"),
            "verified": count("SELECT COUNT(*) AS n FROM insurance_companies WHERE verification_status='Verified'"),
            "need_attention": count("SELECT COUNT(*) AS n FROM insurance_companies WHERE verification_status<>'Verified'"),
        },
        "claims_last_7_days": last7,
    }


# ---------------------------------------------------------------- companies
class CompanyIn(BaseModel):
    name: Text = Field(min_length=2, max_length=150)
    registration_no: Optional[str] = Field(None, max_length=60)
    website: Optional[str] = Field(None, max_length=200)

    @field_validator("website")
    @classmethod
    def website_must_be_url(cls, v):
        if v and not v.lower().startswith(("http://", "https://")):
            raise ValueError("Website must start with http:// or https://")
        return v


class VerifyIn(BaseModel):
    verification_status: Literal["Verified", "Verification Required", "Unverified"]
    notes: Optional[str] = Field(None, max_length=255)
    registration_no: Optional[str] = Field(None, max_length=60)
    website: Optional[str] = Field(None, max_length=200)


@router.get("/companies", dependencies=[Depends(require_permission("companies:manage"))])
def list_companies():
    rows = query("""SELECT c.id, c.name, c.registration_no, c.website, c.verification_status, c.notes,
                           (SELECT COUNT(*) FROM insurance_policies p WHERE p.company_id = c.id) AS policy_count,
                           lv.changed_at AS last_verified_at, u.full_name AS last_verified_by
                    FROM insurance_companies c
                    LEFT JOIN company_verification_history lv ON lv.id = (SELECT MAX(h.id) FROM company_verification_history h WHERE h.company_id = c.id)
                    LEFT JOIN users u ON u.id = lv.changed_by
                    ORDER BY c.name""") or []
    days = cfg.get("company_recheck_days")
    today = datetime.now()
    for r in rows:
        r["recheck_due"] = r["verification_status"] == "Verified" and (
            r["last_verified_at"] is None or (today - r["last_verified_at"]).days >= days)
    return rows


@router.get("/companies/{cid}/history", dependencies=[Depends(require_permission("companies:manage"))])
def company_history(cid: int):
    if not query("SELECT id FROM insurance_companies WHERE id=%s", (cid,), one=True):
        raise HTTPException(404, "Company not found")
    return query("""SELECT h.id, h.status, h.previous_status, h.registration_number, h.reason, h.changed_at, u.full_name AS changed_by
                    FROM company_verification_history h LEFT JOIN users u ON u.id = h.changed_by
                    WHERE h.company_id=%s ORDER BY h.id DESC""", (cid,)) or []


@router.post("/companies", status_code=201)
def add_company(d: CompanyIn, admin=Depends(require_permission("companies:manage"))):
    name = d.name.strip()
    if query("SELECT id FROM insurance_companies WHERE name=%s", (name,), one=True):
        raise HTTPException(409, "A company with this name already exists")
    cid = execute("INSERT INTO insurance_companies (name, registration_no, website) VALUES (%s,%s,%s)",
                  (name, d.registration_no or None, d.website or None))
    log_action(admin["id"], "company_created", "company", cid, name)
    return {"id": cid, "verification_status": "Verification Required"}


@router.patch("/companies/{cid}/verification")
def verify_company(cid: int, d: VerifyIn, admin=Depends(require_permission("companies:manage"))):
    company = query("SELECT * FROM insurance_companies WHERE id=%s", (cid,), one=True)
    if not company:
        raise HTTPException(404, "Company not found")
    reg_no = d.registration_no or company["registration_no"]
    website = d.website if d.website is not None else company["website"]
    if website and not website.lower().startswith(("http://", "https://")):
        raise HTTPException(400, "Website must start with http:// or https://")
    notes = (d.notes or "").strip()
    if d.verification_status == "Verified" and not reg_no:
        raise HTTPException(400, "Add the registration number before marking a company as Verified")
    if d.verification_status == "Unverified" and len(notes) < 5:
        raise HTTPException(400, "Give a reason (min 5 characters) when marking a company as Unverified")
    execute("""UPDATE insurance_companies SET verification_status=%s, notes=%s, registration_no=%s, website=%s
               WHERE id=%s""", (d.verification_status, notes or None, reg_no, website, cid))
    execute("""INSERT INTO company_verification_history (company_id, status, previous_status, registration_number, reason, changed_by)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            (cid, d.verification_status, company["verification_status"], reg_no, notes or None, admin["id"]))
    log_action(admin["id"], "company_verification_changed", "company", cid,
               f"{company['name']}: {company['verification_status']} -> {d.verification_status}")
    return {"ok": True, "verification_status": d.verification_status}


# ---------------------------------------------------------------- users
class UserUpdateIn(BaseModel):
    role: Optional[Literal["user", "reviewer", "admin"]] = None
    is_active: Optional[bool] = None


@router.get("/users", dependencies=[Depends(require_permission("users:manage"))])
def list_users(role: Optional[Literal["user", "reviewer", "admin"]] = None, active: Optional[bool] = None,
               q: Optional[str] = None, limit: int = 25, offset: int = 0):
    limit, offset = max(1, min(limit, 100)), max(0, offset)
    pattern = like(q.strip()) if q and q.strip() else None
    flag = None if active is None else int(active)
    where = """WHERE (%s IS NULL OR u.role=%s) AND (%s IS NULL OR u.is_active=%s)
                 AND (%s IS NULL OR u.full_name LIKE %s OR u.email LIKE %s)"""
    params = (role, role, flag, flag, pattern, pattern, pattern)
    total = (query("SELECT COUNT(*) AS n FROM users u " + where, params, one=True) or {"n": 0})["n"]
    items = query("""SELECT u.id, u.full_name, u.email, u.mobile, u.role, u.is_active, u.last_login, u.created_at,
                            (SELECT COUNT(*) FROM insurance_policies p JOIN family_members m ON m.id = p.member_id
                             WHERE m.user_id = u.id) AS policy_count,
                            (SELECT COUNT(*) FROM policy_claims cl JOIN insurance_policies p ON p.id = cl.policy_id
                             JOIN family_members m ON m.id = p.member_id WHERE m.user_id = u.id) AS claim_count
                     FROM users u """ + where + " ORDER BY u.id DESC LIMIT %s OFFSET %s",
                  params + (limit, offset)) or []
    for u in items:
        u["is_active"] = bool(u["is_active"])
    return {"total": int(total), "items": items}


@router.patch("/users/{uid}")
def update_user(uid: int, d: UserUpdateIn, admin=Depends(require_permission("users:manage"))):
    if d.role is None and d.is_active is None:
        raise HTTPException(400, "Nothing to change")
    target = query("SELECT id, full_name, role, is_active FROM users WHERE id=%s", (uid,), one=True)
    if not target:
        raise HTTPException(404, "User not found")
    new_role = d.role if d.role is not None else target["role"]
    new_active = d.is_active if d.is_active is not None else bool(target["is_active"])
    if uid == admin["id"] and (new_role != target["role"] or not new_active):
        raise HTTPException(400, "You cannot change your own role or disable your own account")
    execute("UPDATE users SET role=%s, is_active=%s WHERE id=%s", (new_role, int(new_active), uid))
    if new_role != target["role"]:
        log_action(admin["id"], "user_role_changed", "user", uid, f"{target['full_name']}: {target['role']} -> {new_role}")
    if new_active != bool(target["is_active"]):
        log_action(admin["id"], "user_enabled" if new_active else "user_disabled", "user", uid, target["full_name"])
    return {"ok": True, "role": new_role, "is_active": new_active}


# ---------------------------------------------------------------- claims review
CLAIM_SELECT = """SELECT cl.id, cl.claim_amount, cl.reason, cl.incident_date, cl.status, cl.reviewer_note,
        cl.created_at, cl.reviewed_at, (cl.document_path IS NOT NULL) AS has_document, cl.ocr_json,
        p.id AS policy_id, p.policy_number, p.policy_type, p.coverage_amount, p.start_date, p.end_date,
        m.full_name AS member_name, u.id AS customer_id, u.full_name AS customer_name, u.email AS customer_email,
        c.name AS company_name, c.verification_status AS company_status,
        f.risk_score, f.risk_level, f.anomaly_flag, f.reasons, f.model_version, f.contributions, f.features AS features_json, rv.full_name AS reviewed_by_name"""
CLAIM_FROM = """ FROM policy_claims cl
        JOIN insurance_policies p ON p.id = cl.policy_id
        JOIN family_members m ON m.id = p.member_id
        JOIN users u ON u.id = m.user_id
        JOIN insurance_companies c ON c.id = p.company_id
        LEFT JOIN fraud_predictions f ON f.claim_id = cl.id
        LEFT JOIN users rv ON rv.id = cl.reviewed_by"""
SORTS = {"risk": "f.risk_score IS NULL, f.risk_score DESC, cl.id DESC",
         "newest": "cl.id DESC",
         "amount": "cl.claim_amount DESC, cl.id DESC"}


def rebuild_features(row):
    try:
        from ml import predict as mp
        h = query("SELECT COUNT(*) AS n, MAX(incident_date) AS d FROM policy_claims WHERE policy_id=%s AND id<%s",
                  (row["policy_id"], row["id"]), one=True) or {"n": 0, "d": None}
        inc = row["incident_date"]; inc = inc.date() if isinstance(inc, datetime) else inc
        sd = row["start_date"]; sd = sd.date() if isinstance(sd, datetime) else sd
        return {"claim_ratio": min(float(row["claim_amount"]) / max(float(row["coverage_amount"]), 1), 1.0),
                "policy_age_days": max((inc - sd).days, 0), "prior_claims": int(h["n"]),
                "days_since_last": abs((inc - h["d"]).days) if h["d"] else 999,
                "company_unverified": 0 if row["company_status"] == "Verified" else 1,
                "type_code": mp.TYPE_CODE.get(row["policy_type"], 0), "duplicate": 0}
    except Exception:
        return None


def ensure_analysis(row):
    """Claims saved without an AI analysis (old/imported data) get one now and it is stored."""
    if row.get("risk_score") is not None:
        return
    feats = rebuild_features(row)
    if not feats:
        return
    try:
        from ml.predict import predict
        res = predict(feats, {k: cfg.get(k) for k in ("risk_low_max", "risk_medium_max", "anomaly_bonus", "score_scale")})
        if res.get("model_version") == "rules":      # ML model could not load: show it, but do not store a rough score
            row.update(risk_score=res["score"], risk_level=res["level"], anomaly_flag=0, reasons=json.dumps(res["reasons"]),
                       model_version="rules", contributions="[]", features_json=json.dumps(res["features"]))
            row["analysis_note"] = "ML model unavailable right now: simple rule-based estimate shown (not saved)."
            return
        execute("""INSERT IGNORE INTO fraud_predictions (claim_id, risk_score, risk_level, anomaly_flag, reasons, features, model_version, contributions)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                (row["id"], res["score"], res["level"], res["anomaly"], json.dumps(res["reasons"]), json.dumps(res["features"]),
                 res.get("model_version"), json.dumps(res.get("contributions") or [])))
        row.update(risk_score=res["score"], risk_level=res["level"], anomaly_flag=res["anomaly"], reasons=json.dumps(res["reasons"]),
                   model_version=res.get("model_version"), contributions=json.dumps(res.get("contributions") or []),
                   features_json=json.dumps(res["features"]))
        row["analysis_note"] = "Analysis was generated when this claim was opened (it had none stored)."
    except Exception:
        pass


def build_factors(row):
    """Plain-language checklist of every risk factor with its value, status and score points."""
    fj = row.pop("features_json", None)
    feats = json.loads(fj) if isinstance(fj, str) else fj
    if row.get("risk_score") is None:
        return [], row["reasons"]
    from ml import predict as mp
    if not feats:   # older claim saved before features were stored: rebuild from the claim's own data
        feats = rebuild_features(row)
        if not feats:
            return [], row["reasons"]
    contrib = row["contributions"]
    if not contrib:
        try:
            model = mp.load_model()
            if model:
                contrib = mp.contributions(model, feats, cfg.get("score_scale"))
                row["contributions"] = contrib
        except Exception:
            contrib = []
    pts = {c["feature"]: c["points"] for c in contrib}
    ratio = float(feats.get("claim_ratio", 0)); age = int(feats.get("policy_age_days", 0))
    prior = int(feats.get("prior_claims", 0)); gap = float(feats.get("days_since_last", 999))
    rows = [
        ("claim_ratio", "Claim amount vs available coverage", f"{round(ratio * 100)}% of coverage", ratio > 0.7,
         "A large claim compared with the remaining cover is a common fraud pattern.", "Claim is a normal share of the cover."),
        ("policy_age_days", "Policy age at incident", f"{age} days after policy start", age < 60,
         "Claims soon after buying a policy are risky (policy may have been bought only to claim).", "Policy was active long enough."),
        ("prior_claims", "Previous claims on this policy", f"{prior} earlier claim(s)", prior >= 3,
         "Many earlier claims on the same policy raise the risk.", "No unusual number of earlier claims."),
        ("days_since_last", "Time since last claim", "no earlier claim" if gap >= 999 else f"{int(gap)} days", gap < 30,
         "Another claim was filed very recently.", "No claim filed in the last 30 days."),
        ("company_unverified", "Insurance company verification", "Not verified" if feats.get("company_unverified") else "Verified",
         bool(feats.get("company_unverified")), "The insurer is not fully verified by the admin.", "Insurer is verified."),
        ("duplicate", "Same amount claimed recently", "Yes" if feats.get("duplicate") else "No", bool(feats.get("duplicate")),
         "Same policy and amount was claimed recently - possible duplicate.", "No similar recent claim."),
    ]
    factors = [{"feature": k, "label": l, "value": v, "flagged": bool(fl), "detail": (bad if fl else ok),
                "points": pts.get(k)} for k, l, v, fl, bad, ok in rows]
    standard = set(mp.explain(feats))
    extra = [r for r in row["reasons"] if r not in standard]
    return factors, extra


def tidy(row):
    ensure_analysis(row)
    reasons = row.get("reasons")
    row["reasons"] = json.loads(reasons) if isinstance(reasons, str) else (reasons or [])
    ct = row.get("contributions")
    row["contributions"] = json.loads(ct) if isinstance(ct, str) else (ct or [])
    row["factors"], row["extra_reasons"] = build_factors(row)
    o = row.pop("ocr_json", None)
    row["ocr"] = json.loads(o) if isinstance(o, str) else o
    row["has_document"] = bool(row["has_document"])
    row["anomaly_flag"] = bool(row["anomaly_flag"]) if row.get("anomaly_flag") is not None else None
    return row


class DecisionIn(BaseModel):
    status: Literal["Approved", "Rejected", "Under Review"]
    reviewer_note: Optional[str] = Field(None, max_length=500)
    fraud_label: Optional[bool] = None   # on Rejected: True = confirmed/suspected fraud, False = rejected for another reason


@router.get("/claims", dependencies=[Depends(require_permission("claims:review"))])
def list_claims(status: Optional[Literal["Pending", "Under Review", "Approved", "Rejected"]] = None,
                risk_level: Optional[Literal["Low", "Medium", "High"]] = None,
                policy_type: Optional[Literal["Life", "Health", "Vehicle", "Property"]] = None,
                q: Optional[str] = None, sort: Literal["risk", "newest", "amount"] = "risk",
                limit: int = 25, offset: int = 0):
    limit, offset = max(1, min(limit, 100)), max(0, offset)
    pattern = like(q.strip()) if q and q.strip() else None
    where = """ WHERE (%s IS NULL OR cl.status=%s) AND (%s IS NULL OR f.risk_level=%s)
                 AND (%s IS NULL OR p.policy_type=%s)
                 AND (%s IS NULL OR u.full_name LIKE %s OR u.email LIKE %s OR m.full_name LIKE %s OR p.policy_number LIKE %s)"""
    params = (status, status, risk_level, risk_level, policy_type, policy_type,
              pattern, pattern, pattern, pattern, pattern)
    total = (query("SELECT COUNT(*) AS n" + CLAIM_FROM + where, params, one=True) or {"n": 0})["n"]
    rows = query(CLAIM_SELECT + CLAIM_FROM + where + " ORDER BY " + SORTS[sort] + " LIMIT %s OFFSET %s",
                 params + (limit, offset)) or []
    return {"total": int(total), "items": [tidy(r) for r in rows]}


@router.get("/claims/{claim_id}")
def claim_detail(claim_id: int, admin=Depends(require_permission("claims:review"))):
    row = query(CLAIM_SELECT + CLAIM_FROM + " WHERE cl.id=%s", (claim_id,), one=True)
    if not row:
        raise HTTPException(404, "Claim not found")
    history = query("""SELECT id, claim_amount, status, incident_date, created_at FROM policy_claims
                       WHERE policy_id=%s AND id<>%s ORDER BY id DESC""", (row["policy_id"], claim_id)) or []
    approved = float((query("""SELECT COALESCE(SUM(claim_amount),0) AS s FROM policy_claims
                               WHERE policy_id=%s AND status='Approved'""", (row["policy_id"],), one=True) or {"s": 0})["s"])
    detail = tidy(row)
    detail["approved_so_far"] = approved
    detail["remaining_coverage"] = None if row["policy_type"] == "Life" else float(row["coverage_amount"]) - approved
    detail["policy_claims_history"] = history
    return detail


@router.get("/claims/{claim_id}/document", dependencies=[Depends(require_permission("claims:review"))])
def claim_document(claim_id: int):
    row = query("SELECT document_path FROM policy_claims WHERE id=%s", (claim_id,), one=True)
    if not row or not row["document_path"]:
        raise HTTPException(404, "Document not found")
    path = os.path.join(UPLOAD_DIR, row["document_path"])
    if not os.path.isfile(path):
        raise HTTPException(404, "File missing on server")
    return FileResponse(path, filename=f"claim-{claim_id}{os.path.splitext(path)[1]}")


@router.patch("/claims/{claim_id}/decision")
def decide_claim(claim_id: int, d: DecisionIn, admin=Depends(require_permission("claims:review"))):
    row = query(CLAIM_SELECT + CLAIM_FROM + " WHERE cl.id=%s", (claim_id,), one=True)
    if not row:
        raise HTTPException(404, "Claim not found")
    if row["customer_id"] == admin["id"]:
        raise HTTPException(403, "You cannot review your own claim")
    if row["status"] in ("Approved", "Rejected"):
        raise HTTPException(409, "This claim has already been decided")
    note = (d.reviewer_note or "").strip()
    if d.status == "Rejected" and len(note) < 5:
        raise HTTPException(400, "A reason (min 5 characters) is required to reject a claim")
    if d.status == "Approved":
        if row["risk_level"] == "High" and len(note) < cfg.get("high_risk_note_len"):
            raise HTTPException(400, f"High-risk claims need a reviewer note (min {cfg.get('high_risk_note_len')} characters) before approval")
        approved = float((query("""SELECT COALESCE(SUM(claim_amount),0) AS s FROM policy_claims
                                   WHERE policy_id=%s AND status='Approved'""", (row["policy_id"],), one=True) or {"s": 0})["s"])
        room = float(row["coverage_amount"]) if row["policy_type"] == "Life" else float(row["coverage_amount"]) - approved
        if float(row["claim_amount"]) > room:
            raise HTTPException(400, f"Approving this would exceed the policy coverage (Rs. {max(room, 0):,.0f} left)")
    # ground-truth label for the ML model: approved = genuine; rejected = fraud only if the reviewer says so
    label = 0 if d.status == "Approved" else (None if d.status == "Under Review" else (None if d.fraud_label is None else int(d.fraud_label)))
    if d.status == "Rejected" and d.fraud_label is None:
        raise HTTPException(400, "When rejecting, say whether the claim is fraud or rejected for another reason")
    execute("""UPDATE policy_claims SET status=%s, reviewer_note=%s, reviewed_by=%s, reviewed_at=NOW(), fraud_label=%s
               WHERE id=%s""", (d.status, note or None, admin["id"], label, claim_id))
    message = f"Claim #{claim_id} is now {d.status}."
    if note and d.status != "Under Review":
        message += f" Note: {note[:180]}"
    execute("INSERT INTO notifications (user_id, title, message) VALUES (%s,%s,%s)",
            (row["customer_id"], "Claim status update", message))
    log_action(admin["id"], "claim_" + d.status.lower().replace(" ", "_"), "claim", claim_id,
               f"{row['status']} -> {d.status}; risk={row['risk_level']}")
    if label is not None:
        try:
            from app.routers.mladmin import auto_train_in_background
            auto_train_in_background()
        except Exception:      # learning must never block a decision
            pass
    return {"ok": True, "status": d.status}



# ---------------------------------------------------------------- runtime settings (admin)
class SettingsIn(BaseModel):
    values: dict


@router.get("/settings")
def get_settings(admin=Depends(require_permission("settings:manage"))):
    return cfg.public_view()


@router.put("/settings")
def put_settings(d: SettingsIn, admin=Depends(require_permission("settings:manage"))):
    changed, errors = cfg.save(d.values, admin["id"])
    if errors:
        raise HTTPException(422, {"message": "Some values are invalid", "errors": errors})
    if changed:
        log_action(admin["id"], "settings_changed", "settings", None, ", ".join(k for k in changed if k != "smtp_password") + (" (smtp password)" if "smtp_password" in changed else ""))
    return {"changed": changed, "settings": cfg.public_view()}


@router.post("/run-reminders")
def run_reminders_now(admin=Depends(require_permission("settings:manage"))):
    from app.reminders import run_reminders
    n = run_reminders()
    log_action(admin["id"], "reminders_run", "settings", None, f"{n} new")
    return {"created": n}


@router.get("/outbox")
def outbox(limit: int = 50, admin=Depends(require_permission("settings:manage"))):
    limit = max(1, min(limit, 200))
    return query("SELECT id, to_email, subject, body, status, error, created_at FROM email_outbox ORDER BY id DESC LIMIT %s", (limit,)) or []


class TestMailIn(BaseModel):
    to_email: Email


@router.post("/settings/test-email")
def test_email(d: TestMailIn, admin=Depends(require_permission("settings:manage"))):
    from app.mailer import send_email
    if "@" not in d.to_email:
        raise HTTPException(400, "Enter a valid email address")
    status = send_email(d.to_email, "ClaimGuard test email", "If you can read this, your email settings work.")
    last = query("SELECT error FROM email_outbox ORDER BY id DESC LIMIT 1", one=True)
    return {"status": status, "error": last["error"] if last else None}


# ---------------------------------------------------------------- families & policies (admin oversight)
@router.get("/families")
def families(q: Optional[str] = None, limit: int = 25, offset: int = 0, admin=Depends(require_permission("data:manage"))):
    limit, offset = max(1, min(limit, 100)), max(0, offset)
    pat = like(q.strip()) if q and q.strip() else None
    where = " WHERE u.role='user' AND (%s IS NULL OR u.full_name LIKE %s OR u.email LIKE %s OR u.mobile LIKE %s)"
    params = (pat, pat, pat, pat)
    total = query("SELECT COUNT(*) n FROM users u" + where, params, one=True)["n"]
    rows = query("""SELECT u.id, u.full_name, u.email, u.mobile, u.is_active, u.email_verified, u.created_at,
                           (SELECT COUNT(*) FROM family_members m WHERE m.user_id=u.id) AS members,
                           (SELECT COUNT(*) FROM insurance_policies p JOIN family_members m ON m.id=p.member_id WHERE m.user_id=u.id) AS policies,
                           (SELECT COALESCE(SUM(p.coverage_amount),0) FROM insurance_policies p JOIN family_members m ON m.id=p.member_id
                             WHERE m.user_id=u.id AND p.end_date>=CURDATE()) AS active_cover,
                           (SELECT COUNT(*) FROM policy_claims c JOIN insurance_policies p ON p.id=c.policy_id JOIN family_members m ON m.id=p.member_id
                             WHERE m.user_id=u.id) AS claims
                    FROM users u""" + where + " ORDER BY u.id DESC LIMIT %s OFFSET %s", params + (limit, offset)) or []
    return {"total": int(total), "items": rows}


@router.get("/families/{user_id}")
def family_detail(user_id: int, admin=Depends(require_permission("data:manage"))):
    from app.routers.policies import fetch_policies
    from app.routers.payments import summary as premium_summary
    u = query("SELECT id, full_name, email, mobile, is_active, email_verified, created_at, last_login FROM users WHERE id=%s AND role='user'", (user_id,), one=True)
    if not u:
        raise HTTPException(404, "Customer not found")
    members = query("SELECT id, full_name, relation, date_of_birth FROM family_members WHERE user_id=%s ORDER BY id", (user_id,)) or []
    prem = {p["id"]: p["status"] for p in premium_summary({"id": user_id})}
    pols = fetch_policies(user_id)
    for p in pols:
        p["premium_status"] = prem.get(p["id"])
    claims = query("""SELECT c.id, c.claim_amount, c.status, c.incident_date, p.policy_number, m.full_name AS member_name, f.risk_level, f.risk_score
                      FROM policy_claims c JOIN insurance_policies p ON p.id=c.policy_id JOIN family_members m ON m.id=p.member_id
                      LEFT JOIN fraud_predictions f ON f.claim_id=c.id WHERE m.user_id=%s ORDER BY c.id DESC""", (user_id,)) or []
    return {"user": u, "members": members, "policies": pols, "claims": claims}


@router.get("/families/{user_id}/report.pdf")
def family_report_pdf(user_id: int, admin=Depends(require_permission("data:manage"))):
    from fastapi.responses import Response
    from app.routers.reports import family_report
    u = query("SELECT full_name FROM users WHERE id=%s AND role='user'", (user_id,), one=True)
    if not u:
        raise HTTPException(404, "Customer not found")
    return Response(family_report(user_id, u["full_name"]), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="family-{user_id}-report.pdf"'})


class MemberAdminIn(BaseModel):
    full_name: Name
    relation: Relation


@router.patch("/members/{member_id}")
def admin_edit_member(member_id: int, d: MemberAdminIn, admin=Depends(require_permission("data:manage"))):
    m = query("SELECT id, relation, user_id FROM family_members WHERE id=%s", (member_id,), one=True)
    if not m:
        raise HTTPException(404, "Member not found")
    if m["relation"] == "Self":
        raise HTTPException(400, "The account holder (Self) is edited by the customer in My Profile")
    execute("UPDATE family_members SET full_name=%s, relation=%s WHERE id=%s", (d.full_name.strip(), d.relation.strip(), member_id))
    log_action(admin["id"], "member_edited_by_admin", "family_member", member_id)
    return {"ok": True}


@router.delete("/members/{member_id}")
def admin_delete_member(member_id: int, admin=Depends(require_permission("data:manage"))):
    m = query("SELECT id, relation FROM family_members WHERE id=%s", (member_id,), one=True)
    if not m:
        raise HTTPException(404, "Member not found")
    if m["relation"] == "Self":
        raise HTTPException(400, "The account holder cannot be deleted")
    execute("DELETE FROM family_members WHERE id=%s", (member_id,))
    log_action(admin["id"], "member_deleted_by_admin", "family_member", member_id)
    return {"ok": True}


@router.get("/policies")
def all_policies(q: Optional[str] = None, policy_type: Optional[Literal["Life", "Health", "Vehicle", "Property"]] = None,
                 status: Optional[Literal["Active", "Expired"]] = None, company_id: Optional[int] = None,
                 limit: int = 25, offset: int = 0, admin=Depends(require_permission("data:manage"))):
    limit, offset = max(1, min(limit, 100)), max(0, offset)
    pat = like(q.strip()) if q and q.strip() else None
    where = """ WHERE (%s IS NULL OR p.policy_number LIKE %s OR u.full_name LIKE %s OR u.email LIKE %s OR m.full_name LIKE %s)
                AND (%s IS NULL OR p.policy_type=%s) AND (%s IS NULL OR p.company_id=%s)
                AND (%s IS NULL OR (%s='Active' AND p.end_date>=CURDATE()) OR (%s='Expired' AND p.end_date<CURDATE()))"""
    params = (pat, pat, pat, pat, pat, policy_type, policy_type, company_id, company_id, status, status, status)
    frm = """ FROM insurance_policies p JOIN family_members m ON m.id=p.member_id JOIN users u ON u.id=m.user_id
              JOIN insurance_companies c ON c.id=p.company_id"""
    total = query("SELECT COUNT(*) n" + frm + where, params, one=True)["n"]
    rows = query("""SELECT p.id, p.policy_number, p.policy_type, p.start_date, p.end_date, p.premium_amount, p.coverage_amount,
                           p.premium_frequency, m.full_name AS member_name, u.id AS customer_id, u.full_name AS customer_name,
                           c.name AS company_name, c.verification_status,
                           (p.end_date>=CURDATE()) AS is_active,
                           (SELECT COUNT(*) FROM policy_claims x WHERE x.policy_id=p.id) AS claims""" + frm + where +
                 " ORDER BY p.end_date LIMIT %s OFFSET %s", params + (limit, offset)) or []
    for r in rows:
        r["is_active"] = bool(r["is_active"])
    return {"total": int(total), "items": rows}


@router.delete("/policies/{policy_id}")
def admin_delete_policy(policy_id: int, admin=Depends(require_permission("data:manage"))):
    p = query("SELECT id, policy_number FROM insurance_policies WHERE id=%s", (policy_id,), one=True)
    if not p:
        raise HTTPException(404, "Policy not found")
    execute("DELETE FROM insurance_policies WHERE id=%s", (policy_id,))
    log_action(admin["id"], "policy_deleted_by_admin", "policy", policy_id, p["policy_number"])
    return {"ok": True}


# ---------------------------------------------------------------- login page hero image (admin)
HERO_TYPES = {".png": b"\x89PNG", ".jpg": b"\xff\xd8", ".jpeg": b"\xff\xd8", ".webp": b"RIFF"}


def _remove_hero_file():
    from app.routers.public import BRAND_DIR, hero_row
    row = hero_row()
    if row:
        try:
            os.remove(os.path.join(BRAND_DIR, row["setting_value"]))
        except OSError:
            pass


@router.post("/branding/hero")
async def upload_hero(image: UploadFile = File(...), admin=Depends(require_permission("settings:manage"))):
    import io, uuid
    from PIL import Image
    from app.routers.public import BRAND_DIR
    from app.imaging import to_jpg
    data = await image.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(400, "Image is larger than 15 MB")
    try:
        width, height = Image.open(io.BytesIO(data)).size
    except Exception:
        raise HTTPException(400, "This file is not a valid image")
    if width < 600 or height < 400:
        raise HTTPException(400, f"Image is too small ({width}x{height}). Use at least 1200x800; 3840x2160 (4K) is ideal.")
    data, ext = to_jpg(data, max_side=4096, quality=92), ".jpg"
    os.makedirs(BRAND_DIR, exist_ok=True)
    name = f"hero-{uuid.uuid4().hex}{ext}"
    with open(os.path.join(BRAND_DIR, name), "wb") as fh:
        fh.write(data)
    _remove_hero_file()
    execute("""INSERT INTO app_settings (setting_key, setting_value, updated_by) VALUES ('login_hero_file',%s,%s)
               ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value), updated_by=VALUES(updated_by)""", (name, admin["id"]))
    log_action(admin["id"], "branding_hero_changed", "settings", None, f"{width}x{height}")
    return {"width": width, "height": height, "four_k": width >= 3840}


@router.delete("/branding/hero")
def reset_hero(admin=Depends(require_permission("settings:manage"))):
    _remove_hero_file()
    execute("DELETE FROM app_settings WHERE setting_key='login_hero_file'")
    log_action(admin["id"], "branding_hero_reset", "settings", None, None)
    return {"ok": True}
