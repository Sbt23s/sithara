"""Create the three sign-in accounts (admin, reviewer, customer) in one go.
You type the e-mail and password for each one; passwords are hidden and never printed or stored anywhere else.
Run from the backend folder:  python create_accounts.py"""
import getpass
import re
from app.audit import log_action
from app.db import execute, query
from app.security import hash_password


def ask(role):
    print(f"\n--- {role.upper()} account ---")
    if input("Create it? (y/n) [y]: ").strip().lower() in ("n", "no"):
        return
    name = input("Full name: ").strip()
    email = input("Email: ").strip().lower()
    mobile = input("Mobile (10 digits): ").strip()
    password = getpass.getpass("Password (10+ characters, letters and numbers): ")
    again = getpass.getpass("Type the password again: ")
    if len(name) < 2:
        return print("  Skipped: name is too short")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return print("  Skipped: email is not valid")
    if not re.fullmatch(r"\d{10}", mobile):
        return print("  Skipped: mobile must be exactly 10 digits")
    if password != again:
        return print("  Skipped: the two passwords are different")
    if len(password) < 10 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return print("  Skipped: password needs 10+ characters with letters and numbers")
    if query("SELECT id FROM users WHERE email=%s", (email,), one=True):
        return print("  Skipped: this email already exists")
    uid = execute("INSERT INTO users (full_name,email,mobile,password_hash,role,email_verified) VALUES (%s,%s,%s,%s,%s,1)",
                  (name, email, mobile, hash_password(password), "user" if role == "customer" else role))
    if role == "customer":
        execute("INSERT INTO family_members (user_id,full_name,relation) VALUES (%s,%s,'Self')", (uid, name))
    log_action(None, "staff_created" if role != "customer" else "user_created", "user", uid, f"{role} account created from command line")
    print(f"  Created {role}: {email}")


for r in ("admin", "reviewer", "customer"):
    ask(r)
print("\nDone. Sign in with the e-mail and password you typed.")
