"""Phase 8 - policy document intelligence, duplicate invoice, AI insights, F1/confusion matrix, company history.
Run from backend/ against TEST DB + backend on 8769."""
import json, requests
from datetime import date, timedelta
from app.db import execute, query
B = "http://127.0.0.1:8769"; R = []; FX = "D:/Downloads-old/sithara/insurance-ai/tests/fixtures/"
def ok(n, c, x=""): R.append(("PASS " if c else "FAIL ") + n + ("" if c else " -> " + str(x)[:300]))
def login(e, p): return {"Authorization": "Bearer " + requests.post(B + "/auth/login", json={"email": e, "password": p}).json()["token"]}
for em, mob in (("p8a@t.com", "9876500081"), ("p8b@t.com", "9876500082")):
    requests.post(B + "/auth/register", json={"full_name": "P Eight " + em[2].upper(), "email": em, "mobile": mob, "password": "Test@1234"})
    execute("UPDATE users SET email_verified=1 WHERE email=%s", (em,))
H, H2, A, RV = login("p8a@t.com", "Test@1234"), login("p8b@t.com", "Test@1234"), login("admin@t.com", "Strong#Pass123"), login("rev@t.com", "Strong#Pass123")
t = date.today()

# ---- 1 policy document intelligence
before = query("SELECT COUNT(*) n FROM insurance_policies", one=True)["n"]
r = requests.post(B + "/policies/extract", headers=H, files={"document": ("p.pdf", open(FX + "policy_health.pdf", "rb"), "application/pdf")})
d = r.json()
ok("extract 200", r.status_code == 200, r.text)
ok("policy number", d.get("policy_number") == "SH-2026-778899", d)
ok("company matched", d.get("company_name", "").startswith("Star Health"), d.get("company_name"))
ok("type Health", d.get("policy_type") == "Health", d.get("policy_type"))
ok("premium 14500", d.get("premium_amount") == 14500, d.get("premium_amount"))
ok("coverage 500000", d.get("coverage_amount") == 500000, d.get("coverage_amount"))
ok("dates", d.get("start_date") == "2026-03-01" and d.get("end_date") == "2027-02-28", (d.get("start_date"), d.get("end_date")))
ok("holder + nominee", (d.get("holder_name") or "").startswith("Lakshmi") and (d.get("nominee") or "").startswith("Ravi"), (d.get("holder_name"), d.get("nominee")))
ok("frequency Yearly", d.get("premium_frequency") == "Yearly")
ok("nothing missing for full doc", d.get("missing") == [], d.get("missing"))
ok("extract does NOT write DB", query("SELECT COUNT(*) n FROM insurance_policies", one=True)["n"] == before)
d2 = requests.post(B + "/policies/extract", headers=H, files={"document": ("p.pdf", open(FX + "policy_vehicle_partial.pdf", "rb"), "application/pdf")}).json()
ok("vehicle: number found", d2.get("vehicle_number") == "TN 38 AB 1234", d2.get("vehicle_number"))
ok("vehicle: type", d2.get("policy_type") == "Vehicle", d2.get("policy_type"))
ok("partial: missing list has expiry, premium, coverage", all(x in d2["missing"] for x in ("Expiry date", "Premium amount", "Coverage / sum assured")), d2.get("missing"))
ok("extract needs login", requests.post(B + "/policies/extract", files={"document": ("p.pdf", b"%PDF-1.4", "application/pdf")}).status_code in (401, 403))
ok("extract rejects fake file", requests.post(B + "/policies/extract", headers=H, files={"document": ("p.pdf", open(FX + "fake.pdf", "rb"), "application/pdf")}).status_code == 400)
import os
ok("no temp files left", not [f for f in os.listdir("uploads") if f.startswith("tmp-")])

# ---- 2 duplicate invoice
mem = requests.post(B + "/family", headers=H, json={"full_name": "Lakshmi Devi", "relation": "Mother", "date_of_birth": "1960-01-01"}).json()["id"]
mem_self = requests.get(B + "/family", headers=H).json()[0]["id"]
def pol(hh, m, num, typ="Health", cov=900000, end=300, comp=2):
    return requests.post(B + "/policies", headers=hh, json=dict(member_id=m, company_id=comp, policy_type=typ, policy_number=num, start_date=str(t - timedelta(days=300)), end_date=str(t + timedelta(days=end)),
        premium_amount=1000, coverage_amount=cov, premium_frequency="Yearly", nominee=None, vehicle_number=None, property_address=None)).json()["id"]
