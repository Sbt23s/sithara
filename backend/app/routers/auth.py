from fastapi import APIRouter, Depends, HTTPException
import hashlib
import re
import secrets
from datetime import datetime, timedelta
from pydantic import BaseModel, EmailStr, Field
from app.validation import Email, Mobile, Name, Password
from app.db import execute, query
from app import settings as cfg
from app.audit import log_action
from app.mailer import send_email
from app.security import PERMISSIONS, create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterIn(BaseModel):
    full_name: Name
    email: Email
    mobile: Mobile
    password: Password


class LoginIn(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=200)


def _hash(t):
    return hashlib.sha256(t.encode()).hexdigest()


def send_verification(uid, name, email):
    token = secrets.token_urlsafe(32)
    execute("UPDATE users SET verify_token_hash=%s WHERE id=%s", (_hash(token), uid))
    link = f"{cfg.get('app_base_url').rstrip('/')}/verify-email?token={token}"
    send_email(email, "Verify your ClaimGuard email",
               f"Hello {name},\n\nPlease confirm your email address by opening this link:\n{link}\n\n"
               "If you did not create this account, ignore this email.")


@router.post("/register", status_code=201)
def register(d: RegisterIn):
    if query("SELECT id FROM users WHERE email=%s", (d.email,), one=True):
        raise HTTPException(409, "Email already registered")
    uid = execute(
        "INSERT INTO users (full_name,email,mobile,password_hash) VALUES (%s,%s,%s,%s)",
        (d.full_name, d.email, d.mobile, hash_password(d.password)))
    execute("INSERT INTO family_members (user_id,full_name,relation) VALUES (%s,%s,'Self')",
            (uid, d.full_name))
    send_verification(uid, d.full_name, d.email)
    return {"message": "Registered successfully. Please verify your email."}


@router.post("/login")
def login(d: LoginIn):
    u = query("SELECT * FROM users WHERE email=%s", (d.email,), one=True)
    if not u or not verify_password(d.password, u["password_hash"]):
        log_action(None, "login_failed", details=d.email)
        raise HTTPException(401, "Invalid email or password")
    if not u["is_active"]:
        raise HTTPException(403, "Account is disabled. Contact the administrator.")
    execute("UPDATE users SET last_login=NOW() WHERE id=%s", (u["id"],))
    log_action(u["id"], "login", "user", u["id"])
    return {"token": create_token(u["id"], u["role"]),
            "user": {"id": u["id"], "full_name": u["full_name"], "email": u["email"],
                     "role": u["role"], "email_verified": bool(u["email_verified"]), "permissions": sorted(PERMISSIONS.get(u["role"], set()))}}


@router.get("/me")
def me(user=Depends(current_user)):
    return user

class ProfileIn(BaseModel):
    full_name: Name
    mobile: Mobile


@router.patch("/profile")
def update_profile(d: ProfileIn, user=Depends(current_user)):
    name = d.full_name.strip()
    if len(name) < 2:
        raise HTTPException(400, "Enter your full name")
    execute("UPDATE users SET full_name=%s, mobile=%s WHERE id=%s", (name, d.mobile, user["id"]))
    execute("UPDATE family_members SET full_name=%s WHERE user_id=%s AND relation='Self'", (name, user["id"]))
    log_action(user["id"], "profile_updated", "user", user["id"])
    return {**user, "full_name": name, "mobile": d.mobile}


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: Password


@router.post("/change-password")
def change_password(d: PasswordIn, user=Depends(current_user)):
    row = query("SELECT password_hash FROM users WHERE id=%s", (user["id"],), one=True)
    if not row or not verify_password(d.current_password, row["password_hash"]):
        log_action(user["id"], "password_change_failed", "user", user["id"])
        raise HTTPException(400, "Current password is incorrect")
    if not re.search(r"[A-Za-z]", d.new_password) or not re.search(r"\d", d.new_password):
        raise HTTPException(400, "New password must contain letters and numbers")
    if d.new_password == d.current_password:
        raise HTTPException(400, "New password must be different from the current one")
    execute("UPDATE users SET password_hash=%s WHERE id=%s", (hash_password(d.new_password), user["id"]))
    log_action(user["id"], "password_changed", "user", user["id"])
    return {"ok": True}


class EmailChangeIn(BaseModel):
    new_email: Email
    current_password: str = Field(min_length=1, max_length=200)


