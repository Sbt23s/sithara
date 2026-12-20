"""Phase 6.9 - champion/challenger auto-activation. Run from backend/ against the TEST DB + backend on 8769 (127.0.0.1)."""
import json, time, requests, numpy as np
from datetime import date, timedelta
from app.db import execute, query
from ml.train import make_synthetic
from ml.predict import FEATURES
B = "http://127.0.0.1:8769"; R = []
def ok(n, c, x=""): R.append(("PASS " if c else "FAIL ") + n + ("" if c else " -> " + str(x)[:300]))
def login(e, p): return {"Authorization": "Bearer " + requests.post(B + "/auth/login", json={"email": e, "password": p}).json()["token"]}
requests.post(B + "/auth/register", json={"full_name": "Auto Cust", "email": "auto@t.com", "mobile": "9876500019", "password": "Test@1234"})
execute("UPDATE users SET email_verified=1 WHERE email='auto@t.com'")
H, A, RV = login("auto@t.com", "Test@1234"), login("admin@t.com", "Strong#Pass123"), login("rev@t.com", "Strong#Pass123")
t = date.today(); mem = requests.get(B + "/family", headers=H).json()[0]["id"]
P = requests.post(B + "/policies", headers=H, json=dict(member_id=mem, company_id=1, policy_type="Health", policy_number="AUTO-1", start_date=str(t - timedelta(days=300)), end_date=str(t + timedelta(days=300)),
    premium_amount=1000, coverage_amount=900000, premium_frequency="Yearly", nominee=None, vehicle_number=None, property_address=None)).json()["id"]
models = lambda: requests.get(B + "/admin/ml/status", headers=A).json()
def bulk(X, y):
    for xi, yi in zip(X, y):
        c = execute("INSERT INTO policy_claims (policy_id, claim_amount, reason, incident_date, status, fraud_label) VALUES (%s,10,'bulk','2026-01-01','Approved',%s)", (P, int(yi)))
        execute("INSERT INTO fraud_predictions (claim_id, risk_score, risk_level, anomaly_flag, reasons, features, model_version) VALUES (%s,50,'Medium',0,'[]',%s,'v1')", (c, json.dumps(dict(zip(FEATURES, map(float, xi))))))
def decide_one(i):
    r = requests.post(B + "/claims", headers=H, data=dict(policy_id=P, claim_amount=1000 + i, reason="Routine treatment", incident_date=str(t - timedelta(days=1))))
    assert r.status_code == 201, r.text
    requests.patch(B + f"/admin/claims/{r.json()['id']}/decision", headers=RV, json={"status": "Approved", "reviewer_note": "ok bill"})
def wait(cond, secs=60):
    for _ in range(secs):
        s = models()
        if cond(s): return s
        time.sleep(1)
    return models()
requests.put(B + "/admin/settings", headers=A, json={"values": {"ml_auto_retrain": True, "ml_auto_activate": True, "ml_auto_min_new": 10}})
# A: new labelled data that looks like what the live model already knows -> must NOT be promoted
X, y = make_synthetic(21, 700); bulk(X, y); decide_one(1)
s = wait(lambda s: len(s["models"]) >= 2)
ok("A: candidate trained automatically", len(s["models"]) == 2, [m["version"] for m in s["models"]])
ok("A: live model NOT replaced (not clearly better)", s["active"]["version"] == "v1", s["active"])
ok("A: reason recorded", "Not activated" in (s["models"][0]["notes"] or ""), s["models"][0]["notes"])
ok("A: admin notified (candidate)", query("SELECT COUNT(*) n FROM notifications WHERE title='New ML model candidate'", one=True)["n"] >= 1)
# B: reviewers' reality differs from what v1 learned (type of policy matters a lot) -> challenger must win and go live
rng = np.random.default_rng(5); X2, _ = make_synthetic(22, 1500)
y2 = (rng.random(len(X2)) < np.where(X2[:, FEATURES.index("type_code")] == 3, 0.55, 0.03)).astype(int)
bulk(X2, y2); decide_one(2)
s = wait(lambda s: s["active"] and s["active"]["version"] != "v1", 90)
ok("B: better model went live by itself", s["active"]["version"] != "v1" and s["active"]["source"] == "feedback", s["active"])
ok("B: note shows the comparison", "Auto-activated" in (s["active"]["notes"] or ""), s["active"]["notes"])
ok("B: admin told it is live", query("SELECT COUNT(*) n FROM notifications WHERE title='New ML model is live'", one=True)["n"] >= 1)
ok("B: audit log has ml_auto_activated", "ml_auto_activated" in str(requests.get(B + "/admin/audit-logs?limit=200", headers=A).json()))
live = s["active"]["version"]
r = requests.post(B + "/claims", headers=H, data=dict(policy_id=P, claim_amount=2000, reason="Another routine claim", incident_date=str(t - timedelta(days=1))))
ok("B: next claim scored by the new live model", query("SELECT model_version v FROM fraud_predictions WHERE claim_id=%s", (r.json()["id"],), one=True)["v"] == live)
v1 = [m for m in s["models"] if m["version"] == "v1"][0]["id"]
ok("B: rollback to v1 still works", requests.post(B + f"/admin/ml/activate/{v1}", headers=A).status_code == 200 and models()["active"]["version"] == "v1")
# C: auto-activate off -> never promotes
requests.put(B + "/admin/settings", headers=A, json={"values": {"ml_auto_activate": False}})
bulk(*make_synthetic(23, 30)); decide_one(3); time.sleep(8)
ok("C: with auto-activate OFF the live model is untouched", models()["active"]["version"] == "v1")
print("\n".join(R)); print("FAIL", sum(x.startswith("FAIL") for x in R), "of", len(R))
