"""Pictures of any type are accepted and stored as JPG; bad files rejected with clear messages; claim amount rules.
Run from backend/ against TEST DB + backend on 8769."""
import io, requests
from datetime import date, timedelta
from PIL import Image
from app.db import execute, query
B = "http://127.0.0.1:8769"; R = []
def ok(n, c, x=""): R.append(("PASS " if c else "FAIL ") + n + ("" if c else " -> " + str(x)[:300]))
def login(e, p): return {"Authorization": "Bearer " + requests.post(B + "/auth/login", json={"email": e, "password": p}).json()["token"]}
requests.post(B + "/auth/register", json={"full_name": "Image Tester", "email": "p9a@t.com", "mobile": "9876500091", "password": "Test@1234"})
execute("UPDATE users SET email_verified=1 WHERE email=%s", ("p9a@t.com",))
H = login("p9a@t.com", "Test@1234"); A = login("admin@t.com", "Strong#Pass123"); t = date.today()
mem = requests.get(B + "/family", headers=H).json()[0]["id"]
pid = requests.post(B + "/policies", headers=H, json=dict(member_id=mem, company_id=2, policy_type="Health", policy_number="IMG-1", start_date=str(t - timedelta(days=300)),
      end_date=str(t + timedelta(days=300)), premium_amount=1000, coverage_amount=100000, premium_frequency="Yearly", nominee=None, vehicle_number=None, property_address=None)).json()["id"]
def pic(fmt, mode="RGB"):
    b = io.BytesIO(); Image.new(mode, (200, 120), (20, 100, 200, 120) if mode == "RGBA" else (20, 100, 200)).save(b, fmt); return b.getvalue()
def claim(name, data, amt=500):
    return requests.post(B + "/claims", headers=H, data=dict(policy_id=pid, claim_amount=amt, reason="Hospital bill for treatment", incident_date=str(t - timedelta(days=3))), files={"document": (name, data)})
cases = [("a.png", pic("PNG", "RGBA")), ("b.webp", pic("WEBP")), ("c.gif", pic("GIF", "P")), ("d.bmp", pic("BMP")), ("e.tiff", pic("TIFF")), ("f.jfif", pic("JPEG")), ("g.JPG", pic("JPEG")), ("h.png", pic("JPEG"))]
for i, (n, d) in enumerate(cases):
    r = claim(n, d, 100 + i)
    ok(f"{n} accepted", r.status_code == 201, r.text)
    if r.status_code == 201:
        cid = r.json()["id"]
        row = query("SELECT document_path p FROM policy_claims WHERE id=%s", (cid,), one=True)
        ok(f"{n} stored as .jpg", row["p"].endswith(".jpg"), row["p"])
        dl = requests.get(B + f"/claims/{cid}/document", headers=H)
        ok(f"{n} download is a real JPEG", dl.status_code == 200 and dl.content[:2] == b"\xff\xd8", dl.status_code)
r = claim("x.exe", b"MZ..."); ok("exe rejected 400", r.status_code == 400 and "PDF or a picture" in r.text, r.text)
r = claim("fake.png", b"not an image"); ok("fake picture rejected with clear message", r.status_code == 400 and "could not be read" in r.text, r.text)
r = claim("fake.pdf", pic("PNG")); ok("png renamed .pdf rejected", r.status_code == 400 and "not a real PDF" in r.text, r.text)
r = claim("empty.jpg", b""); ok("empty file rejected", r.status_code == 400, r.text)
r = claim("big.png", b"\x89PNG" + b"0" * (6 * 1024 * 1024)); ok("over 5MB rejected", r.status_code == 400 and "larger" in r.text, r.text)
# amount rules
r = requests.post(B + "/claims", headers=H, data=dict(policy_id=pid, claim_amount=100001, reason="Too much money", incident_date=str(t - timedelta(days=3)))); ok("above coverage rejected", r.status_code == 400 and "coverage" in r.text, r.text)
r = requests.post(B + "/claims", headers=H, data=dict(policy_id=pid, claim_amount=0, reason="Zero money here", incident_date=str(t - timedelta(days=3)))); ok("zero amount rejected", r.status_code in (400, 422), r.text)
# policy document extraction accepts a picture too
r = requests.post(B + "/policies/extract", headers=H, files={"document": ("scan.webp", pic("WEBP"))}); ok("policy extract accepts webp", r.status_code == 200, r.text)
# admin login image: any type converted to JPG
big = io.BytesIO(); Image.new("RGB", (1300, 900), (5, 60, 90)).save(big, "PNG")
r = requests.post(B + "/admin/branding/hero", headers=A, files={"image": ("hero.png", big.getvalue())}); ok("hero png accepted", r.status_code == 200, r.text)
if r.status_code == 200:
    h = requests.get(B + "/public/hero-image"); ok("hero served as JPEG", h.status_code == 200 and h.content[:2] == b"\xff\xd8", h.status_code)
r = requests.post(B + "/admin/branding/hero", headers=A, files={"image": ("tiny.png", pic("PNG"))}); ok("tiny hero rejected", r.status_code == 400, r.text)
requests.delete(B + "/admin/branding/hero", headers=A)
# chatbot logo accepts gif and bmp
for n, f in (("l.gif", "GIF"), ("l.bmp", "BMP"), ("l.jfif", "JPEG")):
    r = requests.post(B + "/admin/chatbot/logo", headers=A, files={"image": (n, pic(f, "P" if f == "GIF" else "RGB"))}); ok(f"logo {n} accepted", r.status_code == 200, r.text)
requests.delete(B + "/admin/chatbot/logo", headers=A)
print("\n".join(R)); print(f"{sum(x.startswith('PASS') for x in R)}/{len(R)}")
