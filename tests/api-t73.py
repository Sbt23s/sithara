"""Every user (customer, reviewer, admin) can change their own login email with the current password.
Run from backend/ against TEST DB + backend on 8769."""
import requests
from app.db import execute, query
B = "http://127.0.0.1:8769"; R = []
def ok(n, c, x=""): R.append(("PASS " if c else "FAIL ") + n + ("" if c else " -> " + str(x)[:300]))
def login(e, p):
    r = requests.post(B + "/auth/login", json={"email": e, "password": p})
    return {"Authorization": "Bearer " + r.json()["token"]} if r.status_code == 200 else None
def chg(H, new, pw): return requests.post(B + "/auth/change-email", headers=H, json={"new_email": new, "current_password": pw})

requests.post(B + "/auth/register", json={"full_name": "Mail Tester", "email": "t73a@t.com", "mobile": "9876500073", "password": "Test@1234"})
execute("UPDATE users SET email_verified=1 WHERE email=%s", ("t73a@t.com",))
H = login("t73a@t.com", "Test@1234")
ok("no token -> 401/403", requests.post(B + "/auth/change-email", json={"new_email": "x@t.com", "current_password": "a"}).status_code in (401, 403))
r = chg(H, "t73b@t.com", "WrongPass1"); ok("wrong password refused", r.status_code == 400 and "incorrect" in r.text, r.text)
r = chg(H, "t73a@t.com", "Test@1234"); ok("same email refused", r.status_code == 400, r.text)
r = chg(H, "admin@t.com", "Test@1234"); ok("email used by another account refused", r.status_code == 409, r.text)
r = chg(H, "not-an-email", "Test@1234"); ok("invalid email refused", r.status_code in (400, 422), r.text)
r = chg(H, "T73B@T.COM", "Test@1234"); ok("customer changes email (upper case normalised)", r.status_code == 200 and r.json()["email"] == "t73b@t.com", r.text)
ok("old email can no longer sign in", login("t73a@t.com", "Test@1234") is None)
H2 = login("t73b@t.com", "Test@1234"); ok("new email signs in with same password", H2 is not None)
ok("/auth/me shows new email", requests.get(B + "/auth/me", headers=H2).json()["email"] == "t73b@t.com")
ok("still verified when SMTP is not configured", bool(query("SELECT email_verified v FROM users WHERE email='t73b@t.com'", one=True)["v"]))
ok("audit log written", bool(query("SELECT id FROM audit_logs WHERE action='email_changed' LIMIT 1", one=True)))
A = login("admin@t.com", "Strong#Pass123"); r = chg(A, "admin2@t.com", "Strong#Pass123"); ok("admin changes own email", r.status_code == 200, r.text)
ok("admin signs in with new email", login("admin2@t.com", "Strong#Pass123") is not None)
rv = query("SELECT email FROM users WHERE role='reviewer' LIMIT 1", one=True)
if rv:
    execute("UPDATE users SET password_hash=(SELECT password_hash FROM (SELECT password_hash FROM users WHERE email='admin2@t.com') x) WHERE email=%s", (rv["email"],))
    RV = login(rv["email"], "Strong#Pass123"); r = chg(RV, "rev2@t.com", "Strong#Pass123"); ok("reviewer changes own email", r.status_code == 200, r.text)
else:
    ok("reviewer test skipped (no reviewer seeded)", True)
print("\n".join(R)); print(f"{sum(x.startswith('PASS') for x in R)}/{len(R)}")
