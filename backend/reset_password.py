"""Set a NEW password for an existing account (use it when you forgot an admin/reviewer password).
Run from the backend folder:  .\venv\Scripts\python.exe reset_password.py
The password is typed by you and is never shown or stored in plain text."""
import getpass
import re
from app.audit import log_action
from app.db import execute, query
from app.security import hash_password

email = input("Account email: ").strip().lower()
user = query("SELECT id, full_name, role FROM users WHERE email=%s", (email,), one=True)
if not user:
    raise SystemExit("No account with this email")
print(f"Found: {user['full_name']} ({user['role']})")
p1 = getpass.getpass("New password (min 10 characters, letters and numbers): ")
p2 = getpass.getpass("Type it again: ")
if p1 != p2:
    raise SystemExit("Passwords do not match")
if len(p1) < 10 or not re.search(r"[A-Za-z]", p1) or not re.search(r"\d", p1):
    raise SystemExit("Password needs 10+ characters with letters and numbers")
execute("UPDATE users SET password_hash=%s, is_active=1 WHERE id=%s", (hash_password(p1), user["id"]))
log_action(None, "password_reset_cli", "user", user["id"], "reset from command line")
print("Password updated. You can log in now.")
