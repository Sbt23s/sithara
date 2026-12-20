import requests, sys, io
sys.path.insert(0,'.')
B="http://127.0.0.1:8769"; R=[]
def ok(n,c,x=""): R.append(("PASS " if c else "FAIL ")+n+("" if c else " -> "+str(x)))
def login(e,p): return {"Authorization":"Bearer "+requests.post(B+"/auth/login",json={"email":e,"password":p}).json()["token"]}
H=login("mail@t.com","New@12345"); A=login("admin@t.com","Strong#Pass123"); RV=login("rev@t.com","Strong#Pass123")
from pypdf import PdfReader
def pdf(r): 
    ok_=r.status_code==200 and r.content[:4]==b"%PDF"
    return ok_, (PdfReader(io.BytesIO(r.content)).pages[0].extract_text() if ok_ else r.text)
a,t=pdf(requests.get(B+"/reports/family.pdf",headers=H)); ok("customer family pdf",a and "Family Insurance Report" in t and "PAY-1-X" in t,t[:200])
ok("family pdf has no fraud score", "risk" not in t.lower())
a,t=pdf(requests.get(B+"/reports/claims.pdf",headers=H)); ok("customer claims pdf",a and "My Claims Report" in t,t[:200])
cid=requests.get(B+"/admin/claims",headers=RV).json()["items"][0]["id"]
a,t=pdf(requests.get(B+f"/reports/claim/{cid}.pdf",headers=RV)); ok("staff claim pdf with risk",a and "AI fraud risk analysis" in t,t[:200])
ok("customer cannot get claim review pdf", requests.get(B+f"/reports/claim/{cid}.pdf",headers=H).status_code==403)
a,t=pdf(requests.get(B+"/reports/overview.pdf",headers=RV)); ok("reviewer overview pdf",a and "System Overview" in t,t[:100])
ok("customer cannot get overview", requests.get(B+"/reports/overview.pdf",headers=H).status_code==403)
ok("reviewer blocked from families", requests.get(B+"/admin/families",headers=RV).status_code==403)
f=requests.get(B+"/admin/families?q=mail",headers=A).json(); ok("admin families search", f["total"]==1 and f["items"][0]["policies"]>=3, f)
uid=f["items"][0]["id"]; d=requests.get(B+f"/admin/families/{uid}",headers=A).json(); ok("family detail", len(d["members"])>=1 and len(d["policies"])>=3 and len(d["claims"])>=3)
a,t=pdf(requests.get(B+f"/admin/families/{uid}/report.pdf",headers=A)); ok("admin family pdf",a)
ok("add member by customer", requests.post(B+"/family",json={"full_name":"Kid One","relation":"Son","date_of_birth":"2015-01-01"},headers=H).status_code in (200,201))
d=requests.get(B+f"/admin/families/{uid}",headers=A).json(); kid=[m for m in d["members"] if m["full_name"]=="Kid One"][0]; me=[m for m in d["members"] if m["relation"]=="Self"][0]
ok("admin edit member", requests.patch(B+f"/admin/members/{kid['id']}",json={"full_name":"Kid Two","relation":"Daughter"},headers=A).status_code==200)
ok("admin cannot edit Self", requests.patch(B+f"/admin/members/{me['id']}",json={"full_name":"X Y","relation":"Son"},headers=A).status_code==400)
ok("admin cannot delete Self", requests.delete(B+f"/admin/members/{me['id']}",headers=A).status_code==400)
ok("admin delete member", requests.delete(B+f"/admin/members/{kid['id']}",headers=A).status_code==200)
p=requests.get(B+"/admin/policies?q=EXP-5&status=Active",headers=A).json(); ok("admin policies filter", p["total"]==1,p)
ok("admin delete policy", requests.delete(B+f"/admin/policies/{p['items'][0]['id']}",headers=A).status_code==200)
au=str(requests.get(B+"/admin/audit-logs?limit=100",headers=A).json())
ok("audit: admin actions logged", "member_deleted_by_admin" in au and "policy_deleted_by_admin" in au)
print("\n".join(R)); print("FAIL",sum(x.startswith("FAIL") for x in R),"of",len(R))
