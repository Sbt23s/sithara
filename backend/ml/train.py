"""Train the fraud models. Sources: synthetic demo data, a CSV of real historical claims, or the
reviewers' own decisions stored in the database. Every training run is saved as a new VERSION;
an admin chooses which version is active (live, no restart).
Command line (synthetic demo model):  python -m ml.train"""
import json
import os
from datetime import datetime
import joblib
import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from ml.predict import ACTIVE_FILE, FEATURES, MODEL_PATH, MODELS_DIR

METRICS_PATH = os.path.join(os.path.dirname(MODEL_PATH), "metrics.json")
MIN_ROWS, MIN_PER_CLASS = 300, 30


def make_synthetic(seed=42, n=6000):
    """Computer-generated demo claims (real fraud data is confidential)."""
    rng = np.random.default_rng(seed)
    prior = rng.poisson(1.0, n)
    data = {
        "claim_ratio": np.clip(rng.beta(2, 5, n), 0.01, 1.0),
        "policy_age_days": rng.integers(1, 1500, n),
        "prior_claims": prior,
        "days_since_last": np.where(prior == 0, 999, rng.integers(1, 700, n)),
        "company_unverified": (rng.random(n) < 0.12).astype(int),
        "type_code": rng.integers(0, 4, n),
        "duplicate": (rng.random(n) < 0.05).astype(int),
    }
    risk = (2.6 * (data["claim_ratio"] > 0.7) + 2.2 * (data["policy_age_days"] < 60) + 0.8 * (data["prior_claims"] >= 3)
            + 1.5 * (data["days_since_last"] < 30) + 1.5 * data["company_unverified"] + 4.2 * data["duplicate"]
            + rng.normal(0, 0.7, n))
    y = (rng.random(n) < 1 / (1 + np.exp(-(risk - 3.5)))).astype(int)
    return np.column_stack([data[f] for f in FEATURES]).astype(float), y


def validate(y):
    if len(y) < MIN_ROWS:
        raise ValueError(f"Need at least {MIN_ROWS} labelled claims; there are {len(y)}.")
    pos, neg = int(y.sum()), int(len(y) - y.sum())
    if min(pos, neg) < MIN_PER_CLASS:
        raise ValueError(f"Need at least {MIN_PER_CLASS} fraud and {MIN_PER_CLASS} genuine claims; found {pos} fraud and {neg} genuine.")


def next_version():
    os.makedirs(MODELS_DIR, exist_ok=True)
    nums = [int(f[1:].split("_")[0]) for f in os.listdir(MODELS_DIR) if f.startswith("v") and f.endswith(".joblib") and f[1:].split("_")[0].isdigit()]
    return (max(nums) + 1) if nums else 1


def fit(X, y, source, seed=42, flag_score=30, scale=200, activate=False, notes=None):
    """Train RandomForest (main), IsolationForest (anomaly) and LogisticRegression (comparison); save a new version."""
    validate(y)
    n = len(y)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=seed, stratify=y)
    leaf = max(5, min(20, n // 150))                                  # smaller leaves for small real datasets
    # monotonic_cst (FEATURES order): +1 higher value -> higher risk, -1 -> lower risk, 0 none
    rf = RandomForestClassifier(n_estimators=150, max_depth=8, min_samples_leaf=leaf,
                                monotonic_cst=[1, -1, 1, -1, 1, 0, 1], random_state=seed)
    rf.fit(X_train, y_train)
    lr = LogisticRegression(max_iter=2000, class_weight="balanced").fit(X_train, y_train)
    iso = IsolationForest(n_estimators=150, contamination=0.04, random_state=seed).fit(X_train)
    p_rf = rf.predict_proba(X_test)[:, 1]
    flagged = (p_rf * scale > flag_score).astype(int)
    cv = None
    if n >= 300:
        cv = round(float(cross_val_score(RandomForestClassifier(n_estimators=80, max_depth=8, min_samples_leaf=leaf,
                       monotonic_cst=[1, -1, 1, -1, 1, 0, 1], random_state=seed), X, y,
                       cv=StratifiedKFold(5, shuffle=True, random_state=seed), scoring="roc_auc").mean()), 3)
    version = f"v{next_version()}"
    metrics = {
        "version": version, "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "source": source,
        "data": "synthetic" if source == "synthetic" else "real", "samples": int(n), "fraud_share": round(float(y.mean()), 3),
        "rf_auc": round(float(roc_auc_score(y_test, p_rf)), 3),
        "lr_auc": round(float(roc_auc_score(y_test, lr.predict_proba(X_test)[:, 1])), 3),
        "cv_auc": cv, "flag_threshold": flag_score,
        "precision_at_flag": round(float(precision_score(y_test, flagged, zero_division=0)), 3),
        "recall_at_flag": round(float(recall_score(y_test, flagged, zero_division=0)), 3),
        "flag_rate": round(float(flagged.mean()), 3),
        "f1_at_flag": round(float(f1_score(y_test, flagged, zero_division=0)), 3),
        "accuracy_at_flag": round(float((flagged == y_test).mean()), 3),
        "confusion": dict(zip(("tn", "fp", "fn", "tp"), (int(v) for v in confusion_matrix(y_test, flagged, labels=[0, 1]).ravel()))),
        "test_rows": int(len(y_test)),
        "features": FEATURES, "importance": {f: round(float(v), 3) for f, v in zip(FEATURES, rf.feature_importances_)},
    }
    file_name = f"{version}_{source}.joblib"
    os.makedirs(MODELS_DIR, exist_ok=True)
    tmp = os.path.join(MODELS_DIR, file_name + ".tmp")
    joblib.dump({"rf": rf, "iso": iso, "meta": {"version": version, "source": source, "trained_at": metrics["trained_at"]}}, tmp)
    os.replace(tmp, os.path.join(MODELS_DIR, file_name))             # never leaves a half-written model
    metrics["file_name"] = file_name
    if activate:
        set_active(file_name)
    return metrics


def set_active(file_name):
    if not os.path.isfile(os.path.join(MODELS_DIR, file_name)):
        raise FileNotFoundError(file_name)
    tmp = ACTIVE_FILE + ".tmp"
    open(tmp, "w", encoding="utf-8").write(file_name)
    os.replace(tmp, ACTIVE_FILE)                                      # atomic switch; running servers pick it up on the next claim


def train(seed=42, n=6000, flag_score=30, scale=200, save=True):
    """Backwards-compatible: synthetic model, activated, plus metrics.json."""
    X, y = make_synthetic(seed, n)
    m = fit(X, y, "synthetic", seed, flag_score, scale, activate=save)
    if save:
        with open(METRICS_PATH, "w", encoding="utf-8") as fh:
            json.dump(m, fh, indent=2)
    return m


if __name__ == "__main__":
    m = train()
    for k, v in m.items():
        print(f"{k:18}: {v}")