P1 = pol(H, mem_self, "P8-A-1")
mem2 = requests.get(B + "/family", headers=H2).json()[0]["id"]; P2 = pol(H2, mem2, "P8-B-1")
def claim(hh, p, amt, inv=None, doc=None):
    data = dict(policy_id=p, claim_amount=amt, reason="Hospital treatment bill", incident_date=str(t - timedelta(days=2)))
    if inv: data["invoice_no"] = inv
    files = {"document": ("b.pdf", open(FX + doc, "rb"), "application/pdf")} if doc else None
    return requests.post(B + "/claims", headers=hh, data=data, files=files)
c1 = claim(H, P1, 1234, inv="inv-7001").json()["id"]
pts = lambda cid: query("SELECT risk_score s, reasons r FROM fraud_predictions WHERE claim_id=%s", (cid,), one=True)
ok("invoice stored normalised", query("SELECT invoice_no i FROM policy_claims WHERE id=%s", (c1,), one=True)["i"] == "INV-7001")
ok("first use: no duplicate reason", "already used" not in pts(c1)["r"])
c2 = claim(H, P1, 2345, inv=" INV-7001 ").json()["id"]
p2 = pts(c2)
ok("same invoice 2nd claim flagged with reason", f"Invoice INV-7001 already used in claim #{c1}" in p2["r"], p2["r"])
ok("penalty points added", p2["s"] >= pts(c1)["s"] + 25, (p2["s"], pts(c1)["s"]))
c3 = claim(H2, P2, 3456, inv="INV-7001").json()["id"]
ok("other customer reusing invoice also flagged", f"already used in claim #{c1}" in pts(c3)["r"])
c4 = claim(H, P1, 4567, inv="INV-7002").json()["id"]
ok("different invoice not flagged", "already used" not in pts(c4)["r"])
ca = claim(H, P1, 5000, doc="bill_inv.pdf").json()["id"]
ok("invoice read from document", query("SELECT invoice_no i FROM policy_claims WHERE id=%s", (ca,), one=True)["i"] == "INV-90417")
cb = claim(H2, P2, 5100, doc="bill_inv.pdf").json()["id"]
ok("document invoice duplicate detected", f"INV-90417 already used in claim #{ca}" in pts(cb)["r"], pts(cb)["r"])
det = requests.get(B + f"/admin/claims/{c2}", headers=RV).json()
ok("reviewer sees reason", any("already used" in x for x in (det.get("reasons") or [])), det.get("reasons"))
ok("customer never sees score/reasons", "risk_score" not in requests.get(B + f"/claims/{c2}", headers=H).text and "already used" not in requests.get(B + f"/claims/{c2}", headers=H).text)
ok("features unchanged (7)", len(json.loads(query("SELECT features f FROM fraud_predictions WHERE claim_id=%s", (c2,), one=True)["f"])) == 7)
requests.put(B + "/admin/settings", headers=A, json={"values": {"duplicate_invoice_points": 0}})
c5 = claim(H, P1, 777, inv="INV-7001").json()["id"]
ok("penalty setting 0 -> reason kept, no extra points", "already used" in pts(c5)["r"] and pts(c5)["s"] <= p2["s"] - 20, (pts(c5)["s"], p2["s"]))
requests.put(B + "/admin/settings", headers=A, json={"values": {"duplicate_invoice_points": 30}})
ok("setting out of range rejected", requests.put(B + "/admin/settings", headers=A, json={"values": {"duplicate_invoice_points": 99}}).status_code in (400, 422))

# ---- 3 insights
pol(H, mem, "P8-MOM-LIFE", "Life", 200000, end=20, comp=4)     # mother: Life only, low cover, expiring in 20 days, unverified co.
i = requests.get(B + "/insights/family", headers=H)
j = i.json(); titles = " | ".join(x["title"] for x in j["items"])
ok("insights 200", i.status_code == 200, i.text)
ok("mother has no Health cover", "Lakshmi Devi (Mother) has no active Health cover" in titles, titles)
ok("self has no Life cover", "(Self)" in titles and "no active Life cover" in titles or "no active Life cover" in titles, titles)
ok("low life cover flagged", any(x["category"] == "Low cover" for x in j["items"]))
ok("renewal <=30 days flagged", any(x["category"] == "Renewal" and "P8-MOM-LIFE" in x["title"] for x in j["items"]))
ok("unverified company flagged", any(x["category"] == "Company" for x in j["items"]))
ok("claim stats present", j["claims"]["n"] >= 4 and "approved_amount" in j["claims"])
ok("score 0-100 + note on limits", 0 <= j["score"] <= 100 and "not compared" in j["note"])
ok("sorted high first", [x["severity"] for x in j["items"]][0] == "high")
ok("isolated per customer", "Lakshmi" not in json.dumps(requests.get(B + "/insights/family", headers=H2).json()))
pdf = requests.get(B + "/reports/family-insights.pdf", headers=H)
ok("insights PDF", pdf.status_code == 200 and pdf.content[:4] == b"%PDF" and len(pdf.content) > 1500, pdf.status_code)
ok("insights needs login", requests.get(B + "/insights/family").status_code in (401, 403))
mem_new = requests.post(B + "/family", headers=H2, json={"full_name": "Tiny Kid", "relation": "Son", "date_of_birth": "2020-01-01"}).json()["id"]
ok("child not asked for Life cover", not any("Tiny Kid" in x["title"] and "Life" in x["title"] for x in requests.get(B + "/insights/family", headers=H2).json()["items"]))

