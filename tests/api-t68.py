"""Phase 6.8 - ML management API tests. Run from backend/ with PYTHONPATH=. against a TEST database
(DB_NAME=insurance_ai_test, ML_MODELS_DIR=<temp copy>) and a backend on port 8769."""
import json, os, sys, requests
import numpy as np
from datetime import date, timedelta
from app.db import execute, query
from ml.train import make_synthetic
from ml.predict import FEATURES
B = "http://127.0.0.1:8769"; R = []
PUB = os.environ["PUBLIC_CSV"]
def ok(n, c, x=""): R.append(("PASS " if c else "FAIL ") + n + ("" if c else " -> " + str(x)[:300]))
def login(e, p): return {"Authorization": "Bearer " + requests.post(B + "/auth/login", json={"email": e, "password": p}).json()["token"]}
requests.post(B + "/auth/register", json={"full_name": "Ml Cust", "email": "ml@t.com", "mobile": "9876500009", "password": "Test@1234"})
execute("UPDATE users SET email_verified=1 WHERE email='ml@t.com'")
H, A, RV = login("ml@t.com", "Test@1234"), login("admin@t.com", "Strong#Pass123"), login("rev@t.com", "Strong#Pass123")
t = date.today()
mem = requests.get(B + "/family", headers=H).json()[0]["id"]
def pol(no, cover, start):
    r = requests.post(B + "/policies", headers=H, json=dict(member_id=mem, company_id=1, policy_type="Health", policy_number=no, start_date=str(start),
        end_date=str(t + timedelta(days=300)), premium_amount=1000, coverage_amount=cover, premium_frequency="Yearly", nominee=None, vehicle_number=None, property_address=None))
    assert r.status_code == 201, r.text; return r.json()["id"]
P1 = pol("ML-1", 500000, t - timedelta(days=300)); P2 = pol("ML-2", 900000, t - timedelta(days=5))
def claim(pid, amt, day):
    r = requests.post(B + "/claims", headers=H, data=dict(policy_id=pid, claim_amount=amt, reason="Hospital treatment and medicines", incident_date=str(day)))
    assert r.status_code == 201, r.text; return r.json()["id"]
c1 = claim(P1, 20000, t - timedelta(days=3)); c2 = claim(P2, 800000, t - timedelta(days=1)); c3 = claim(P1, 21000, t - timedelta(days=2)); c4 = claim(P1, 22000, t - timedelta(days=1))
fp = query("SELECT features, model_version, risk_level FROM fraud_predictions WHERE claim_id=%s", (c1,), one=True)
ft = json.loads(fp["features"]) if isinstance(fp["features"], str) else fp["features"]
ok("features stored at submission", set(ft) == set(FEATURES), ft)
ok("model version stored", fp["model_version"] == "v1", fp)

# ---- reviewer labels
d = lambda c, j: requests.patch(B + f"/admin/claims/{c}/decision", headers=RV, json=j)
ok("reject without fraud choice -> 400", d(c2, {"status": "Rejected", "reviewer_note": "Looks wrong to me"}).status_code == 400)
ok("approve -> label 0", d(c1, {"status": "Approved", "reviewer_note": "Verified bill"}).status_code == 200 and query("SELECT fraud_label l FROM policy_claims WHERE id=%s", (c1,), one=True)["l"] == 0)
ok("reject as fraud -> label 1", d(c2, {"status": "Rejected", "reviewer_note": "Fake invoice found", "fraud_label": True}).status_code == 200 and query("SELECT fraud_label l FROM policy_claims WHERE id=%s", (c2,), one=True)["l"] == 1)
ok("reject other reason -> label 0", d(c3, {"status": "Rejected", "reviewer_note": "Policy lapsed on date", "fraud_label": False}).status_code == 200 and query("SELECT fraud_label l FROM policy_claims WHERE id=%s", (c3,), one=True)["l"] == 0)
d(c4, {"status": "Under Review", "reviewer_note": ""})
ok("under review -> no label", query("SELECT fraud_label l FROM policy_claims WHERE id=%s", (c4,), one=True)["l"] is None)

# ---- RBAC
for name, h in (("customer", H), ("reviewer", RV)):
    ok(f"{name} blocked from ml status", requests.get(B + "/admin/ml/status", headers=h).status_code == 403)
    ok(f"{name} blocked from simulate", requests.post(B + "/admin/ml/simulate", headers=h, json={"claim_amount": 1, "coverage_amount": 2, "policy_age_days": 1}).status_code == 403)
