"""Runtime configuration stored in the database and editable by the admin (no restart needed).
Every setting has a default, a type and limits, so a bad value can never be saved."""
import time
from .db import execute, query

# key: (group, label, type, default, min, max, help)
SCHEMA = {
    # ---- ML / fraud scoring
    "risk_low_max":        ("ML & Risk", "Low risk up to score", "int", 30, 5, 60, "Scores 0 to this value are Low risk."),
    "risk_medium_max":     ("ML & Risk", "Medium risk up to score", "int", 70, 40, 95, "Scores above Low and up to this value are Medium; above it is High."),
    "anomaly_bonus":       ("ML & Risk", "Anomaly bonus points", "int", 15, 0, 40, "Points added when the IsolationForest marks a claim as unusual."),
    "score_scale":         ("ML & Risk", "Score scale (x probability)", "int", 200, 100, 300, "Fraud probability is multiplied by this to get the 0-100 score."),
    "ocr_mismatch_points": ("ML & Risk", "OCR mismatch penalty", "int", 20, 0, 50, "Points added when the document amount does not match the claim amount."),
    "high_risk_note_len":  ("ML & Risk", "Min note length to approve High-risk", "int", 10, 5, 100, "Characters of justification a reviewer must write to approve a High-risk claim."),
    "ml_auto_retrain":     ("ML & Risk", "Auto-train candidate from reviewer decisions", "bool", False, None, None, "When enough new labelled decisions exist, train a candidate model automatically (an admin still activates it)."),
    "ml_auto_min_new":     ("ML & Risk", "New labelled claims needed for auto-train", "int", 50, 10, 5000, "Candidate model is trained after this many new labelled decisions."),
    "ml_auto_activate":    ("ML & Risk", "Auto-activate if clearly better (safe)", "bool", False, None, None, "Needs auto-train. A new model goes live only if it beats the live model by at least 0.02 AUC on the latest reviewer decisions it has not trained on. Otherwise it stays a candidate."),
    "ocr_enabled":         ("Claims & OCR", "OCR document reading", "bool", True, None, None, "Read uploaded bills automatically and cross-check them."),
    "max_upload_mb":       ("Claims & OCR", "Max upload size (MB)", "int", 5, 1, 20, "Largest allowed claim document."),
    "duplicate_days":      ("Claims & OCR", "Duplicate window (days)", "int", 30, 1, 365, "Same policy and amount within this many days counts as a duplicate."),
    "duplicate_invoice_points": ("Claims & OCR", "Duplicate invoice penalty", "int", 30, 0, 60, "Points added when the same invoice/bill number was already used in another claim."),
    "company_recheck_days": ("Claims & OCR", "Company re-verification interval (days)", "int", 180, 30, 730, "A verified company is flagged 're-check due' after this many days."),
    # ---- branding (login page)
    "login_headline":      ("Branding", "Login page headline", "str", "Smarter insurance claims. Safer families.", None, None, "Big title shown beside the sign-in card."),
    "login_tagline":       ("Branding", "Login page description", "str", "Manage every family policy in one place and let AI flag risky claims before they cost you money.", None, None, "Short paragraph under the headline."),
    # ---- reminders
    "expiry_days":         ("Reminders", "Policy expiry reminder days", "list", "30,15,7,1", None, None, "Comma separated days-before-expiry that trigger a reminder."),
    "payment_due_days":    ("Reminders", "Premium due reminder (days before)", "int", 7, 1, 60, "Remind this many days before a premium is due."),
    # ---- email
    "app_base_url":        ("Email", "Frontend URL used in email links", "str", "http://localhost:5178", None, None, "Reset / verify links point here."),
    "reset_minutes":       ("Email", "Reset link validity (minutes)", "int", 30, 5, 1440, "How long a password-reset link works."),
    "smtp_host":           ("Email", "SMTP host", "str", "", None, None, "Blank = emails are only recorded in the outbox (dev mode)."),
    "smtp_port":           ("Email", "SMTP port", "int", 587, 1, 65535, ""),
    "smtp_user":           ("Email", "SMTP username", "str", "", None, None, ""),
    "smtp_password":       ("Email", "SMTP password", "secret", "", None, None, "Stored in the database; never shown again."),
    "smtp_from":           ("Email", "From address", "str", "ClaimGuard <no-reply@claimguard.local>", None, None, ""),
    "smtp_tls":            ("Email", "Use STARTTLS", "bool", True, None, None, ""),
}

_cache = {"t": 0, "v": {}}


def _coerce(key, raw):
    _, _, typ, default, lo, hi, _ = SCHEMA[key]
    if typ == "bool":
        return str(raw).lower() in ("1", "true", "yes", "on")
    if typ == "int":
        v = int(float(raw))
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            raise ValueError(f"must be between {lo} and {hi}")
        return v
    if typ == "list":
        parts = [p.strip() for p in str(raw).split(",") if p.strip()]
        nums = sorted({int(p) for p in parts}, reverse=True)
        if not nums or any(n < 0 or n > 365 for n in nums):
            raise ValueError("enter days like 30,15,7,1 (0-365)")
        return nums
    return str(raw).strip()


def all_values():
    if time.time() - _cache["t"] > 20:
        stored = {r["setting_key"]: r["setting_value"] for r in (query("SELECT setting_key, setting_value FROM app_settings") or [])}
        vals = {}
        for k, spec in SCHEMA.items():
            try:
                vals[k] = _coerce(k, stored[k]) if k in stored else (_coerce(k, spec[3]) if spec[2] != "bool" else spec[3])
            except Exception:
                vals[k] = _coerce(k, spec[3]) if spec[2] != "bool" else spec[3]
        _cache.update(t=time.time(), v=vals)
    return _cache["v"]


def get(key):
    return all_values()[key]


def save(updates: dict, user_id):
    """Validate every value first; save nothing if any is invalid. Returns list of changed keys."""
    clean, errors = {}, {}
    for k, raw in updates.items():
        if k not in SCHEMA:
            errors[k] = "unknown setting"; continue
        if SCHEMA[k][2] == "secret" and (raw is None or raw == ""):
            continue                                   # blank secret = keep existing
        try:
            v = _coerce(k, raw)
            clean[k] = ",".join(map(str, v)) if isinstance(v, list) else ("true" if v is True else "false" if v is False else str(v))
        except Exception as e:
            errors[k] = str(e) or "invalid value"
    low = clean.get("risk_low_max", str(get("risk_low_max")))
    med = clean.get("risk_medium_max", str(get("risk_medium_max")))
    if int(low) >= int(med):
        errors["risk_medium_max"] = "must be higher than the Low limit"
    if errors:
        return None, errors
    changed = []
    for k, v in clean.items():
        execute("""INSERT INTO app_settings (setting_key, setting_value, updated_by) VALUES (%s,%s,%s)
                   ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value), updated_by=VALUES(updated_by)""",
                (k, v, user_id))
        changed.append(k)
    _cache["t"] = 0
    return changed, {}


def public_view():
    vals = all_values()
    out = []
    for k, (group, label, typ, default, lo, hi, help_) in SCHEMA.items():
        v = vals[k]
        out.append({"key": k, "group": group, "label": label, "type": typ, "help": help_,
                    "min": lo, "max": hi,
                    "value": ("" if typ == "secret" else (",".join(map(str, v)) if isinstance(v, list) else v)),
                    "is_set": bool(v) if typ == "secret" else None,
                    "default": ",".join(map(str, default)) if isinstance(default, list) else default})
    return out
