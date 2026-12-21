"""Creates backend/.env by asking for the MySQL password (used by setup.bat). Safe: never overwrites an existing .env."""
import getpass, os, secrets
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
if os.path.exists(path):
    print(".env already exists - keeping it.")
    raise SystemExit(0)
print("Enter the MySQL details. Press Enter to accept the value in [brackets].")
host = input("MySQL host [localhost]: ").strip() or "localhost"
port = input("MySQL port [3306]: ").strip() or "3306"
user = input("MySQL user [root]: ").strip() or "root"
password = getpass.getpass("MySQL password (typing is hidden): ")
lines = [f"DB_HOST={host}", f"DB_PORT={port}", f"DB_USER={user}", f"DB_PASSWORD={password}", "DB_NAME=insurance_ai",
         f"JWT_SECRET={secrets.token_urlsafe(48)}", "JWT_EXPIRE_MINUTES=60", "FRONTEND_ORIGIN=http://localhost:5178"]
open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print(".env created.")
