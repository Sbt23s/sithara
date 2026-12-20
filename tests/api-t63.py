import requests, sys
sys.path.insert(0,'.')
B="http://127.0.0.1:8769"; R=[]
def ok(n,c,x=""): R.append(("PASS " if c else "FAIL ")+n+("" if c else " -> "+str(x)))
def login(e,p): return {"Authorization":"Bearer "+requests.post(B+"/auth/login",json={"email":e,"password":p}).json()["token"]}
H=login("mail@t.com","New@12345"); A=login("admin@t.com","Strong#Pass123"); RV=login("rev@t.com","Strong#Pass123")
mem=requests.get(B+"/family",headers=H).json()[0]["id"]
pol=dict(member_id=mem,company_id=2,policy_type="Health",policy_number="PAY-1",start_date="2026-06-01",end_date="2027-06-01",premium_amount=1000,coverage_amount=500000,premium_frequency="Quarterly")
r=requests.post(B+"/policies",json=pol,headers=H); ok("add policy quarterly",r.status_code==201,r.text); pid=r.json()["id"]
s=[x for x in requests.get(B+"/payments/summary",headers=H).json() if x["id"]==pid][0]
ok("4 instalments quarterly", s["installments_total"]==4, s)
ok("due so far 3 (Jun, Sep, Dec 2026)", s["installments_due_so_far"]==3 and s["status"]=="Overdue", s)
ok("pay future rejected", requests.post(B+"/payments",json=dict(policy_id=pid,amount=1000,paid_on="2030-01-01"),headers=H).status_code==400)
ok("pay before start rejected", requests.post(B+"/payments",json=dict(policy_id=pid,amount=1000,paid_on="2026-01-01"),headers=H).status_code==400)
ok("bad method rejected", requests.post(B+"/payments",json=dict(policy_id=pid,amount=1000,paid_on="2026-06-02",method="Gold"),headers=H).status_code==400)
ok("zero amount rejected", requests.post(B+"/payments",json=dict(policy_id=pid,amount=0,paid_on="2026-06-02"),headers=H).status_code==422)
for d in ("2026-06-02","2026-09-01","2026-12-01"):
    r=requests.post(B+"/payments",json=dict(policy_id=pid,amount=1000,paid_on=d,method="UPI"),headers=H); ok("pay "+d,r.status_code==201,r.text)
s=[x for x in requests.get(B+"/payments/summary",headers=H).json() if x["id"]==pid][0]
ok("after 3 payments: not overdue, next due Mar 2027", s["overdue_count"]==0 and s["next_due"]=="2027-03-01" and s["status"]=="Up to date", s)
ok("other user cannot see payments", requests.get(B+f"/payments/policy/{pid}",headers=login("rev@t.com","Strong#Pass123")).status_code==404)
h=requests.get(B+f"/payments/policy/{pid}",headers=H).json(); ok("history 3 rows", len(h)==3)
ok("delete payment", requests.delete(B+f"/payments/{h[0]['id']}",headers=H).status_code==200)
# policy edit
e=dict(pol,premium_amount=1200,policy_number="PAY-1-X",coverage_amount=600000)
ok("edit policy", requests.put(B+f"/policies/{pid}",json=e,headers=H).status_code==200)
got=[x for x in requests.get(B+"/policies",headers=H).json() if x["id"]==pid][0]; ok("edit persisted", got["policy_number"]=="PAY-1-X" and float(got["premium_amount"])==1200)
ok("edit: end before start rejected", requests.put(B+f"/policies/{pid}",json=dict(e,end_date="2026-01-01"),headers=H).status_code in (400,422))
other=requests.post(B+"/policies",json=dict(pol,policy_number="PAY-2"),headers=H).json()["id"]
ok("edit: duplicate number rejected", requests.put(B+f"/policies/{pid}",json=dict(e,policy_number="PAY-2"),headers=H).status_code==409)
ok("edit someone else's policy 404", requests.put(B+f"/policies/{pid}",json=e,headers=RV).status_code==404)
# settings
ok("reviewer cannot read settings", requests.get(B+"/admin/settings",headers=RV).status_code==403)
st=requests.get(B+"/admin/settings",headers=A).json(); ok("admin reads settings", len(st)>=19 and all(x["value"]!="" or x["type"] in("str","secret") for x in st))
ok("invalid value rejected", requests.put(B+"/admin/settings",json={"values":{"risk_low_max":99}},headers=A).status_code==422)
ok("low>=medium rejected", requests.put(B+"/admin/settings",json={"values":{"risk_low_max":50,"risk_medium_max":45}},headers=A).status_code==422)
ok("bad list rejected", requests.put(B+"/admin/settings",json={"values":{"expiry_days":"abc"}},headers=A).status_code==422)
r=requests.put(B+"/admin/settings",json={"values":{"risk_low_max":20,"risk_medium_max":60,"smtp_password":"s3cret"}},headers=A); ok("valid update", r.status_code==200,r.text)
ok("secret never returned", "s3cret" not in r.text)
ok("settings_changed audited", "settings_changed" in str(requests.get(B+"/admin/audit-logs",headers=A).json()))
print("\n".join(R)); print("FAIL",sum(x.startswith("FAIL") for x in R),"of",len(R))
