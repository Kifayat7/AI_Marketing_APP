"""Branded HTML emails over SMTP. Credentials come from environment variables only."""
import html, smtplib, ssl
from email.message import EmailMessage
from sqlalchemy import select, func
import config
from database import session_scope
from models import Notification, User

OUTBOX = []   # DEV_MODE only: lets you click verification links without a real mail server


def smtp_configured() -> bool:
    return bool(config.SMTP_HOST and config.SMTP_USER and config.SMTP_PASSWORD)


def _wrap(title, paragraphs, button=None, code=None):
    e = html.escape
    body = "".join(f"<p style='color:#334155;font-size:15px;line-height:1.6;margin:0 0 12px'>{e(p)}</p>" for p in paragraphs)
    if code:
        body = (f"<p style='color:#334155;font-size:15px;margin:0 0 6px'>Your one-time code:</p>"
                f"<p style='font-size:34px;letter-spacing:8px;font-weight:700;color:#4f46e5;background:#eef2ff;border-radius:10px;"
                f"padding:14px 18px;text-align:center;margin:0 0 14px'>{e(code)}</p>") + body
    btn = ""
    if button:
        btn = (f"<p style='margin:18px 0'><a href='{e(button[1], quote=True)}' style='background:#6d4aff;color:#fff;"
               f"padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:600'>{e(button[0])}</a></p>"
               f"<p style='font-size:12px;color:#64748b'>If the button does not work, copy this link:<br>{e(button[1])}</p>")
    return (f"<div style='font-family:Arial,sans-serif;max-width:560px;margin:auto;border:1px solid #e2e8f0;border-radius:14px;overflow:hidden'>"
            f"<div style='background:linear-gradient(135deg,#6d4aff,#3b82f6);color:#fff;padding:18px 24px;font-size:20px;font-weight:700'>"
            f"🚀 {e(config.APP_NAME)}</div><div style='padding:24px'><h2 style='margin-top:0;color:#1e1b4b'>{e(title)}</h2>{body}{btn}</div>"
            f"<div style='background:#f8fafc;padding:12px 24px;font-size:12px;color:#64748b'>Questions? Reply to this email or contact "
            f"{e(config.OWNER_NAME)}: {e(config.OWNER_EMAIL)} / WhatsApp +{e(config.OWNER_WHATSAPP_INTL)}</div></div>")


def add_notification(user_id, kind, title, body="", email_sent=False, email_error=None):
    if not user_id:
        return
    try:
        with session_scope() as s:
            s.add(Notification(user_id=user_id, kind=kind, title=title, body=body[:2000],
                               email_sent=email_sent, email_error=email_error))
    except Exception:
        pass


def send_email(to, subject, html_body, user_id=None, kind="email", link=None, body_text="", code=None):
    """Returns (ok, message). Never raises: a mail failure must not break the app."""
    ok, err = False, ""
    if smtp_configured():
        try:
            msg = EmailMessage()
            msg["Subject"], msg["To"] = subject, to
            msg["From"] = f"{config.APP_NAME} <{config.SMTP_FROM}>"
            msg["Reply-To"] = config.OWNER_EMAIL
            msg.set_content("Please open this email in an HTML-capable mail app.")
            msg.add_alternative(html_body, subtype="html")
            if config.SMTP_PORT == 465:
                with smtplib.SMTP_SSL(config.SMTP_HOST, 465, timeout=20, context=ssl.create_default_context()) as srv:
                    srv.login(config.SMTP_USER, config.SMTP_PASSWORD); srv.send_message(msg)
            else:
                with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as srv:
                    srv.starttls(context=ssl.create_default_context())
                    srv.login(config.SMTP_USER, config.SMTP_PASSWORD); srv.send_message(msg)
            ok = True
        except Exception as ex:
            err = str(ex)[:300]
    elif config.DEV_MODE:
        OUTBOX.append({"to": to, "subject": subject, "link": link, "code": code})
        ok, err = True, "DEV_MODE: not really sent"
    else:
        err = "Email service is not configured."
    add_notification(user_id, kind, subject, body_text, ok, err or None)
    return ok, err


def dev_outbox_for(email):
    return [m for m in OUTBOX if m["to"].lower() == (email or "").lower()][-3:] if config.DEV_MODE else []


def _mail(to, subject, title, paragraphs, button=None, user_id=None, kind="email", code=None):
    return send_email(to, subject, _wrap(title, paragraphs, button, code), user_id, kind,
                      link=button[1] if button else None, body_text=" ".join(paragraphs), code=code)


