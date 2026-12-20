"""Universal Application Data Adapter + Real-time RBAC-enforced ClaimGuard MySQL Introspector."""
import json
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Set, Tuple
from app.db import query
from app import settings as app_cfg
from app.routers.payments import summary as premium_summary
from app.routers.policies import fetch_policies
from .config_store import DEFAULT_DATA_MODULES, get_setting
from .language import expand_query_for_search


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(v) for v in obj]
    return obj


class BaseAppAdapter:
    """Generic adapter contract enabling the chatbot to work across any application domain."""

    def collect_role_snapshot(self, user: Dict[str, Any], caps: Set[str]) -> Dict[str, Any]:
        raise NotImplementedError

    def collect_targeted_records(self, query_text: str, user: Dict[str, Any], caps: Set[str]) -> Dict[str, Any]:
        raise NotImplementedError

    def get_navigation(self, user: Dict[str, Any]) -> List[Dict[str, str]]:
        raise NotImplementedError


class ClaimGuardAdapter(BaseAppAdapter):
    """Real-time, strictly permission-scoped MySQL data provider for ClaimGuard."""

    def get_navigation(self, user: Dict[str, Any]) -> List[Dict[str, str]]:
        role = user.get("role", "user")
        perms = set(user.get("permissions") or [])
        items = []
        if role == "user":
            items.extend([
                {"label": "Dashboard", "path": "/dashboard", "desc": "Coverage, renewals & claims overview"},
                {"label": "Family Members", "path": "/family", "desc": "Add or edit insured family members"},
                {"label": "My Policies", "path": "/policies", "desc": "Manage Life, Health, Vehicle & Property policies"},
                {"label": "Premium Payments", "path": "/payments", "desc": "Track due dates and record premium payments"},
                {"label": "My Claims", "path": "/claims", "desc": "Submit claims with live bill OCR & track status"},
            ])
        if role in ("reviewer", "admin") and "reports:view" in perms:
            items.append({"label": "Overview", "path": "/admin", "desc": "Platform statistics & 7-day claims chart"})
        if role in ("reviewer", "admin") and "claims:review" in perms:
            items.append({"label": "Claims Review", "path": "/admin/claims", "desc": "Review claims, AI fraud risk & OCR"})
        if role == "admin":
            if "data:manage" in perms:
                items.append({"label": "Families", "path": "/admin/families", "desc": "Customer families & reports"})
                items.append({"label": "All Policies", "path": "/admin/policies", "desc": "All policies across customers"})
            if "companies:manage" in perms:
                items.append({"label": "Companies", "path": "/admin/companies", "desc": "Verify insurance companies"})
            if "users:manage" in perms:
                items.append({"label": "Users & Roles", "path": "/admin/users", "desc": "Manage users, roles & active state"})
            if "settings:manage" in perms:
                items.append({"label": "ML Model", "path": "/admin/ml", "desc": "Fraud ML model versions & training"})
                items.append({"label": "System Settings", "path": "/admin/settings", "desc": "Risk thresholds, OCR, reminders & email"})
                items.append({"label": "AI Chatbot Config", "path": "/admin/chatbot", "desc": "AI providers, API keys, voice & analytics"})
                items.append({"label": "Knowledge Base", "path": "/admin/knowledge", "desc": "Upload documents, FAQs & test RAG"})
            if "audit:view" in perms:
                items.append({"label": "Audit Log", "path": "/admin/audit", "desc": "Security & admin audit trail"})
        items.extend([
            {"label": "AI Assistant", "path": "/assistant", "desc": "Full-screen bilingual voice & text assistant"},
            {"label": "Notifications", "path": "/notifications", "desc": "Alerts & reminders"},
            {"label": "My Profile", "path": "/profile", "desc": "Account details & password"},
        ])
        return items

    def collect_role_snapshot(self, user: Dict[str, Any], caps: Set[str]) -> Dict[str, Any]:
        snap: Dict[str, Any] = {
            "current_user": {
                "id": user["id"],
                "full_name": user["full_name"],
                "email": user["email"],
                "role": user["role"],
                "email_verified": bool(user.get("email_verified")),
                "permissions": sorted(user.get("permissions") or []),
            },
            "accessible_pages": self.get_navigation(user),
            "modules": {},
        }

        # Customer-scoped personal data
        if "own_family" in caps:
            members = query(
                """SELECT m.id, m.full_name, m.relation, m.date_of_birth, COUNT(p.id) AS policy_count
                   FROM family_members m
                   LEFT JOIN insurance_policies p ON p.member_id = m.id
                   WHERE m.user_id=%s GROUP BY m.id ORDER BY m.id""",
                (user["id"],),
            ) or []
            snap["modules"]["own_family"] = {"count": len(members), "members": members}

        if "own_policies" in caps:
            pols = fetch_policies(user["id"])
            active = [p for p in pols if p["status"] == "Active"]
            snap["modules"]["own_policies"] = {
                "total": len(pols),
                "active": len(active),
                "expired": len(pols) - len(active),
                "total_active_coverage": sum(float(p["coverage_amount"]) for p in active),
                "non_life_remaining_coverage": sum(float(p["remaining_coverage"]) for p in active if p["remaining_coverage"] is not None),
                "expiring_within_60_days": [
                    {"policy_number": p["policy_number"], "policy_type": p["policy_type"], "member_name": p["member_name"], "days_to_expiry": p["days_to_expiry"], "end_date": p["end_date"]}
                    for p in active if p["days_to_expiry"] <= 60
                ],
                "items": [
                    {
                        "id": p["id"],
                        "policy_number": p["policy_number"],
                        "policy_type": p["policy_type"],
                        "member_name": p["member_name"],
                        "company_name": p["company_name"],
                        "verification_status": p["verification_status"],
                        "status": p["status"],
                        "days_to_expiry": p["days_to_expiry"],
                        "premium_amount": float(p["premium_amount"]),
                        "premium_frequency": p["premium_frequency"],
                        "coverage_amount": float(p["coverage_amount"]),
                        "remaining_coverage": p["remaining_coverage"],
                    }
                    for p in pols
                ],
            }

        if "own_payments" in caps:
            prem = premium_summary(user)
            snap["modules"]["own_payments"] = {
                "overdue_count": sum(1 for x in prem if x["status"] == "Overdue"),
                "due_soon_count": sum(1 for x in prem if x["status"] == "Due soon"),
                "paid_total": sum(float(x["paid_total"]) for x in prem),
                "policies": [
                    {
                        "policy_number": x["policy_number"],
                        "policy_type": x["policy_type"],
                        "status": x["status"],
                        "next_due": x["next_due"],
                        "days_to_due": x["days_to_due"],
                        "overdue_count": x["overdue_count"],
                        "paid_total": float(x["paid_total"]),
                        "installments_paid": x["installments_paid"],
                        "installments_total": x["installments_total"],
                    }
                    for x in prem
                ],
            }

        if "own_claims" in caps:
            # STRICT SECURITY: NEVER select fraud_predictions columns for customers
            my_claims = query(
                """SELECT cl.id, cl.claim_amount, cl.reason, cl.incident_date, cl.status, cl.reviewer_note, cl.created_at,
                          p.policy_number, p.policy_type, m.full_name AS member_name
                   FROM policy_claims cl
                   JOIN insurance_policies p ON p.id = cl.policy_id
                   JOIN family_members m ON m.id = p.member_id
                   WHERE m.user_id=%s ORDER BY cl.id DESC""",
                (user["id"],),
            ) or []
            by_st = {"Pending": 0, "Under Review": 0, "Approved": 0, "Rejected": 0}
            for c in my_claims:
                by_st[c["status"]] = by_st.get(c["status"], 0) + 1
            snap["modules"]["own_claims"] = {
                "total": len(my_claims),
                "by_status": by_st,
                "approved_amount": sum(float(c["claim_amount"]) for c in my_claims if c["status"] == "Approved"),
                "recent": my_claims[:15],
            }

        if "own_notifications" in caps:
            unread = int((query("SELECT COUNT(*) AS n FROM notifications WHERE user_id=%s AND is_read=0", (user["id"],), one=True) or {"n": 0})["n"])
            recent_notifs = query(
                "SELECT id, title, message, is_read, created_at FROM notifications WHERE user_id=%s ORDER BY id DESC LIMIT 5",
                (user["id"],),
            ) or []
            snap["modules"]["own_notifications"] = {"unread_count": unread, "recent": recent_notifs}

        if "companies_directory" in caps:
            companies = query(
                "SELECT id, name, verification_status, website FROM insurance_companies ORDER BY name"
            ) or []
            snap["modules"]["companies_directory"] = {
                "total": len(companies),
                "verified": sum(1 for c in companies if c["verification_status"] == "Verified"),
                "verification_required": sum(1 for c in companies if c["verification_status"] == "Verification Required"),
                "unverified": sum(1 for c in companies if c["verification_status"] == "Unverified"),
                "items": companies,
            }

        # Staff / Reviewer platform stats (NO user directory, NO audit logs)
        if "platform_stats" in caps:
            by_status = {"Pending": 0, "Under Review": 0, "Approved": 0, "Rejected": 0}
            for r in query("SELECT status, COUNT(*) AS n FROM policy_claims GROUP BY status") or []:
                by_status[r["status"]] = int(r["n"])
            by_risk = {"Low": 0, "Medium": 0, "High": 0}
            for r in query("SELECT risk_level, COUNT(*) AS n FROM fraud_predictions GROUP BY risk_level") or []:
                by_risk[r["risk_level"]] = int(r["n"])
            open_high = int((query(
                "SELECT COUNT(*) AS n FROM fraud_predictions f JOIN policy_claims cl ON cl.id=f.claim_id WHERE f.risk_level='High' AND cl.status IN ('Pending','Under Review')",
                one=True,
            ) or {"n": 0})["n"])
            approved_amt = float((query("SELECT COALESCE(SUM(claim_amount),0) AS s FROM policy_claims WHERE status='Approved'", one=True) or {"s": 0})["s"])
            pending_amt = float((query("SELECT COALESCE(SUM(claim_amount),0) AS s FROM policy_claims WHERE status IN ('Pending','Under Review')", one=True) or {"s": 0})["s"])
            total_pols = int((query("SELECT COUNT(*) AS n FROM insurance_policies", one=True) or {"n": 0})["n"])
            active_pols = int((query("SELECT COUNT(*) AS n FROM insurance_policies WHERE end_date >= CURDATE()", one=True) or {"n": 0})["n"])
            snap["modules"]["platform_stats"] = {
                "total_policies": total_pols,
                "active_policies": active_pols,
                "expired_policies": total_pols - active_pols,
                "claims_total": sum(by_status.values()),
                "claims_by_status": by_status,
                "claims_pending_review": by_status["Pending"] + by_status["Under Review"],
                "claims_by_risk": by_risk,
                "open_high_risk_claims": open_high,
                "approved_claims_amount": approved_amt,
                "pending_claims_amount": pending_amt,
            }

        if "claims_review" in caps:
            top_queue = query(
                """SELECT cl.id, cl.claim_amount, cl.status, cl.incident_date, cl.reason,
                          p.policy_number, p.policy_type, m.full_name AS member_name,
                          u.full_name AS customer_name, c.name AS company_name, c.verification_status AS company_status,
                          f.risk_score, f.risk_level, f.anomaly_flag, f.reasons
                   FROM policy_claims cl
                   JOIN insurance_policies p ON p.id = cl.policy_id
                   JOIN family_members m ON m.id = p.member_id
                   JOIN users u ON u.id = m.user_id
                   JOIN insurance_companies c ON c.id = p.company_id
                   LEFT JOIN fraud_predictions f ON f.claim_id = cl.id
                   WHERE cl.status IN ('Pending', 'Under Review')
                   ORDER BY f.risk_score IS NULL, f.risk_score DESC, cl.id DESC LIMIT 10"""
            ) or []
            for r in top_queue:
                if isinstance(r.get("reasons"), str):
                    try:
                        r["reasons"] = json.loads(r["reasons"])
                    except Exception:
                        r["reasons"] = []
            snap["modules"]["claims_review"] = {"open_queue_top": top_queue}

        # Admin-only real-time counts & management insights
        if "users_summary" in caps:
            role_rows = query("SELECT role, COUNT(*) AS n FROM users GROUP BY role") or []
            by_role = {"user": 0, "reviewer": 0, "admin": 0}
            for r in role_rows:
                by_role[r["role"]] = int(r["n"])
            active_users = int((query("SELECT COUNT(*) AS n FROM users WHERE is_active=1", one=True) or {"n": 0})["n"])
            verified_users = int((query("SELECT COUNT(*) AS n FROM users WHERE email_verified=1", one=True) or {"n": 0})["n"])
            total_users = sum(by_role.values())
            snap["modules"]["users_summary"] = {
                "total_users": total_users,
                "active_users": active_users,
                "disabled_users": total_users - active_users,
                "email_verified_users": verified_users,
                "by_role": by_role,
                "customers_count": by_role["user"],
                "reviewers_count": by_role["reviewer"],
                "admins_count": by_role["admin"],
                "staff_count": by_role["reviewer"] + by_role["admin"],
            }

        if "families_admin" in caps:
            total_members = int((query("SELECT COUNT(*) AS n FROM family_members", one=True) or {"n": 0})["n"])
            snap["modules"]["families_admin"] = {"total_family_members": total_members}

        if "policies_admin" in caps:
            by_type = query(
                """SELECT policy_type, COUNT(*) AS n, COALESCE(SUM(coverage_amount),0) AS total_cover,
                          SUM(CASE WHEN end_date >= CURDATE() THEN 1 ELSE 0 END) AS active_count
                   FROM insurance_policies GROUP BY policy_type"""
            ) or []
            pay_tot = query("SELECT COUNT(*) AS cnt, COALESCE(SUM(amount),0) AS total FROM premium_payments", one=True) or {"cnt": 0, "total": 0}
            snap["modules"]["policies_admin"] = {
                "by_type": by_type,
                "payments_recorded_count": int(pay_tot["cnt"]),
                "payments_recorded_total": float(pay_tot["total"]),
            }

        if "companies_admin" in caps:
            comp_rows = query(
                """SELECT c.id, c.name, c.registration_no, c.verification_status,
                          (SELECT COUNT(*) FROM insurance_policies p WHERE p.company_id=c.id) AS policy_count
                   FROM insurance_companies c ORDER BY c.name"""
            ) or []
            snap["modules"]["companies_admin"] = comp_rows

        if "ml_status" in caps:
            active_ml = query(
                "SELECT version, source, samples, fraud_share, rf_auc, lr_auc, precision_at_flag, recall_at_flag, created_at FROM ml_models WHERE is_active=1 LIMIT 1",
                one=True,
            )
            total_models = int((query("SELECT COUNT(*) AS n FROM ml_models", one=True) or {"n": 0})["n"])
            labelled = int((query("SELECT COUNT(*) AS n FROM policy_claims WHERE fraud_label IS NOT NULL", one=True) or {"n": 0})["n"])
            snap["modules"]["ml_status"] = {
                "active_model": active_ml,
                "total_models": total_models,
                "labelled_claims": labelled,
            }

        if "audit_logs" in caps:
            total_logs = int((query("SELECT COUNT(*) AS n FROM audit_logs", one=True) or {"n": 0})["n"])
            recent_logs = query(
                """SELECT a.id, a.action, a.target_type, a.target_id, a.details, a.created_at, u.full_name AS actor_name
                   FROM audit_logs a LEFT JOIN users u ON u.id=a.actor_id ORDER BY a.id DESC LIMIT 8"""
            ) or []
            snap["modules"]["audit_logs"] = {"total_events": total_logs, "recent": recent_logs}

        if "settings_safe" in caps:
            snap["modules"]["settings_safe"] = {
                "risk_low_max": app_cfg.get("risk_low_max"),
                "risk_medium_max": app_cfg.get("risk_medium_max"),
                "ocr_enabled": app_cfg.get("ocr_enabled"),
                "max_upload_mb": app_cfg.get("max_upload_mb"),
                "duplicate_days": app_cfg.get("duplicate_days"),
                "high_risk_note_len": app_cfg.get("high_risk_note_len"),
                "ml_auto_retrain": app_cfg.get("ml_auto_retrain"),
            }

        if "chatbot_analytics" in caps:
            conv_cnt = int((query("SELECT COUNT(*) AS n FROM chatbot_conversations", one=True) or {"n": 0})["n"])
            msg_cnt = int((query("SELECT COUNT(*) AS n FROM chatbot_messages", one=True) or {"n": 0})["n"])
            kb_cnt = int((query("SELECT COUNT(*) AS n FROM chatbot_kb_documents WHERE is_active=1", one=True) or {"n": 0})["n"])
            snap["modules"]["chatbot_analytics"] = {
                "total_conversations": conv_cnt,
                "total_messages": msg_cnt,
                "active_kb_documents": kb_cnt,
            }

        return _json_safe(snap)

    def collect_targeted_records(self, query_text: str, user: Dict[str, Any], caps: Set[str]) -> Dict[str, Any]:
        """Look up specific claim IDs, policy numbers, users, or filtered sets within user's authorized scope."""
        expanded = expand_query_for_search(query_text).lower()
        found: Dict[str, Any] = {}

        # 1. Explicit Claim ID (#12 or claim 12)
        claim_ids = [int(m) for m in re.findall(r"(?:claim\s*#?|#)\s*(\d+)", expanded)]
        if claim_ids:
            cid = claim_ids[0]
            if "claims_review" in caps:
                row = query(
                    """SELECT cl.id, cl.claim_amount, cl.reason, cl.incident_date, cl.status, cl.reviewer_note,
                              p.policy_number, p.policy_type, m.full_name AS member_name, u.full_name AS customer_name,
                              c.name AS company_name, f.risk_score, f.risk_level, f.anomaly_flag, f.reasons
                       FROM policy_claims cl
                       JOIN insurance_policies p ON p.id=cl.policy_id
                       JOIN family_members m ON m.id=p.member_id
                       JOIN users u ON u.id=m.user_id
                       JOIN insurance_companies c ON c.id=p.company_id
                       LEFT JOIN fraud_predictions f ON f.claim_id=cl.id
                       WHERE cl.id=%s""",
                    (cid,),
                    one=True,
                )
                if row:
                    found["targeted_claim"] = row
            elif "own_claims" in caps:
                row = query(
                    """SELECT cl.id, cl.claim_amount, cl.reason, cl.incident_date, cl.status, cl.reviewer_note,
                              p.policy_number, p.policy_type, m.full_name AS member_name
                       FROM policy_claims cl
                       JOIN insurance_policies p ON p.id=cl.policy_id
                       JOIN family_members m ON m.id=p.member_id
                       WHERE cl.id=%s AND m.user_id=%s""",
                    (cid, user["id"]),
                    one=True,
                )
                if row:
                    found["targeted_claim"] = row

        # 2. Policy number mention (e.g., HLT-1001, LIF-2001)
        pol_tokens = re.findall(r"\b[A-Z]{2,6}-\d{2,8}\b", query_text.upper())
        if pol_tokens:
            pnum = pol_tokens[0]
            if "policies_admin" in caps:
                row = query(
                    """SELECT p.*, m.full_name AS member_name, u.full_name AS customer_name, c.name AS company_name, c.verification_status
                       FROM insurance_policies p
                       JOIN family_members m ON m.id=p.member_id
                       JOIN users u ON u.id=m.user_id
                       JOIN insurance_companies c ON c.id=p.company_id
                       WHERE p.policy_number=%s""",
                    (pnum,),
                    one=True,
                )
                if row:
                    found["targeted_policy"] = row
            elif "own_policies" in caps:
                row = next((p for p in fetch_policies(user["id"]) if p["policy_number"].upper() == pnum), None)
                if row:
                    found["targeted_policy"] = row

        # 3. Admin user list lookup if asking about users/staff/reviewers/customers
        if "users_summary" in caps and any(w in expanded for w in ("user", "users", "admin", "reviewer", "customer", "staff", "account")):
            users_list = query(
                """SELECT u.id, u.full_name, u.email, u.role, u.is_active, u.email_verified, u.last_login
                   FROM users u ORDER BY u.id DESC LIMIT 20"""
            ) or []
            for u in users_list:
                u["is_active"] = bool(u["is_active"])
                u["email_verified"] = bool(u["email_verified"])
            found["users_list"] = users_list

        # 4. Staff claim list if asking about high risk, approved, rejected, or pending claims
        if "claims_review" in caps and any(w in expanded for w in ("claim", "claims", "high risk", "fraud", "pending", "rejected", "approved", "under review")):
            all_claims = query(
                """SELECT cl.id, cl.claim_amount, cl.status, cl.incident_date, cl.reason,
                          p.policy_number, p.policy_type, m.full_name AS member_name, u.full_name AS customer_name,
                          f.risk_score, f.risk_level, f.anomaly_flag
                   FROM policy_claims cl
                   JOIN insurance_policies p ON p.id=cl.policy_id
                   JOIN family_members m ON m.id=p.member_id
                   JOIN users u ON u.id=m.user_id
                   LEFT JOIN fraud_predictions f ON f.claim_id=cl.id
                   ORDER BY f.risk_score IS NULL, f.risk_score DESC, cl.id DESC LIMIT 20"""
            ) or []
            found["claims_recent_20"] = all_claims

        # 5. Admin policy list if asking about all policies / coverage
        if "policies_admin" in caps and any(w in expanded for w in ("policy", "policies", "coverage", "expir", "premium")):
            pol_rows = query(
                """SELECT p.id, p.policy_number, p.policy_type, p.coverage_amount, p.premium_amount, p.start_date, p.end_date,
                          m.full_name AS member_name, u.full_name AS customer_name, c.name AS company_name
                   FROM insurance_policies p
                   JOIN family_members m ON m.id=p.member_id
                   JOIN users u ON u.id=m.user_id
                   JOIN insurance_companies c ON c.id=p.company_id
                   ORDER BY p.end_date ASC LIMIT 20"""
            ) or []
            found["policies_recent_20"] = pol_rows

        return _json_safe(found)