ok("anonymous blocked", requests.get(B + "/admin/ml/status").status_code == 401)

# ---- status / registry
s = requests.get(B + "/admin/ml/status", headers=A).json()
ok("status: v1 live", s["loaded"] and s["active"]["version"] == "v1" and len(s["models"]) == 1, s)
ok("status: labelled counts", s["data"]["labelled"] == 3 and s["data"]["fraud"] == 1, s["data"])
ok("feedback train refused when too little data", requests.post(B + "/admin/ml/train", headers=A, json={"source": "feedback"}).status_code == 400)

# ---- bulk reviewer history (300 labelled claims from realistic synthetic patterns)
X, y = make_synthetic(7, 500)
for xi, yi in zip(X, y):
    cid = execute("INSERT INTO policy_claims (policy_id, claim_amount, reason, incident_date, status, fraud_label) VALUES (%s,10,'bulk','2026-01-01','Approved',%s)", (P1, int(yi)))
    execute("INSERT INTO fraud_predictions (claim_id, risk_score, risk_level, anomaly_flag, reasons, features, model_version) VALUES (%s,%s,%s,0,'[]',%s,'v1')",
            (cid, 80 if yi else 10, "High" if yi else "Low", json.dumps(dict(zip(FEATURES, map(float, xi))))))
r = requests.post(B + "/admin/ml/train", headers=A, json={"source": "feedback"}); m = r.json()
ok("train from reviewer decisions", r.status_code == 200 and m["version"] == "v2" and m["samples"] >= 400 and m["rf_auc"] > 0.6, m)
s = requests.get(B + "/admin/ml/status", headers=A).json()
ok("candidate saved, v1 still live", s["active"]["version"] == "v1" and len(s["models"]) == 2)
hi = dict(claim_amount=900000, coverage_amount=1000000, policy_age_days=5, prior_claims=3, days_since_last=5, insurer_verified=False, duplicate=True, policy_type="Property")
lo = dict(claim_amount=10000, coverage_amount=1000000, policy_age_days=900, prior_claims=0, insurer_verified=True, policy_type="Health")
sm = lambda j: requests.post(B + "/admin/ml/simulate", headers=A, json=j).json()
a_hi, a_lo = sm(hi), sm(lo)
ok("simulate on v1: high >=71, low Low", a_hi["level"] == "High" and a_lo["level"] == "Low" and a_hi["model_version"] == "v1", (a_hi, a_lo))
vid = [x for x in s["models"] if x["version"] == "v2"][0]["id"]
ok("activate v2", requests.post(B + f"/admin/ml/activate/{vid}", headers=A).status_code == 200)
b_hi = sm(hi)
ok("live switch: scoring now uses v2 (no restart)", b_hi["model_version"] == "v2" and sm(lo)["level"] == "Low" and b_hi["score"] >= 50, b_hi)
c5 = claim(P1, 30000, t)
ok("new claim stamped with v2", query("SELECT model_version v FROM fraud_predictions WHERE claim_id=%s", (c5,), one=True)["v"] == "v2")
s = requests.get(B + "/admin/ml/status", headers=A).json()
ok("only one live", sum(1 for x in s["models"] if x["is_active"]) == 1 and s["active"]["version"] == "v2")
v1 = [x for x in s["models"] if x["version"] == "v1"][0]["id"]
ok("rollback to v1", requests.post(B + f"/admin/ml/activate/{v1}", headers=A).status_code == 200 and sm(hi)["model_version"] == "v1")
ok("activate unknown -> 404", requests.post(B + "/admin/ml/activate/99999", headers=A).status_code == 404)

