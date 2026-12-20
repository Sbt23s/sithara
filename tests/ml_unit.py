"""ML + bill-check unit tests (no database, no server). Run from backend/:  PYTHONPATH=. python ../tests/ml_unit.py"""
import random
from datetime import date
from ml import predict as mp
from ml.predict import predict, level_for
from app.ocr import cross_check

R = []
def ok(n, c, x=""): R.append(("PASS " if c else "FAIL ") + n + ("" if c else " -> " + str(x)[:200]))
BASE = dict(claim_ratio=0.10, policy_age_days=700, prior_claims=0, days_since_last=999, company_unverified=0, type_code=1, duplicate=0)
sc = lambda **k: predict({**BASE, **k})
n = sc()
ok("normal claim is Low (<=30)", n["level"] == "Low" and n["score"] <= 30, n)
ok("duplicate raises risk by 20+ points", sc(duplicate=1)["score"] > n["score"] + 20, sc(duplicate=1))
ok("duplicate alone is at least Medium", sc(duplicate=1)["level"] != "Low", sc(duplicate=1))
ok("large + new + unverified is High", sc(claim_ratio=0.95, policy_age_days=5, company_unverified=1)["level"] == "High")
ok("worst case >= 71", sc(claim_ratio=0.95, policy_age_days=5, prior_claims=4, days_since_last=5, company_unverified=1, duplicate=1)["score"] >= 71)
ok("explanations given for flagged claim", len(sc(claim_ratio=0.95, policy_age_days=5)["reasons"]) >= 2)
ok("result carries features + model version", set(n) >= {"score", "level", "reasons", "anomaly", "features", "model_version"} and n["model_version"] not in (None, "rules"), n.get("model_version"))
def mono(name, vals, up):
    s = [sc(**{name: v})["score"] for v in vals]
    return all(a <= b for a, b in zip(s, s[1:])) if up else all(a >= b for a, b in zip(s, s[1:]))
ok("monotonic: claim_ratio", mono("claim_ratio", [0.05, 0.2, 0.4, 0.6, 0.8, 1.0], True))
ok("monotonic: prior_claims", mono("prior_claims", [0, 1, 2, 3, 5], True))
ok("monotonic: policy_age (older = safer)", mono("policy_age_days", [1, 30, 90, 300, 900], False))
ok("monotonic: days_since_last (longer = safer)", mono("days_since_last", [1, 10, 60, 200, 999], False))
random.seed(1); bad = 0
for _ in range(800):
    f = dict(claim_ratio=random.random(), policy_age_days=random.randint(0, 1500), prior_claims=random.randint(0, 6), days_since_last=random.choice([999, random.randint(0, 700)]),
             company_unverified=random.randint(0, 1), type_code=random.randint(0, 3), duplicate=random.randint(0, 1))
    r = predict(f)
    if not (0 <= r["score"] <= 100 and r["level"] == level_for(r["score"])): bad += 1
ok("800 random claims: score 0-100 and level matches", bad == 0, bad)
ok("garbage input does not crash", predict({}) ["level"] in ("Low", "Medium", "High") and predict({"claim_ratio": "x", "policy_age_days": None})["score"] >= 0)
c = predict({**BASE, "claim_ratio": 0.6}, {"risk_low_max": 5, "risk_medium_max": 40, "anomaly_bonus": 15, "score_scale": 200})
ok("limits setting changes level only", c["level"] != "Low" and c["score"] == predict({**BASE, "claim_ratio": 0.6})["score"], c)
ok("score scale setting changes score", predict({**BASE, "claim_ratio": 0.6}, {"score_scale": 100, "anomaly_bonus": 0, "risk_low_max": 30, "risk_medium_max": 70})["score"] < predict({**BASE, "claim_ratio": 0.6})["score"])
# fallback when no model exists
saved = (mp.ACTIVE_FILE, mp.MODEL_PATH, mp._bundle, mp._load_failed, mp._loaded_key)
mp.ACTIVE_FILE, mp.MODEL_PATH, mp._bundle, mp._load_failed, mp._loaded_key = "/nonexistent/a.txt", "/nonexistent/m.joblib", None, False, None
fb = predict({**BASE, "claim_ratio": 0.9, "policy_age_days": 5, "company_unverified": 1})
ok("rule-based fallback works without a model", 0 <= fb["score"] <= 100 and fb["model_version"] == "rules", fb)
mp.ACTIVE_FILE, mp.MODEL_PATH, mp._bundle, mp._load_failed, mp._loaded_key = saved
ok("model reloads after fallback test", predict(BASE)["model_version"] != "rules")
# bill cross-check
d = date(2026, 11, 12); doc = {"readable": True, "amount": 21525.0, "dates": ["2026-11-12"], "confidence": "high"}
f, m = cross_check(doc, 21000, d); ok("OCR: honest claim passes", not m and not f, f)
f, m = cross_check(doc, 80000, d); ok("OCR: inflated claim flagged", m and f, f)
f, m = cross_check(doc, 23000, d); ok("OCR: within 10% tolerance passes", not m, f)
f, m = cross_check({**doc, "dates": ["2025-01-01"]}, 21000, d); ok("OCR: far date noted", any("Dates" in x for x in f), f)
f, m = cross_check({"readable": False}, 5000, d); ok("OCR: unreadable noted, no penalty", not m and f, f)
print("\n".join(R)); print("FAIL", sum(x.startswith("FAIL") for x in R), "of", len(R))