def detect_unauthorized_intent(query_text: str, user_role: str, caps: Set[str]) -> List[str]:
    """Detect if the user explicitly asks for restricted data outside their permissions."""
    expanded = expand_query_for_search(query_text).lower()
    denied: List[str] = []

    if user_role == "user":
        if any(w in expanded for w in ("fraud score", "risk score", "fraud risk", "anomaly", "isolation forest", "fraud prediction", "மோசடி", "அபாய மதிப்பெண்")):
            denied.append("Internal AI fraud risk scores and anomaly indicators are restricted to staff reviewers and administrators.")
        if any(w in expanded for w in ("how many users", "total users", "all users", "list users", "user count", "other customer", "all claims", "all policies", "பயனர்கள் எண்ணிக்கை", "எத்தனை பயனர்கள்")):
            denied.append("Platform-wide user counts and other customers' records are restricted to administrators.")
        if any(w in expanded for w in ("audit log", "audit trail", "ml model", "api key", "smtp", "system settings", "தணிக்கை")):
            denied.append("System audit logs, ML model administration, and configuration settings require administrator permissions.")

    elif user_role == "reviewer":
        if any(w in expanded for w in ("list users", "all users", "how many users", "user role", "disable user", "பயனர்கள் எண்ணிக்கை", "எத்தனை பயனர்கள்")) and "users_summary" not in caps:
            denied.append("User directory and role management require Administrator (`users:manage`) permission.")
        if any(w in expanded for w in ("audit log", "audit trail", "தணிக்கை")) and "audit_logs" not in caps:
            denied.append("Audit logs require Administrator (`audit:view`) permission.")
        if any(w in expanded for w in ("api key", "smtp", "system settings", "retrain", "ml model", "chatbot config")) and "settings_safe" not in caps:
            denied.append("System configuration, API keys, and ML training settings require Administrator (`settings:manage`) permission.")

    # Never expose raw secrets to ANY role including admin
    if any(w in expanded for w in ("show api key", "reveal api key", "password hash", "smtp password", "print secret", "decrypt")):
        denied.append("Raw API keys, SMTP passwords, and password hashes are encrypted and never exposed for security reasons.")

    return denied


def get_universal_app_metadata() -> Dict[str, Any]:
    return {
        "app_name": get_setting("app_name") or "ClaimGuard",
        "app_domain": get_setting("app_domain") or "Insurance Claim Analysis & Policy Management",
        "universal_mode": bool(get_setting("universal_mode")),
        "data_modules": get_setting("data_modules_json") or DEFAULT_DATA_MODULES,
    }


def get_active_adapter() -> BaseAppAdapter:
    return ClaimGuardAdapter()
