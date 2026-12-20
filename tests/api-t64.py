import requests, sys
sys.path.insert(0,'.')
from app.db import query, execute
B="http://127.0.0.1:8769"; R=[]
def ok(n,c,x=""): R.append(("PASS " if c else "FAIL ")+n+("" if c else " -> "+str(x)))
def login(e,p): return {"Authorization":"Bearer "+requests.post(B+"/auth/login",json={"email":e,"password":p}).json()["token"]}
H=login("mail@t.com","New@12345"); A=login("admin@t.com","Strong#Pass123")
mem=requests.get(B+"/family",headers=H).json()[0]["id"]
from datetime import date, timedelta
t=date.today()
mk=lambda n,end,freq="Yearly",start=None: requests.post(B+"/policies",headers=H,json=dict(member_id=mem,company_id=2,policy_type="Health",policy_number=n,start_date=str(start or t-timedelta(days=100)),end_date=str(end),premium_amount=500,coverage_amount=100000,premium_frequency=freq)).json()["id"]
mk("EXP-5",t+timedelta(days=5)); mk("EXP-40",t+timedelta(days=40)); mk("EXP-0",t+timedelta(days=0)); 
mk("PAYLATE",t+timedelta(days=400),"Monthly",t-timedelta(days=65))
r=requests.post(B+"/admin/run-reminders",headers=A).json(); ok("run created some",r["created"]>=3,r)
n=requests.get(B+"/notifications",headers=H).json()["items"]; txt=" | ".join(x["message"] for x in n)
ok("expiry 5 days reminder", "EXP-5" in txt and "in 5 days" in txt)
ok("expires today reminder", "EXP-0" in txt and "today" in txt)
ok("40 days: no expiry reminder (window 30)", not any("EXP-40" in x["message"] and "expire" in x["message"].lower() for x in n), [x["message"] for x in n if "EXP-40" in x["message"]])
ok("premium overdue reminder", any(x["title"]=="Premium overdue" and "PAYLATE" in x["message"] for x in n))
r2=requests.post(B+"/admin/run-reminders",headers=A).json(); ok("second run creates nothing (dedupe)", r2["created"]==0, r2)
ok("expiry email logged", query("SELECT COUNT(*) n FROM email_outbox WHERE to_email='mail@t.com' AND subject LIKE 'Your policy is expiring%'",one=True)["n"]>=2)
d=requests.get(B+"/dashboard",headers=H).json(); ok("dashboard premiums overdue>=1", d["premiums"]["overdue"]>=1, d.get("premiums"))
# admin changes thresholds in real time: 60 days -> EXP-40 now reminded
requests.put(B+"/admin/settings",json={"values":{"expiry_days":"60,30,7"}},headers=A)
import app.settings as s; s._cache["t"]=0
requests.post(B+"/admin/run-reminders",headers=A)
txt=" | ".join(x["message"] for x in requests.get(B+"/notifications",headers=H).json()["items"])
ok("setting change applies (EXP-40 reminded after 60-day window)", "EXP-40" in txt)
ok("test-email endpoint", requests.post(B+"/admin/settings/test-email",json={"to_email":"x@y.com"},headers=A).json()["status"]=="logged")
ok("outbox viewer", len(requests.get(B+"/admin/outbox",headers=A).json())>5)
print("\n".join(R)); print("FAIL",sum(x.startswith("FAIL") for x in R),"of",len(R))
