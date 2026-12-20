"""Demo data on a TEST database (backend on :8769): a customer family, 5 policies, 5 claims, reviewer decisions."""
import os, sys, requests
from datetime import date, timedelta
from app.db import execute
B = "http://localhost:8769"; D = os.path.join(os.path.dirname(__file__), "..", "fixtures") + os.sep
t = date.today(); iso = str
def login(e, p): return {"Authorization": "Bearer " + requests.post(B + "/auth/login", json={"email": e, "password": p}).json()["token"]}
requests.post(B + "/auth/register", json={"full_name": "Ravi Kumar", "email": "ravi@test.com", "mobile": "9876500001", "password": "Test@1234"})
execute("UPDATE users SET email_verified=1 WHERE email='ravi@test.com'")
H = login("ravi@test.com", "Test@1234"); RV = login("rev@t.com", "Strong#Pass123")
post = lambda p, j, h=H: requests.post(B + p, json=j, headers=h)
for n, r, d in [("Meena Kumar", "Mother", "1958-04-12"), ("Arun Kumar", "Son", "2015-08-21"), ("Priya Ravi", "Spouse", "1990-02-03")]:
    post("/family", {"full_name": n, "relation": r, "date_of_birth": d})
mem = {m["relation"]: m["id"] for m in requests.get(B + "/family", headers=H).json()}
def pol(**k):
    base = dict(premium_frequency="Yearly", nominee=None, vehicle_number=None, property_address=None); base.update(k)
    r = post("/policies", base); assert r.status_code == 201, (k, r.text); return r.json()["id"]
P = {}
P["health"] = pol(member_id=mem["Self"], company_id=2, policy_type="Health", policy_number="HLT-1001", start_date=iso(t - timedelta(days=400)), end_date=iso(t + timedelta(days=330)), premium_amount=12000, coverage_amount=500000, premium_frequency="Quarterly")
P["life"] = pol(member_id=mem["Self"], company_id=1, policy_type="Life", policy_number="LIF-2001", start_date="2020-06-01", end_date="2045-06-01", premium_amount=25000, coverage_amount=2000000, nominee="Priya Ravi")
P["veh"] = pol(member_id=mem["Self"], company_id=3, policy_type="Vehicle", policy_number="VEH-3001", start_date=iso(t - timedelta(days=350)), end_date=iso(t + timedelta(days=15)), premium_amount=8000, coverage_amount=600000, vehicle_number="TN01AB1234")
P["mom"] = pol(member_id=mem["Mother"], company_id=4, policy_type="Health", policy_number="HLT-4001", start_date=iso(t - timedelta(days=200)), end_date=iso(t + timedelta(days=165)), premium_amount=9000, coverage_amount=300000, premium_frequency="Half-yearly")
P["prop"] = pol(member_id=mem["Self"], company_id=5, policy_type="Property", policy_number="PRP-5001", start_date=iso(t - timedelta(days=12)), end_date=iso(t + timedelta(days=720)), premium_amount=15000, coverage_amount=2000000, property_address="12, Lake View Road, Chennai")
for d in (t - timedelta(days=395), t - timedelta(days=300), t - timedelta(days=205)): post("/payments", {"policy_id": P["health"], "amount": 12000, "paid_on": iso(d), "method": "UPI"})
def claim(pid, amount, day, reason, f=None):
    files = {"document": (f, open(D + f, "rb"))} if f else None
    r = requests.post(B + "/claims", headers=H, data=dict(policy_id=pid, claim_amount=amount, reason=reason, incident_date=iso(day)), files=files); assert r.status_code == 201, r.text; return r.json()["id"]
C = {}
C["low"] = claim(P["health"], 21000, date(2026, 11, 12), "Hospital treatment: room and medicines", "bill_img.png")
C["mismatch"] = claim(P["mom"], 80000, date(2026, 11, 12), "Hospital treatment and room charges", "bill_scan.pdf")
C["high"] = claim(P["prop"], 1900000, t - timedelta(days=3), "Fire damage to the house and furniture")
C["dup"] = claim(P["veh"], 45000, t - timedelta(days=20), "Accident repair at authorised workshop")
C["dup2"] = claim(P["veh"], 45000, t - timedelta(days=18), "Accident repair bill re-submitted")
dec = lambda cid, st, note, lab=None: requests.patch(B + f"/admin/claims/{cid}/decision", json={"status": st, "reviewer_note": note, "fraud_label": lab}, headers=RV)
dec(C["low"], "Approved", "Hospital bill verified against invoice INV-20481.")
dec(C["dup2"], "Rejected", "Duplicate of claim already filed for the same repair.", True)
print("demo ok", C)