# ---- 4 F1 / confusion matrix
S = requests.get(B + "/admin/ml/status", headers=A).json(); m0 = S["models"][-1]
ok("status has f1 per model", m0.get("f1") is not None, m0)
ok("status has confusion matrix", set((m0.get("confusion") or {}).keys()) == {"tn", "fp", "fn", "tp"}, m0.get("confusion"))
cf = m0["confusion"]; ok("confusion sums to test rows", sum(cf.values()) > 100, cf)
if cf["tp"]:
    pr, rc = m0["precision_at_flag"], m0["recall_at_flag"]; ok("f1 consistent with precision/recall", abs(m0["f1"] - 2 * pr * rc / (pr + rc)) < 0.01, (m0["f1"], pr, rc))
rv = lambda cid, st, lab=None: requests.patch(B + f"/admin/claims/{cid}/decision", headers=RV, json={"status": st, "reviewer_note": "checked bills ok", **({"fraud_label": lab} if lab is not None else {})})
mon0 = requests.get(B + "/admin/ml/monitor", headers=A).json()
ok("monitor has confusion + f1 keys", "confusion" in mon0 and "f1" in mon0, mon0.keys())
# force known flags: claim c2 flagged (reviewer: fraud) ; c1 low (reviewer: genuine)
execute("UPDATE fraud_predictions SET risk_level='High' WHERE claim_id=%s", (c2,)); execute("UPDATE fraud_predictions SET risk_level='Low' WHERE claim_id IN (%s,%s)", (c1, c4))
execute("UPDATE fraud_predictions SET risk_level='High' WHERE claim_id=%s", (c3,))
rv(c2, "Rejected", True); rv(c1, "Approved"); rv(c4, "Rejected", True); rv(c3, "Rejected", False)
mon = requests.get(B + "/admin/ml/monitor", headers=A).json(); cm = mon["confusion"]
ok("live matrix tp=1 fp=1 fn=1 tn=1", cm == {"tp": 1, "fp": 1, "fn": 1, "tn": 1}, cm)
ok("live f1 = 0.5", mon["f1"] == 0.5, mon["f1"]); ok("live accuracy 0.5", mon["accuracy"] == 0.5)
ok("matrix needs admin", requests.get(B + "/admin/ml/monitor", headers=H).status_code in (401, 403))

