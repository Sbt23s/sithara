"""Admin ML management: model versions, training (CSV / reviewer feedback / demo), activation + rollback,
what-if simulator and live monitor. Every action needs the settings:manage permission (admin)."""
import json
import os
import threading
import numpy as np
from starlette.concurrency import run_in_threadpool
from typing import Literal, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from app import settings as cfg
from app.audit import log_action
from app.db import execute, query
from app.security import require_permission

router = APIRouter(prefix="/admin/ml", tags=["ml"])
perm = Depends(require_permission("settings:manage"))
MAX_CSV_BYTES = 20 * 1024 * 1024


def _paths():
    from ml import predict as mp
    return mp


def sync_registry():
    """Make sure every model file in ml/models has a row (e.g. the first demo model)."""
    mp = _paths()
    known = {r["file_name"] for r in query("SELECT file_name FROM ml_models") or []}
    active = _active_file()
    for f in sorted(os.listdir(mp.MODELS_DIR)) if os.path.isdir(mp.MODELS_DIR) else []:
        if f.endswith(".joblib") and f not in known:
            ver, _, src = f[:-7].partition("_")
            m = {}
            try:   # the demo model's training report is kept in ml/metrics.json
                from ml.train import METRICS_PATH
                m = json.load(open(METRICS_PATH, encoding="utf-8"))
                m = m if m.get("version") == ver else {}
            except (OSError, ValueError):
                m = {}
            execute("""INSERT INTO ml_models (version, source, samples, fraud_share, rf_auc, lr_auc, precision_at_flag, recall_at_flag,
                       metrics, file_name, is_active, notes) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (ver, src or "synthetic", m.get("samples", 0), m.get("fraud_share", 0), m.get("rf_auc"), m.get("lr_auc"),
                     m.get("precision_at_flag"), m.get("recall_at_flag"), json.dumps(m) if m else None, f, 1 if f == active else 0,
                     "Computer-generated demo data" if (src or "synthetic") == "synthetic" else "Registered automatically"))
    # refresh the demo model's stored report when ml/metrics.json is newer than the row (e.g. F1 / confusion matrix added)
    try:
        from ml.train import METRICS_PATH
        m = json.load(open(METRICS_PATH, encoding="utf-8"))
        row = query("SELECT id, metrics FROM ml_models WHERE file_name=%s", (m.get("file_name"),), one=True)
        have = json.loads(row["metrics"]) if row and row["metrics"] else {}
        if row and "confusion" not in have and "confusion" in m:
            execute("UPDATE ml_models SET metrics=%s WHERE id=%s", (json.dumps(m), row["id"]))
    except (OSError, ValueError, TypeError):
        pass
    if active:
        execute("UPDATE ml_models SET is_active = (file_name=%s)", (active,))


def _active_file():
    mp = _paths()
    try:
        return open(mp.ACTIVE_FILE, encoding="utf-8").read().strip() or None
    except OSError:
        return None


def feedback_data():
    """Reviewer decisions with stored features -> (X, y)."""
    from ml.predict import FEATURES
    rows = query("""SELECT f.features, c.fraud_label FROM fraud_predictions f JOIN policy_claims c ON c.id=f.claim_id
                    WHERE c.fraud_label IS NOT NULL AND f.features IS NOT NULL ORDER BY c.id""") or []
    X, y = [], []
    for r in rows:
        try:
            ft = json.loads(r["features"]) if isinstance(r["features"], str) else r["features"]
            X.append([float(ft[k]) for k in FEATURES]); y.append(int(r["fraud_label"]))
        except (KeyError, TypeError, ValueError):
            continue
    return np.array(X, dtype=float).reshape(-1, len(FEATURES)), np.array(y, dtype=int)


def _save(m, admin_id, notes):
    cols = ("version", "source", "samples", "fraud_share", "rf_auc", "lr_auc", "precision_at_flag", "recall_at_flag")
    mid = execute("""INSERT INTO ml_models (version, source, samples, fraud_share, rf_auc, lr_auc, precision_at_flag, recall_at_flag,
                     metrics, file_name, is_active, notes, trained_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0,%s,%s)""",
                  tuple(m[c] for c in cols) + (json.dumps(m), m["file_name"], notes, admin_id))
    m["id"] = mid
    return m


def _train(X, y, source, admin, activate, notes):
    from ml.train import fit, set_active
    try:
        m = fit(X, y, source, flag_score=cfg.get("risk_low_max"), scale=cfg.get("score_scale"), notes=notes)
    except ValueError as e:
        raise HTTPException(400, str(e))
    _save(m, admin["id"] if admin else None, notes)
    if activate:
        set_active(m["file_name"]); sync_registry()
    log_action(admin["id"] if admin else None, "ml_trained", "ml_model", m["id"], f"{m['version']} {source} n={m['samples']} AUC {m['rf_auc']}")
    return m


AUTO_MARGIN = 0.02


def challenger_vs_champion(X, y):
    """Fair comparison on the NEWEST 20% of labelled decisions. The challenger is trained only on the older 80%;
    the live model is scored on the same newest 20%. Returns (wins, champion_auc, challenger_auc) or None if not testable."""
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import roc_auc_score
    from ml.train import MIN_PER_CLASS
    mp = _paths()
    bundle = mp.load_model()
    if not bundle or "rf" not in bundle:
        return None
    cut = int(len(y) * 0.8)
    Xt, yt, Xv, yv = X[:cut], y[:cut], X[cut:], y[cut:]
    if min(yv.sum(), len(yv) - yv.sum()) < 10 or min(yt.sum(), len(yt) - yt.sum()) < MIN_PER_CLASS:
        return None
    leaf = max(5, min(20, len(yt) // 150))
    rf = RandomForestClassifier(n_estimators=150, max_depth=8, min_samples_leaf=leaf, monotonic_cst=[1, -1, 1, -1, 1, 0, 1], random_state=42).fit(Xt, yt)
    champ = float(roc_auc_score(yv, bundle["rf"].predict_proba(Xv)[:, 1]))
    chall = float(roc_auc_score(yv, rf.predict_proba(Xv)[:, 1]))
    return chall >= champ + AUTO_MARGIN, round(champ, 3), round(chall, 3)


def _notify_admins(title, message):
    for a in query("SELECT id FROM users WHERE role='admin' AND is_active=1") or []:
        execute("INSERT INTO notifications (user_id, title, message) VALUES (%s,%s,%s)", (a["id"], title, message))


def maybe_auto_train():
    """Called after each labelled decision. Trains a CANDIDATE once enough new labels exist. With ml_auto_activate the
    candidate goes live only if it clearly beats the live model on decisions it was not trained on (champion / challenger)."""
    if not cfg.get("ml_auto_retrain"):
        return
    X, y = feedback_data()
    last = query("SELECT samples FROM ml_models WHERE source='feedback' ORDER BY id DESC LIMIT 1", one=True)
    base = int(last["samples"]) if last else 0
    if len(y) - base < cfg.get("ml_auto_min_new"):
        return
    verdict = challenger_vs_champion(X, y) if cfg.get("ml_auto_activate") else None
    try:
        m = _train(X, y, "feedback", None, False, "Auto-trained candidate from reviewer decisions")
    except HTTPException:
        return
    if cfg.get("ml_auto_activate") and verdict and verdict[0]:
        from ml.train import set_active
        set_active(m["file_name"]); sync_registry()
        execute("UPDATE ml_models SET notes=%s WHERE id=%s", (f"Auto-activated: AUC {verdict[2]} vs previous {verdict[1]} on newest decisions", m["id"]))
        log_action(None, "ml_auto_activated", "ml_model", m["id"], f"{m['version']} challenger {verdict[2]} vs champion {verdict[1]}")
        _notify_admins("New ML model is live", f"Model {m['version']} was trained from {m['samples']} reviewer decisions and went live automatically (AUC {verdict[2]} vs {verdict[1]} for the previous model on the newest decisions). You can roll back on the ML Model page.")
        return
    why = ""
    if cfg.get("ml_auto_activate"):
        why = f" Not activated: {'not enough data to compare' if not verdict else f'AUC {verdict[2]} vs live {verdict[1]} on the newest decisions (needs +{AUTO_MARGIN})'}."
        execute("UPDATE ml_models SET notes=%s WHERE id=%s", ("Auto-trained candidate." + why, m["id"]))
    _notify_admins("New ML model candidate", f"Model {m['version']} was trained from {m['samples']} reviewer decisions (AUC {m['rf_auc']}).{why} Review it on the ML Model page.")


_auto_lock = threading.Lock()


def auto_train_in_background():
    """Never make a reviewer wait for training: run it in a background thread, one at a time."""
    def job():
        if not _auto_lock.acquire(blocking=False):
            return
        try:
            maybe_auto_train()
        except Exception:
            pass
        finally:
            _auto_lock.release()
    threading.Thread(target=job, daemon=True).start()


@router.get("/status")
def status(admin=perm):
    sync_registry()
    from ml.train import MIN_PER_CLASS, MIN_ROWS
    mp = _paths()
    models = query("""SELECT m.id, m.version, m.source, m.samples, m.fraud_share, m.rf_auc, m.lr_auc, m.precision_at_flag, m.recall_at_flag, m.metrics,
                      m.is_active, m.notes, m.created_at, u.full_name AS trained_by FROM ml_models m LEFT JOIN users u ON u.id=m.trained_by
                      ORDER BY m.id DESC""") or []
    for m in models:
        met = m.pop("metrics", None)
        met = json.loads(met) if isinstance(met, (str, bytes)) else (met or {})
        m["f1"] = met.get("f1_at_flag")
        m["accuracy"] = met.get("accuracy_at_flag")
        m["confusion"] = met.get("confusion")
    loaded = mp.load_model() is not None
    lab = query("""SELECT COUNT(*) AS n, COALESCE(SUM(c.fraud_label=1),0) AS fraud FROM policy_claims c
                   JOIN fraud_predictions f ON f.claim_id=c.id WHERE c.fraud_label IS NOT NULL AND f.features IS NOT NULL""", one=True)
    tot = query("SELECT COUNT(*) AS n FROM policy_claims", one=True)["n"]
    return {"loaded": loaded, "mode": "RandomForest + IsolationForest" if loaded else "Rule-based fallback",
            "active": next((m for m in models if m["is_active"]), None), "models": models,
            "data": {"labelled": int(lab["n"]), "fraud": int(lab["fraud"]), "genuine": int(lab["n"] - lab["fraud"]),
                     "claims_total": int(tot), "min_rows": MIN_ROWS, "min_per_class": MIN_PER_CLASS},
            "auto": {"enabled": bool(cfg.get("ml_auto_retrain")), "min_new": cfg.get("ml_auto_min_new"), "activate": bool(cfg.get("ml_auto_activate"))}}


@router.get("/monitor")
def monitor(admin=perm):
    levels = {r["risk_level"]: int(r["n"]) for r in query("SELECT risk_level, COUNT(*) AS n FROM fraud_predictions GROUP BY risk_level") or []}
    buckets = [0] * 10
    for r in query("SELECT risk_score FROM fraud_predictions") or []:
        buckets[min(int(r["risk_score"]) // 10, 9)] += 1
    avg = query("SELECT AVG(risk_score) AS a, COUNT(*) AS n FROM fraud_predictions", one=True)
    ver = query("SELECT COALESCE(model_version,'legacy') AS v, COUNT(*) AS n FROM fraud_predictions GROUP BY v") or []
    # how well did the flags match reviewer truth?
    rows = query("""SELECT f.risk_level, c.fraud_label FROM fraud_predictions f JOIN policy_claims c ON c.id=f.claim_id
                    WHERE c.fraud_label IS NOT NULL""") or []
    flagged = [r for r in rows if r["risk_level"] != "Low"]
    hit = [r for r in flagged if r["fraud_label"] == 1]
    fraud_all = [r for r in rows if r["fraud_label"] == 1]
    tp = len(hit); fp = len(flagged) - tp; fn = len(fraud_all) - tp; tn = len(rows) - tp - fp - fn
    prec = tp / (tp + fp) if (tp + fp) else None
    rec = tp / (tp + fn) if (tp + fn) else None
    f1 = round(2 * tp / (2 * tp + fp + fn), 2) if (2 * tp + fp + fn) else None
    return {"confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn}, "f1": f1,
            "accuracy": round((tp + tn) / len(rows), 2) if rows else None, "total": int(avg["n"]), "avg_score": round(float(avg["a"] or 0), 1), "levels": levels,
            "histogram": [{"range": f"{i*10}-{i*10+9 if i < 9 else 100}", "count": c} for i, c in enumerate(buckets)],
            "by_version": [{"version": v["v"], "count": int(v["n"])} for v in ver],
            "reviewed": len(rows),
            "precision": round(len(hit) / len(flagged), 2) if flagged else None,
            "recall": round(len(hit) / len(fraud_all), 2) if fraud_all else None}


@router.get("/forecast")
def forecast(admin=perm):
    """Predictive analytics: claims per month for the last 12 months and a linear-regression estimate for next month.
    This forecasts claim VOLUME only; it says nothing about fraud."""
    from datetime import date
    rows = query("SELECT DATE_FORMAT(created_at,'%Y-%m') AS m, COUNT(*) AS n FROM policy_claims GROUP BY m") or []
    have = {r["m"]: int(r["n"]) for r in rows}
    t = date.today(); y, mo = t.year, t.month
    months = []
    for _ in range(12):
        months.append(f"{y:04d}-{mo:02d}"); mo -= 1
        if mo == 0: y, mo = y - 1, 12
    months.reverse()
    series = [{"month": m, "claims": have.get(m, 0)} for m in months]
    while len(series) > 1 and series[0]["claims"] == 0:
        series.pop(0)                                   # ignore the empty months before the first claim
    ny, nm = (t.year + (t.month == 12), 1 if t.month == 12 else t.month + 1)
    out = {"series": series, "next_month": f"{ny:04d}-{nm:02d}", "estimate": None, "trend": None, "method": "Linear regression on monthly claim counts"}
    if len(series) >= 3 and sum(p["claims"] for p in series) >= 3:
        xs = np.arange(len(series)); ys = np.array([p["claims"] for p in series], dtype=float)
        slope, icpt = np.polyfit(xs, ys, 1)
        out["estimate"] = int(max(0, round(slope * len(series) + icpt)))
        out["trend"] = "rising" if slope > 0.2 else "falling" if slope < -0.2 else "steady"
    else:
        out["note"] = "Not enough history yet (needs claims in at least 3 months)."
    return out


class TrainIn(BaseModel):
    source: Literal["synthetic", "feedback"]
    activate: bool = False


@router.post("/train")
def train_model(d: TrainIn, admin=perm):
    if d.source == "synthetic":
        from ml.train import make_synthetic
        X, y = make_synthetic()
        note = "Computer-generated demo data"
    else:
        X, y = feedback_data()
        note = "Trained from reviewer decisions"
    return _train(X, y, d.source, admin, d.activate, note)


@router.post("/train-csv")
async def train_csv(file: UploadFile = File(...), blend_feedback: bool = Form(False), activate: bool = Form(False), admin=perm):
    from ml.data import parse_csv
    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(413, "CSV is larger than 20 MB")
    try:
        X, y, errors = await run_in_threadpool(parse_csv, raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise HTTPException(400, "File must be a UTF-8 CSV")
    except ValueError as e:
        raise HTTPException(400, str(e))
    n_csv = len(y)
    if blend_feedback:
        fx, fy = feedback_data()
        if len(fy):
            X, y = np.vstack([X, fx]), np.concatenate([y, fy])
    # training can take several seconds on big files: keep the server responsive for everybody else
    m = await run_in_threadpool(_train, X, y, "csv", admin, activate, f"Uploaded CSV ({n_csv} rows)" + (f" + {len(y) - n_csv} reviewer decisions" if blend_feedback else ""))
    m["skipped_rows"], m["row_errors"] = len(errors), errors
    return m


@router.post("/activate/{model_id}")
def activate(model_id: int, admin=perm):
    from ml.train import set_active
    row = query("SELECT id, version, file_name FROM ml_models WHERE id=%s", (model_id,), one=True)
    if not row:
        raise HTTPException(404, "Model not found")
    try:
        set_active(row["file_name"])
    except FileNotFoundError:
        raise HTTPException(410, "Model file is missing on the server")
    execute("UPDATE ml_models SET is_active = (id=%s)", (model_id,))
    log_action(admin["id"], "ml_activated", "ml_model", model_id, row["version"])
    return {"ok": True, "version": row["version"]}


@router.get("/template.csv")
def template(admin=perm):
    from ml.data import template_csv
    return PlainTextResponse(template_csv(), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=claimguard-training-template.csv"})


class SimIn(BaseModel):
    claim_amount: float = Field(gt=0, le=1e10)
    coverage_amount: float = Field(gt=0, le=1e10)
    policy_age_days: int = Field(ge=0, le=36500)
    prior_claims: int = Field(0, ge=0, le=100)
    days_since_last: Optional[int] = Field(None, ge=0, le=36500)
    insurer_verified: bool = True
    duplicate: bool = False
    policy_type: Literal["Life", "Health", "Vehicle", "Property"] = "Health"


@router.post("/simulate")
def simulate(d: SimIn, admin=perm):
    """What-if scorer using the ACTIVE model and live thresholds. Nothing is saved."""
    from ml.predict import TYPE_CODE, predict
    f = {"claim_ratio": min(d.claim_amount / d.coverage_amount, 1.0), "policy_age_days": d.policy_age_days,
         "prior_claims": d.prior_claims, "days_since_last": d.days_since_last if d.days_since_last is not None else 999,
         "company_unverified": 0 if d.insurer_verified else 1, "type_code": TYPE_CODE[d.policy_type], "duplicate": int(d.duplicate)}
    r = predict(f, {k: cfg.get(k) for k in ("risk_low_max", "risk_medium_max", "anomaly_bonus", "score_scale")})
    return {k: r[k] for k in ("score", "level", "reasons", "model_version")}