def _pkr(x):
    return f"PKR {float(x):,.0f}"


def send_verification(name, email, token, uid=None, code=None):
    return _mail(email, "Your verification code", f"Hi {name}, verify your email",
                 [f"Enter the code above in the app. It expires in {config.VERIFY_CODE_MINUTES} minutes. "
                  f"You can also click the button below (valid {config.VERIFY_TOKEN_HOURS} hours). If you did not register, ignore this email."],
                 ("Verify my email", f"{config.APP_URL}/?verify={token}"), uid, "verification", code=code)


def send_login_code(name, email, code, uid=None):
    return _mail(email, "Your login code", f"Hi {name}, here is your login code",
                 [f"Enter the code above in the app to finish logging in. It expires in {config.LOGIN_CODE_MINUTES} minutes.",
                  f"If this was not you, someone knows your password. Change it right away or contact {config.OWNER_EMAIL}."],
                 user_id=uid, kind="login_code", code=code)


def send_welcome(name, email, uid=None):
    return _mail(email, "Registration successful", f"Welcome, {name}!",
                 ["Your email is verified. Next, log in, choose a subscription plan and submit your payment proof. "
                  "The owner will review it and activate your account."], ("Log in", config.APP_URL), uid, "welcome")


def send_reset(name, email, token, uid=None):
    return _mail(email, "Reset your password", "Password reset",
                 [f"Hi {name}, click below to choose a new password. The link expires in {config.RESET_TOKEN_HOURS} hours. "
                  "If you did not ask for this, ignore this email."],
                 ("Reset password", f"{config.APP_URL}/?reset={token}"), uid, "reset")


def send_payment_instructions(name, email, plan_name, price, uid=None):
    lines = [f"Plan: {plan_name}. Amount: {_pkr(price)}."]
    lines += [f"{k}: {v}" for k, v in config.PAYMENT_INFO.items() if v]
    lines.append("After paying, upload your receipt and payment reference in the app. Do not send passwords or card details.")
    return _mail(email, "Payment instructions", "How to pay", lines, user_id=uid, kind="payment_instructions")


def send_payment_received(name, email, plan_name, amount, ref, uid=None):
    return _mail(email, "Payment submission received", "We received your payment proof",
                 [f"Hi {name}, we received your payment proof for {plan_name} ({_pkr(amount)}), reference {ref}.",
                  "The owner will verify it and you will get an email once it is approved or rejected."], user_id=uid, kind="payment_received")


def notify_owner(subject, lines):
    """In-app notification + email to the owner."""
    with session_scope() as s:
        owner_id = s.scalar(select(User.id).where(func.lower(User.email) == config.OWNER_EMAIL))
    send_email(config.OWNER_EMAIL, subject, _wrap(subject, lines), owner_id, "owner_alert", body_text=" ".join(lines))


def send_payment_approved(name, email, plan_name, end_date, uid=None):
    return _mail(email, "Payment approved: your account is active", "You're all set! 🎉",
                 [f"Hi {name}, your payment for {plan_name} was approved. Your subscription is active until {end_date:%d %b %Y}."],
                 ("Open my dashboard", config.APP_URL), uid, "payment_approved")


def send_payment_rejected(name, email, reason, uid=None):
    return _mail(email, "Payment could not be verified", "Payment rejected",
                 [f"Hi {name}, we could not verify your payment.", f"Reason: {reason}",
                  "You can submit a new payment proof from your account, or contact support."], ("Open the app", config.APP_URL), uid, "payment_rejected")


def send_expiry_reminder(name, email, end_date, uid=None):
    return _mail(email, "Your subscription expires soon", "Subscription expiry reminder",
                 [f"Hi {name}, your subscription ends on {end_date:%d %b %Y}. Renew to keep access."],
                 ("Renew now", config.APP_URL), uid, "expiry")


def send_suspension(name, email, reason, uid=None):
    return _mail(email, "Your account was suspended", "Account suspended",
                 [f"Hi {name}, your account has been suspended.", f"Reason: {reason or 'not specified'}",
                  f"Please contact support: {config.OWNER_EMAIL}"], user_id=uid, kind="suspension")


def send_ticket_reply(name, email, code, reply, uid=None):
    return _mail(email, f"Reply to your support ticket {code}", "The owner replied to your ticket",
                 [f"Ticket {code}:", reply], ("Open my tickets", config.APP_URL), uid, "ticket_reply")