# ---- 5 company history
cid = 4
h0 = requests.get(B + f"/admin/companies/{cid}/history", headers=A).json()
r = requests.patch(B + f"/admin/companies/{cid}/verification", headers=A, json={"verification_status": "Verified", "registration_no": "IRDAI-999", "notes": "Checked on IRDAI site"})
ok("verify ok", r.status_code == 200, r.text)
h = requests.get(B + f"/admin/companies/{cid}/history", headers=A).json()
ok("history row added", len(h) == len(h0) + 1 and h[0]["status"] == "Verified" and h[0]["registration_number"] == "IRDAI-999", h[:1])
ok("history records who + reason + previous", h[0]["changed_by"] and h[0]["reason"] == "Checked on IRDAI site" and h[0]["previous_status"], h[0])
requests.patch(B + f"/admin/companies/{cid}/verification", headers=A, json={"verification_status": "Unverified", "notes": "Licence suspended"})
h = requests.get(B + f"/admin/companies/{cid}/history", headers=A).json()
ok("newest first, 2 rows", len(h) == len(h0) + 2 and h[0]["status"] == "Unverified")
ok("failed verify (no reg no) writes no history", (requests.patch(B + "/admin/companies/5/verification", headers=A, json={"verification_status": "Verified"}).status_code == 400) and len(requests.get(B + "/admin/companies/5/history", headers=A).json()) == 0)
requests.patch(B + f"/admin/companies/{cid}/verification", headers=A, json={"verification_status": "Verified", "registration_no": "IRDAI-999"})
L = {c["id"]: c for c in requests.get(B + "/admin/companies", headers=A).json()}
ok("list shows last verified at + by", L[cid]["last_verified_at"] and L[cid]["last_verified_by"], L[cid])
ok("fresh verification: no re-check due", L[cid]["recheck_due"] is False)
execute("UPDATE company_verification_history SET changed_at = NOW() - INTERVAL 200 DAY WHERE company_id=%s", (cid,))
L = {c["id"]: c for c in requests.get(B + "/admin/companies", headers=A).json()}
ok("stale (200d > 180d) -> re-check due", L[cid]["recheck_due"] is True)
ok("history 404 unknown company", requests.get(B + "/admin/companies/99999/history", headers=A).status_code == 404)
ok("history admin only", requests.get(B + f"/admin/companies/{cid}/history", headers=RV).status_code in (401, 403) and requests.get(B + f"/admin/companies/{cid}/history", headers=H).status_code in (401, 403))

# ---- 6 extra AI modules: explainability, NLP, file hash, forecast, missing details
cx = pts(c2); import json as _j
det2 = requests.get(B + f"/admin/claims/{c2}", headers=RV).json()
ok("reviewer gets feature contributions", isinstance(det2.get("contributions"), list) and len(det2["contributions"]) >= 4, det2.get("contributions"))
ok("contributions have label+points", all({"label", "points"} <= set(x) for x in det2["contributions"]))
ok("customer never sees contributions", "contributions" not in requests.get(B + f"/claims/{c2}", headers=H).text)
r = requests.post(B + "/claims", headers=H, data=dict(policy_id=P1, claim_amount=900, reason="My car met with an accident, front bumper and headlight damaged", incident_date=str(t - timedelta(days=3))))
cn = r.json()["id"]
ok("NLP: vehicle text on Health policy flagged", "Description check: Description looks like a Vehicle claim but the policy is Health" in pts(cn)["r"], pts(cn)["r"])
cs = requests.post(B + "/claims", headers=H, data=dict(policy_id=P1, claim_amount=901, reason="Hospital treatment for fever, admitted two days", incident_date=str(t - timedelta(days=3)))).json()["id"]
ok("NLP: matching text not flagged", "Description check" not in pts(cs)["r"])
from app import nlp
a = nlp.analyze_description("My car met with an accident on 10 December 2026. The front bumper and headlight were damaged.", "Vehicle")
ok("NLP extracts incident/parts/date", a["incident_type"] == "Vehicle accident" and "front bumper" in a["parts"] and "headlight" in a["parts"] and "2026-12-10" in a["dates"], a)
fx = open(FX + "bill_inv.pdf", "rb").read()
f1 = requests.post(B + "/claims", headers=H, data=dict(policy_id=P1, claim_amount=600, reason="Hospital bill claim", incident_date=str(t - timedelta(days=2)), invoice_no="INV-FH-1"), files={"document": ("b.pdf", fx, "application/pdf")}).json()["id"]
f2 = requests.post(B + "/claims", headers=H2, data=dict(policy_id=P2, claim_amount=650, reason="Hospital bill claim", incident_date=str(t - timedelta(days=2)), invoice_no="INV-FH-2"), files={"document": ("b.pdf", fx, "application/pdf")}).json()["id"]
ok("same file re-uploaded detected by hash", "same document file was already uploaded in claim #" in pts(f2)["r"], pts(f2)["r"])
fc = requests.get(B + "/admin/ml/forecast", headers=A).json()
ok("forecast has series + method", len(fc["series"]) >= 1 and "Linear regression" in fc["method"], fc)
ok("forecast estimate or clear note", fc["estimate"] is not None or "Not enough" in fc.get("note", ""))
ok("forecast admin only", requests.get(B + "/admin/ml/forecast", headers=H).status_code in (401, 403))
pol(H, mem, "P8-MOM-LIFE2", "Life", 2000000, end=200, comp=1)
titles = " | ".join(x["title"] for x in requests.get(B + "/insights/family", headers=H).json()["items"])
ok("missing nominee on Life flagged", "Nominee missing" in titles, titles)
print("\n".join(R[-14:])); print(f"{sum(x.startswith('PASS') for x in R)}/{len(R)}")
