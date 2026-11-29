from datetime import datetime, timedelta
import os
import re
import secrets
import smtplib
from email.message import EmailMessage

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def is_valid_email(email: str) -> bool:
    return bool(email and EMAIL_REGEX.match(email.strip()))


def generate_verification_code() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def verification_expiry(minutes: int = 30) -> datetime:
    return datetime.utcnow() + timedelta(minutes=minutes)


def send_verification_email(to_email: str, code: str, app_name: str = "AI Marketing Hub") -> tuple[bool, str]:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user).strip()

    if not smtp_host or not smtp_user or not smtp_password or not smtp_from:
        return False, "SMTP is not configured yet. Add SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, and SMTP_FROM in Streamlit Secrets or .env."

    msg = EmailMessage()
    msg["Subject"] = f"{app_name} - Verify Your Email"
    msg["From"] = smtp_from
    msg["To"] = to_email
    msg.set_content(f"Your verification code is: {code} (expires in 30 minutes).")

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
        return True, f"Verification code sent to {to_email}."
    except Exception as exc:
        return False, f"Failed to send email: {exc}"
