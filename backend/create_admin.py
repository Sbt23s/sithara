"""Create a staff account (admin or reviewer).
Run from the backend folder:  python create_admin.py"""
import getpass
import re
from app.audit import log_action
from app.db import execute, query
from app.security import hash_password

role = input("Role (admin / reviewer): ").strip().lower()
if role not in ("admin", "reviewer"):
    raise SystemExit("Role must be admin or reviewer")
name = input("Full name: ").strip()
email = input("Email: ").strip().lower()
mobile = input("Mobile (10 digits): ").strip()
password = getpass.getpass("Password (min 10 characters, letters and numbers): ")

if len(name) < 2:
    raise SystemExit("Name is too short")
if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
    raise SystemExit("Email is not valid")
if not re.fullmatch(r"\d{10}", mobile):
    raise SystemExit("Mobile must be exactly 10 digits")
if len(password) < 10 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
    raise SystemExit("Password needs 10+ characters with letters and numbers")
if query("SELECT id FROM users WHERE email=%s", (email,), one=True):
    raise SystemExit("This email already exists")

uid = execute("INSERT INTO users (full_name,email,mobile,password_hash,role,email_verified) VALUES (%s,%s,%s,%s,%s,1)",
              (name, email, mobile, hash_password(password), role))
log_action(None, "staff_created", "user", uid, f"{role} account created from command line")
print(f"{role} account created: {email}")
