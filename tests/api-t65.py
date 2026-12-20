import requests, sys
sys.path.insert(0,'.')
from datetime import date, timedelta
B="http://127.0.0.1:8769"; R=[]; D=r"D:\Downloads-old\sithara\insurance-ai\tests\fixtures\\"
def ok(n,c,x=""): R.append(("PASS " if c else "FAIL ")+n+("" if c else " -> "+str(x)))
def login(e,p): return {"Authorization":"Bearer "+requests.post(B+"/auth/login",json={"email":e,"password":p}).json()["token"]}
H=login("mail@t.com","New@12345"); A=login("admin@t.com","Strong#Pass123"); RV=login("rev@t.com","Strong#Pass123")
mem=requests.get(B+"/family",headers=H).json()[0]["id"]
pid=requests.post(B+"/policies",headers=H,json=dict(member_id=mem,company_id=2,policy_type="Health",policy_number="OCR-1",start_date="2026-01-01",end_date="2027-12-31",premium_amount=500,coverage_amount=900000,premium_frequency="Yearly")).json()["id"]
def up(n): return {"document":(n,open(D+n,"rb"))}
for n in ("bill_img.png","bill_scan.pdf","bill_text.pdf"):
    r=requests.post(B+"/claims/ocr",files=up(n),data={"policy_id":pid},headers=H).json()
    ok("preview "+n, r.get("amount")==21525.0 and r["dates"]==["2026-11-12"], r)
ok("preview: txt rejected", requests.post(B+"/claims/ocr",files={"document":("a.txt",b"hello")},headers=H).status_code==400)
ok("preview: fake pdf rejected", requests.post(B+"/claims/ocr",files=up("fake.pdf"),headers=H).status_code==400)
ok("preview needs login", requests.post(B+"/claims/ocr",files=up("bill_img.png")).status_code==401)
def claim(amount,f):
    return requests.post(B+"/claims",headers=H,data=dict(policy_id=pid,claim_amount=amount,reason="Hospital treatment and room charges",incident_date="2026-11-12"),files=up(f) if f else None)
good=claim(21000,"bill_img.png"); ok("honest claim accepted",good.status_code==201,good.text)
bad=claim(80000,"bill_scan.pdf"); ok("inflated claim accepted",bad.status_code==201,bad.text)
dg=requests.get(B+f"/admin/claims/{good.json()['id']}",headers=RV).json(); db=requests.get(B+f"/admin/claims/{bad.json()['id']}",headers=RV).json()
ok("OCR stored for reviewer", dg["ocr"] and dg["ocr"]["amount"]==21525.0, dg.get("ocr"))
ok("honest: no doc mismatch reason", not any("higher than the amount" in x for x in dg["reasons"]), dg["reasons"])
ok("inflated: mismatch reason added", any("higher than the amount" in x for x in db["reasons"]), db["reasons"])
ok("inflated: score higher by >= penalty", db["risk_score"] >= dg["risk_score"] + 15, (dg["risk_score"], db["risk_score"]))
ok("customer sees no OCR/score", "ocr" not in requests.get(B+"/claims",headers=H).json()[0] and "risk_score" not in str(requests.get(B+"/claims",headers=H).json()))
# admin config: switch OCR off -> preview refused, claim still works
requests.put(B+"/admin/settings",json={"values":{"ocr_enabled":False}},headers=A)
ok("OCR off: preview refused", requests.post(B+"/claims/ocr",files=up("bill_img.png"),headers=H).status_code==409)
c3=claim(5000,"bill_img.png"); ok("OCR off: claim still submits", c3.status_code==201,c3.text)
ok("OCR off: no ocr stored", requests.get(B+f"/admin/claims/{c3.json()['id']}",headers=RV).json()["ocr"] is None)
requests.put(B+"/admin/settings",json={"values":{"ocr_enabled":True,"max_upload_mb":1}},headers=A)
ok("max upload 1MB enforced live", claim(1000,"big.pdf").status_code==400)
requests.put(B+"/admin/settings",json={"values":{"max_upload_mb":5,"ocr_mismatch_points":0}},headers=A)
# thresholds live: low max 5 means even small risk is Medium
requests.put(B+"/admin/settings",json={"values":{"risk_low_max":5,"risk_medium_max":10}},headers=A)
c4=claim(21000,"bill_img.png"); d4=requests.get(B+f"/admin/claims/{c4.json()['id']}",headers=RV).json()
ok("thresholds live: level computed from admin limits", d4["risk_level"] in ("Medium","High") and d4["status"]=="Under Review", (d4["risk_score"],d4["risk_level"],d4["status"]))
requests.put(B+"/admin/settings",json={"values":{"risk_low_max":30,"risk_medium_max":70,"ocr_mismatch_points":20}},headers=A)
print("\n".join(R)); print("FAIL",sum(x.startswith("FAIL") for x in R),"of",len(R))