@router.post("/change-email")
def change_email(d: EmailChangeIn, user=Depends(current_user)):
    """Every signed-in user (customer, reviewer, admin) can change their own login email. Needs the current password."""
    row = query("SELECT email, full_name, password_hash FROM users WHERE id=%s", (user["id"],), one=True)
    if not row or not verify_password(d.current_password, row["password_hash"]):
        log_action(user["id"], "email_change_failed", "user", user["id"])
        raise HTTPException(400, "Current password is incorrect")
    new = d.new_email
    if new == (row["email"] or "").lower():
        raise HTTPException(400, "This is already your email address")
    if query("SELECT id FROM users WHERE email=%s AND id<>%s", (new, user["id"]), one=True):
        raise HTTPException(409, "This email is already used by another account")
    old = row["email"]
    smtp_on = bool(cfg.get("smtp_host"))
    # With e-mail configured the new address must be confirmed by link; without it we cannot send a link, so keep it usable.
    execute("UPDATE users SET email=%s, email_verified=%s WHERE id=%s", (new, 0 if smtp_on else 1, user["id"]))
    log_action(user["id"], "email_changed", "user", user["id"], f"{old} -> {new}")
    if smtp_on:
        send_verification(user["id"], row["full_name"], new)
        send_email(old, "Your ClaimGuard login email was changed",
                   f"Hello {row['full_name']},\n\nThe login email of your ClaimGuard account was changed to {new}.\n"
                   "If this was not you, contact the administrator immediately.")
    return {"email": new, "email_verified": not smtp_on,
            "message": "Email changed. Please open the link we sent to the new address to verify it." if smtp_on else "Email changed."}


# ---------------------------------------------------------------- email verification
class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


@router.post("/verify-email")
def verify_email(d: TokenIn):
    u = query("SELECT id FROM users WHERE verify_token_hash=%s", (_hash(d.token),), one=True)
    if not u:
        raise HTTPException(400, "This verification link is invalid or already used")
    execute("UPDATE users SET email_verified=1, verify_token_hash=NULL WHERE id=%s", (u["id"],))
    log_action(u["id"], "email_verified", "user", u["id"])
    return {"ok": True}


@router.post("/resend-verification")
def resend_verification(user=Depends(current_user)):
    if user.get("email_verified"):
        raise HTTPException(400, "Email is already verified")
    recent = query("SELECT COUNT(*) AS n FROM email_outbox WHERE to_email=%s AND subject LIKE 'Verify%%' AND created_at > NOW() - INTERVAL 10 MINUTE",
                   (user["email"],), one=True)["n"]
    if recent >= 3:
        raise HTTPException(429, "Too many requests. Try again in a few minutes.")
    send_verification(user["id"], user["full_name"], user["email"])
    return {"ok": True}


# ---------------------------------------------------------------- forgot / reset password
class ForgotIn(BaseModel):
    email: Email


class ResetIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: Password


@router.post("/forgot-password")
def forgot_password(d: ForgotIn):
    """Always answers the same, so nobody can discover which emails are registered."""
    generic = {"message": "If this email is registered, a reset link has been sent.",
               "email_configured": bool(cfg.get("smtp_host"))}      # system status only; reveals nothing about accounts
    u = query("SELECT id, full_name, email, is_active FROM users WHERE email=%s", (d.email,), one=True)
    if not u or not u["is_active"]:
        return generic
    recent = query("SELECT COUNT(*) AS n FROM password_resets WHERE user_id=%s AND created_at > NOW() - INTERVAL 1 HOUR",
                   (u["id"],), one=True)["n"]
    if recent >= 3:
        return generic
    token = secrets.token_urlsafe(32)
    minutes = cfg.get("reset_minutes")
    execute("INSERT INTO password_resets (user_id, token_hash, expires_at) VALUES (%s,%s,%s)",
            (u["id"], _hash(token), datetime.now() + timedelta(minutes=minutes)))
    link = f"{cfg.get('app_base_url').rstrip('/')}/reset-password?token={token}"
    send_email(u["email"], "Reset your ClaimGuard password",
               f"Hello {u['full_name']},\n\nUse this link to set a new password (valid for {minutes} minutes):\n{link}\n\n"
               "If you did not request this, you can ignore this email; your password will not change.")
    log_action(u["id"], "password_reset_requested", "user", u["id"])
    return generic


@router.post("/reset-password")
def reset_password(d: ResetIn):
    row = query("""SELECT id, user_id FROM password_resets
                   WHERE token_hash=%s AND used_at IS NULL AND expires_at > NOW()""", (_hash(d.token),), one=True)
    if not row:
        raise HTTPException(400, "This reset link is invalid or has expired. Request a new one.")
    if not re.search(r"[A-Za-z]", d.new_password) or not re.search(r"\d", d.new_password):
        raise HTTPException(400, "Password must contain letters and numbers")
    execute("UPDATE users SET password_hash=%s WHERE id=%s", (hash_password(d.new_password), row["user_id"]))
    execute("UPDATE password_resets SET used_at=NOW() WHERE user_id=%s AND used_at IS NULL", (row["user_id"],))
    log_action(row["user_id"], "password_reset_done", "user", row["user_id"])
    return {"ok": True}
