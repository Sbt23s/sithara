"""Send email through the SMTP server configured by the admin (Settings page).
If no SMTP host is configured, the email is only recorded in the outbox (dev mode) so the
whole flow can still be demonstrated. Every email is logged in email_outbox."""
import smtplib
from email.message import EmailMessage
from . import settings as cfg
from .db import execute


def send_email(to_email: str, subject: str, body: str) -> str:
    host = cfg.get("smtp_host")
    status, error = "logged", None
    if host:
        try:
            msg = EmailMessage()
            msg["From"], msg["To"], msg["Subject"] = cfg.get("smtp_from"), to_email, subject
            msg.set_content(body)
            with smtplib.SMTP(host, cfg.get("smtp_port"), timeout=15) as s:
                if cfg.get("smtp_tls"):
                    s.starttls()
                if cfg.get("smtp_user"):
                    s.login(cfg.get("smtp_user"), cfg.get("smtp_password"))
                s.send_message(msg)
            status = "sent"
        except Exception as e:                       # never crash the request because mail failed
            status, error = "failed", f"{type(e).__name__}: {e}"[:300]
    if status == "logged":
        print(f"[mail] SMTP is not configured - email to {to_email} was NOT sent. Subject: {subject}. See Admin > Settings > Email outbox.")
    execute("INSERT INTO email_outbox (to_email, subject, body, status, error) VALUES (%s,%s,%s,%s,%s)",
            (to_email, subject[:200], body, status, error))
    return status