# ---- CSV
tpl = requests.get(B + "/admin/ml/template.csv", headers=A)
ok("template csv", tpl.status_code == 200 and tpl.text.startswith("claim_amount,coverage_amount"), tpl.text[:60])
up = lambda content, **f: requests.post(B + "/admin/ml/train-csv", headers=A, files={"file": ("x.csv", content, "text/csv")}, data=f)
r = up(open(PUB, "rb").read()); m = r.json()
ok("train from real public-format CSV (1000 rows)", r.status_code == 200 and m["samples"] == 1000 and m["version"] == "v3" and "importance" in m, r.text[:200])
s = requests.get(B + "/admin/ml/status", headers=A).json()
ok("csv model is candidate (v1 live)", s["active"]["version"] == "v1")
ok("missing columns -> 400", up("a,b\n1,2\n").status_code == 400)
ok("too few rows -> 400", up(tpl.text).status_code == 400)
bad = tpl.text.splitlines()[0] + "\n" + "\n".join(["abc,1,2020-01-01,2020-02-01,0,,1,Health,0,0"] * 3) + "\n" + open(PUB).read().split("\n", 1)[1]
r = up(bad, blend_feedback="true", activate="true")
ok("bad rows skipped + reported, blend + activate", r.status_code == 200 and r.json()["skipped_rows"] == 3 and r.json()["samples"] > 1000 and sm(lo)["model_version"] == "v4", r.text[:200])
ok("non-utf8 -> 400", up(b"\xff\xfe\x00bad").status_code == 400)
requests.post(B + f"/admin/ml/activate/{v1}", headers=A)

# ---- simulate validation
ok("simulate rejects negative", requests.post(B + "/admin/ml/simulate", headers=A, json={**lo, "claim_amount": -5}).status_code == 422)
ok("simulate rejects bad type", requests.post(B + "/admin/ml/simulate", headers=A, json={**lo, "policy_type": "Boat"}).status_code == 422)
ok("simulate saves nothing", query("SELECT COUNT(*) n FROM policy_claims", one=True)["n"] == 4 + 500 + 1)

# ---- monitor
mo = requests.get(B + "/admin/ml/monitor", headers=A).json()
ok("monitor structure", len(mo["histogram"]) == 10 and mo["total"] >= 405 and mo["precision"] is not None and mo["recall"] is not None and mo["by_version"], mo)

# ---- auto-train
r = requests.put(B + "/admin/settings", headers=A, json={"values": {"ml_auto_retrain": True, "ml_auto_min_new": 10}}); ok("enable auto-train", r.status_code == 200, r.text)
before = len(requests.get(B + "/admin/ml/status", headers=A).json()["models"])
for i in range(12):
    cid = execute("INSERT INTO policy_claims (policy_id, claim_amount, reason, incident_date, status, fraud_label) VALUES (%s,10,'bulk2','2026-01-01','Approved',%s)", (P1, i % 2))
    execute("INSERT INTO fraud_predictions (claim_id, risk_score, risk_level, anomaly_flag, reasons, features, model_version) VALUES (%s,50,'Medium',0,'[]',%s,'v1')", (cid, json.dumps(dict(zip(FEATURES, map(float, X[i]))))))
c6 = claim(P1, 5000, t); d(c6, {"status": "Approved", "reviewer_note": "ok bill"})
import time
for _ in range(40):   # auto-train runs in the background; the decision itself must not wait for it
    s = requests.get(B + "/admin/ml/status", headers=A).json()
    if len(s["models"]) > before: break
    time.sleep(1)
ok("auto-train made a candidate, did NOT activate", len(s["models"]) == before + 1 and s["active"]["version"] == "v1", [m["version"] for m in s["models"]])
ok("admin notified of candidate", query("SELECT COUNT(*) n FROM notifications WHERE title='New ML model candidate'", one=True)["n"] >= 1)
n = len(s["models"]); c7 = claim(P1, 5100, t); d(c7, {"status": "Approved", "reviewer_note": "ok bill"})
ok("no retrain storm (needs 10 more)", len(requests.get(B + "/admin/ml/status", headers=A).json()["models"]) == n)
ok("audit log has ml actions", "ml_activated" in str(requests.get(B + "/admin/audit-logs?limit=200", headers=A).json()) and "ml_trained" in str(requests.get(B + "/admin/audit-logs?limit=200", headers=A).json()))
ok("claim detail shows model version", requests.get(B + f"/admin/claims/{c5}", headers=RV).json().get("model_version") == "v2")
# server stays responsive while a big CSV trains
import threading
res = {}
def big(): res["r"] = requests.post(B + "/admin/ml/train-csv", headers=A, files={"file": ("x.csv", open(PUB, "rb").read(), "text/csv")})
th = threading.Thread(target=big); th.start(); time.sleep(0.3)
lat = []
for _ in range(5):
    t0 = time.time(); requests.get("http://127.0.0.1:8769/health"); lat.append(time.time() - t0); time.sleep(0.2)
th.join()
ok("server responsive during training (max health latency < 1s)", max(lat) < 1.0 and res["r"].status_code == 200, lat)
print("\n".join(R)); print("FAIL", sum(x.startswith("FAIL") for x in R), "of", len(R))
