import math
import os
import joblib
import numpy as np


FEATURES = [
    "claim_ratio",        
    "policy_age_days",     
    "prior_claims",       
    "days_since_last",     
    "company_unverified", 
    "type_code",           
    "duplicate",          
]
TYPE_CODE = {"Life": 0, "Health": 1, "Vehicle": 2, "Property": 3}
MODEL_PATH = os.path.join(os.path.dirname(__file__), "model.joblib")          # legacy single-file model
MODELS_DIR = os.environ.get("ML_MODELS_DIR") or os.path.join(os.path.dirname(__file__), "models")   # versioned models
ACTIVE_FILE = os.path.join(MODELS_DIR, "active.txt")                            # name of the model in use

_bundle = None
_loaded_key = None
_load_failed = False

# Used when a value is missing / invalid. Conservative = treated as riskier.
DEFAULTS = {"claim_ratio": 1.0, "policy_age_days": 0, "prior_claims": 0, "days_since_last": 999,
            "company_unverified": 1, "type_code": 1, "duplicate": 0}


def active_path():
    """Path of the model in use: the versioned model named in active.txt, else the legacy file."""
    try:
        if os.path.exists(ACTIVE_FILE):
            path = os.path.join(MODELS_DIR, open(ACTIVE_FILE, encoding="utf-8").read().strip())
            if os.path.isfile(path):
                return path
    except OSError:
        pass
    return MODEL_PATH if os.path.exists(MODEL_PATH) else None


def load_model():
    """Load the active model. It is re-loaded automatically when an admin activates another version
    (the file name or timestamp changes), in every running process, with no restart.
    If the file is broken, do NOT crash: return None so predict() uses the rule-based fallback."""
    global _bundle, _loaded_key, _load_failed
    path = active_path()
    if path is None:
        return None
    key = (path, os.path.getmtime(path))
    if _bundle is not None and key == _loaded_key:
        return _bundle
    if _load_failed and key == _loaded_key:
        return None
    _loaded_key = key
    try:
        _bundle = joblib.load(path)
        _load_failed = False
    except Exception as e:
        _bundle, _load_failed = None, True
        print(f"[ml] Could not load model ({type(e).__name__}). Using rule-based fallback.")
    return _bundle


def clean(f):
    """Make inputs safe: numbers only, no NaN/None, values inside sensible ranges."""
    out = {}
    for name in FEATURES:
        try:
            v = float(f.get(name))
            if not math.isfinite(v):
                raise ValueError
        except (TypeError, ValueError):
            v = DEFAULTS[name]
        out[name] = v
    out["claim_ratio"] = min(max(out["claim_ratio"], 0.0), 1.0)
    out["policy_age_days"] = max(out["policy_age_days"], 0)
    out["prior_claims"] = max(out["prior_claims"], 0)
    out["days_since_last"] = max(out["days_since_last"], 0)
    out["company_unverified"] = 1 if out["company_unverified"] else 0
    out["duplicate"] = 1 if out["duplicate"] else 0
    out["type_code"] = min(max(round(out["type_code"]), 0), 3)
    return out


DEFAULT_CFG = {"risk_low_max": 30, "risk_medium_max": 70, "anomaly_bonus": 15, "score_scale": 200}


def level_for(score, low=30, med=70):
    # Default thresholds: 0-30 Low, 31-70 Medium, 71-100 High (admin can change them)
    if score <= low:
        return "Low"
    if score <= med:
        return "Medium"
    return "High"


def explain(f):
    """Human-readable reasons, so an officer knows WHY a claim was flagged."""
    reasons = []
    if f["claim_ratio"] > 0.7:
        reasons.append("Claim amount is above 70% of available coverage")
    if f["policy_age_days"] < 60:
        reasons.append("Claim made within 60 days of policy start")
    if f["prior_claims"] >= 3:
        reasons.append("Multiple previous claims on this policy")
    if f["days_since_last"] < 30:
        reasons.append("Another claim was filed in the last 30 days")
    if f["company_unverified"]:
        reasons.append("Insurance company is not fully verified")
    if f["duplicate"]:
        reasons.append("Possible duplicate claim (same policy and amount recently)")
    return reasons


BASELINE = {"claim_ratio": 0.2, "policy_age_days": 400, "prior_claims": 0, "days_since_last": 999, "company_unverified": 0, "duplicate": 0}
LABELS = {"claim_ratio": "Claim amount vs available coverage", "policy_age_days": "Policy age at incident", "prior_claims": "Previous claims on policy",
          "days_since_last": "Time since last claim", "company_unverified": "Company verification", "type_code": "Policy type", "duplicate": "Same amount claimed recently"}


def contributions(model, f, scale=200):
    """What-if explanation: how many risk points each feature adds compared with a typical genuine claim.
    (Occlusion method: replace one feature by its normal value and see how the model's score drops.)"""
    x = np.array([[f[n] for n in FEATURES]], dtype=float)
    base = float(model["rf"].predict_proba(x)[0][1])
    out = []
    for i, n in enumerate(FEATURES):
        if n not in BASELINE:
            continue
        y = x.copy(); y[0][i] = BASELINE[n]
        pts = (base - float(model["rf"].predict_proba(y)[0][1])) * scale
        out.append({"feature": n, "label": LABELS[n], "value": round(float(x[0][i]), 2), "points": round(pts, 1)})
    return sorted(out, key=lambda c: -abs(c["points"]))


def predict(f, cfg=None):
    """f = dict with the 7 FEATURES. Returns score, level, anomaly flag, reasons."""
    cfg = {**DEFAULT_CFG, **(cfg or {})}
    f = clean(f)
    reasons = explain(f)
    anomaly = 0
    score = None
    used = False
    contrib = []
    model = load_model()
    if model:
        try:
            x = np.array([[f[name] for name in FEATURES]], dtype=float)
            prob = float(model["rf"].predict_proba(x)[0][1])      # fraud probability 0..1
            anomaly = int(model["iso"].predict(x)[0] == -1)        # -1 = unusual pattern
            score = prob * cfg["score_scale"] + (cfg["anomaly_bonus"] if anomaly else 0)
            used = True
            if anomaly:
                reasons.append("Unusual pattern detected by anomaly model")
            contrib = contributions(model, f, cfg["score_scale"])
        except Exception as e:                                     # e.g. model/feature mismatch
            print(f"[ml] Prediction failed ({type(e).__name__}); using rule-based fallback.")
            anomaly = 0
            score = None
    if score is None:                                              # no model -> simple rules
        score = 10 + 18 * len(reasons)
    score = int(max(0, min(100, round(score))))
    meta = (model or {}).get("meta", {}) if used else {}
    return {"score": score, "level": level_for(score, cfg["risk_low_max"], cfg["risk_medium_max"]), "anomaly": anomaly, "reasons": reasons,
            "model_version": meta.get("version") or ("legacy" if used else "rules"), "features": f, "contributions": contrib}