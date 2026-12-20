from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from .config import JWT_SECRET, JWT_EXPIRE_MINUTES
from .db import query

bearer = HTTPBearer(auto_error=False)

# ---------- Roles and privileges ----------
# user     : normal customer (manages own family, policies, claims)
# reviewer : insurance officer (reviews claims, sees reports)
# admin    : full control (also companies, users, audit log)
PERMISSIONS = {
    "user": set(),
    "reviewer": {"claims:review", "reports:view"},
    "admin": {"claims:review", "reports:view", "companies:manage", "users:manage", "audit:view",
              "settings:manage", "data:manage"},
}
STAFF_ROLES = ("reviewer", "admin")


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, hashed: str) -> bool:
    return bcrypt.checkpw(p.encode(), hashed.encode())


def create_token(user_id: int, role: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user_id), "role": role, "exp": exp},
                      JWT_SECRET, algorithm="HS256")


def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    if not creds:
        raise HTTPException(401, "Not authenticated")
    try:
        data = jwt.decode(creds.credentials, JWT_SECRET, algorithms=["HS256"],
                          options={"require": ["exp", "sub"]})   # token MUST expire and name a user
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")
    # Role is read from the DATABASE every time, not from the token,
    # so demoting or disabling a user takes effect immediately.
    user = query("SELECT id, full_name, email, mobile, email_verified, role, is_active FROM users WHERE id=%s",
                 (int(data["sub"]),), one=True)
    if not user:
        raise HTTPException(401, "User not found")
    if not user["is_active"]:
        raise HTTPException(403, "Account is disabled")
    user["permissions"] = sorted(PERMISSIONS.get(user["role"], set()))
    return user


def staff_only(user=Depends(current_user)):
    if user["role"] not in STAFF_ROLES:
        raise HTTPException(403, "Staff access required")
    return user


def require_permission(permission: str):
    """Use as: Depends(require_permission("claims:review"))"""
    def checker(user=Depends(current_user)):
        if permission not in PERMISSIONS.get(user["role"], set()):
            raise HTTPException(403, "You do not have permission for this action")
        return user
    return checker


def admin_only(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin access required")
    return user