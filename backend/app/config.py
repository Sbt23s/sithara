import dotenv
import os
from dotenv import load_dotenv

load_dotenv()

DB=dict(
    host=os.getenv("DB_HOST","localhost"),
    port=int(os.getenv("DB_PORT","3306")),
    user=os.getenv("DB_USER","root"),
    password=os.getenv("DB_PASSWORD",""),
    database=os.getenv("DB_NAME","insurance_ai"),
)
if os.getenv("DB_SSL", "").lower() in ("1", "true", "yes"):      # cloud MySQL (Aiven, TiDB ...) needs an encrypted connection
    DB.update(ssl_disabled=False, ssl_verify_cert=False)
import secrets as _secrets
JWT_SECRET = os.getenv("JWT_SECRET") or _secrets.token_urlsafe(64)   # no secret in the code; set JWT_SECRET so logins survive restarts
if not os.getenv("JWT_SECRET"):
    print("[config] JWT_SECRET is not set: using a random one (everyone is signed out on every restart). Set JWT_SECRET in .env.")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "120"))
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")