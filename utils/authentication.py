"""Registration, email verification, login, sessions, password reset and team members."""
import hmac, secrets
from datetime import timedelta
import streamlit as st
from sqlalchemy import select, func
import config
from database import session_scope
from models import User, EmailVerificationToken, Client
from utils.security import hash_password, verify_password, needs_rehash, new_token, hash_token
from utils.validators import valid_email, valid_phone, password_problem
from utils.permissions import require
from utils.helpers import utcnow
from services import activity_service, email_service
from services.subscription_service import limits

MAX_FAILS, LOCK_MINUTES = 5, 15


def current_user():
    return st.session_state.get("user")


def _to_dict(u: User) -> dict:
    role = u.role
    if role == "Super Admin" and u.email.lower() != config.OWNER_EMAIL:
        role = "Agency Admin"      # defence in depth: only the configured owner can ever be Super Admin
    return {"id": u.id, "name": u.name, "email": u.email, "role": role, "client_id": u.client_id,
            "tenant_id": None if role == "Super Admin" else (u.tenant_id or u.id), "business_name": u.business_name}


def refresh():
    """Reload the logged-in user from the database on every run (role/status changes apply immediately)."""
    user = current_user()
    if not user:
        return None
    with session_scope() as s:
        u = s.get(User, user["id"])
        if not u or not u.is_active:
            st.session_state.clear()
            return None
        st.session_state.user = _to_dict(u)
    return st.session_state.user


def _issue_token(s, user_id, purpose, hours):
    """Returns (link token, 6-digit code or None). Only the newest email works."""
    now = utcnow()
    for old in s.scalars(select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user_id, EmailVerificationToken.purpose == purpose,
            EmailVerificationToken.used_at.is_(None))):
        old.used_at = now
    token, code = new_token(), None
    row = EmailVerificationToken(user_id=user_id, token_hash=hash_token(token), purpose=purpose,
                                 expires_at=now + timedelta(hours=hours), attempts=0)
    if purpose == "verify":
        code = f"{secrets.randbelow(10 ** 6):06d}"
        row.code_hash = hash_token(f"{user_id}:{code}")
        row.code_expires_at = now + timedelta(minutes=config.VERIFY_CODE_MINUTES)
    s.add(row)
    return token, code


def _valid_token_row(s, token, purpose):
    row = s.scalar(select(EmailVerificationToken).where(
        EmailVerificationToken.token_hash == hash_token(token or ""), EmailVerificationToken.purpose == purpose))
    if not row or row.used_at is not None or row.expires_at < utcnow():
        return None
    return row


def _mark_verified(u):
    u.email_verified = True
    if u.email.lower() == config.OWNER_EMAIL:              # only a VERIFIED owner mailbox becomes Super Admin
        u.role, u.tenant_id, u.status = "Super Admin", None, "active"


def _check_code(s, user_id, purpose, code):
    """Checks a 6-digit code. Returns (row, None) on success or (None, message). Max 5 wrong tries per code."""
    code = (code or "").strip()
    if not (code.isdigit() and len(code) == 6):
        return None, "Enter the 6-digit code from your email."
    row = s.scalar(select(EmailVerificationToken).where(
        EmailVerificationToken.user_id == user_id, EmailVerificationToken.purpose == purpose,
        EmailVerificationToken.used_at.is_(None)).order_by(EmailVerificationToken.id.desc()).limit(1))
    if not row or not row.code_hash or not row.code_expires_at or row.code_expires_at < utcnow():
        return None, "This code has expired. Press 'Send a new code'."
    if (row.attempts or 0) >= config.MAX_CODE_ATTEMPTS:
        return None, "Too many wrong attempts. Press 'Send a new code'."
    if not hmac.compare_digest(row.code_hash, hash_token(f"{user_id}:{code}")):
        row.attempts = (row.attempts or 0) + 1
        return None, f"Wrong code. {config.MAX_CODE_ATTEMPTS - row.attempts} attempt(s) left."
    row.used_at = utcnow()
    return row, None


def verify_code(user, code):
    """Email-verification code typed by a logged-in, not-yet-verified user. Returns (ok, message)."""
    with session_scope() as s:
        u = s.get(User, user["id"])
        if not u:
            return False, "Account not found."
        if u.email_verified:
            return True, "Your email is already verified."
        row, err = _check_code(s, u.id, "verify", code)
        if err:
            return False, err
        _mark_verified(u)
        name, email, uid = u.name, u.email, u.id
    activity_service.audit({"id": uid, "email": email}, "Email verified (code)", "user", uid)
    email_service.send_welcome(name, email, uid)
    return True, "Email verified!"


# ---------------- login code (second step after the password) ----------------
def _issue_login_code(s, user_id):
    now = utcnow()
    for old in s.scalars(select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user_id, EmailVerificationToken.purpose == "login",
            EmailVerificationToken.used_at.is_(None))):
        old.used_at = now
    code = f"{secrets.randbelow(10 ** 6):06d}"
    s.add(EmailVerificationToken(user_id=user_id, token_hash=hash_token(new_token()), purpose="login", attempts=0,
                                 expires_at=now + timedelta(minutes=config.LOGIN_CODE_MINUTES),
                                 code_hash=hash_token(f"{user_id}:{code}"),
                                 code_expires_at=now + timedelta(minutes=config.LOGIN_CODE_MINUTES)))
    return code


def _send_login_code(user_id):
    with session_scope() as s:
        u = s.get(User, user_id)
        code, name, email = _issue_login_code(s, user_id), u.name, u.email
    ok, err = email_service.send_login_code(name, email, code, user_id)
    return ok, err


def resend_login_code():
    pending = st.session_state.get("pending_login")
    if not pending:
        return False, "Please log in again."
    ok, err = _send_login_code(pending["user_id"])
    return ok, "New code sent. Check your inbox (and spam)." if ok else f"Could not send email: {err}"


def cancel_login():
    st.session_state.pop("pending_login", None)


def verify_login_code(code):
    """Finishes login after the password step. Returns (ok, message)."""
    pending = st.session_state.get("pending_login")
    if not pending:
        return False, "Please log in again."
    with session_scope() as s:
        u = s.get(User, pending["user_id"])
        if not u or not u.is_active:
            return False, "Account not available."
        row, err = _check_code(s, u.id, "login", code)
        if err:
            return False, err
        u.last_login = utcnow()
        user = _to_dict(u)
    st.session_state.pop("pending_login", None)
    st.session_state.user = user
    activity_service.audit(user, "Logged in (email code)", "user", user["id"])
    return True, ""


def register(name, business, email, phone, password, confirm):
    """Returns (ok, message). On success the user is logged in and sees the 'verify your email' page."""
    name, business, email, phone = (name or "").strip(), (business or "").strip(), (email or "").strip().lower(), (phone or "").strip()
    err = ((not name and "Full name is required.") or (not business and "Business or agency name is required.")
           or (not valid_email(email) and "Enter a valid email address.") or (not valid_phone(phone) and "Enter a valid phone number.")
           or password_problem(password) or (password != confirm and "Passwords do not match."))
    if err:
        return False, err
    with session_scope() as s:
        u = s.scalar(select(User).where(func.lower(User.email) == email))
        if u and u.email_verified:
            return False, "This email is already registered. Please log in."
        if u:      # an earlier unverified attempt: let the new registrant take over
            u.name, u.business_name, u.phone, u.password_hash = name, business, phone, hash_password(password)
        else:
            u = User(email=email, name=name, business_name=business, phone=phone, password_hash=hash_password(password),
                     role="Agency Admin", email_verified=False, status="active")
            s.add(u); s.flush(); u.tenant_id = u.id
        uid = u.id
        token, code = _issue_token(s, uid, "verify", config.VERIFY_TOKEN_HOURS)
        st.session_state.user = _to_dict(u)
    ok, mail_err = email_service.send_verification(name, email, token, uid, code)
    activity_service.audit({"id": uid, "email": email}, "Registered", "user", uid)
    if ok:
        return True, "Account created. We sent a 6-digit code to your email."
    return True, f"Account created, but the verification email could not be sent ({mail_err}). Use 'Resend' below."


def resend_verification(user):
    with session_scope() as s:
        u = s.get(User, user["id"])
        if not u or u.email_verified:
            return False, "Already verified."
        token, code = _issue_token(s, u.id, "verify", config.VERIFY_TOKEN_HOURS)
        name, email = u.name, u.email
    ok, err = email_service.send_verification(name, email, token, user["id"], code)
    return ok, "New code sent. Check your inbox (and spam)." if ok else f"Could not send email: {err}"


def verify_email(token):
    """Called when the user opens the link. Returns (ok, message)."""
    with session_scope() as s:
        row = _valid_token_row(s, token, "verify")
        if not row:
            return False, "This verification link is invalid or has expired. Log in and press 'Resend'."
        u = s.get(User, row.user_id)
        row.used_at = utcnow()
        _mark_verified(u)
        name, email, uid = u.name, u.email, u.id
    activity_service.audit({"id": uid, "email": email}, "Email verified", "user", uid)
    email_service.send_welcome(name, email, uid)
    return True, "Email verified! You can now log in and choose a plan."


def login(email, password):
    email = (email or "").strip().lower()
    result, user, need_code = (False, "Invalid email or password."), None, None
    with session_scope() as s:
        u = s.scalar(select(User).where(func.lower(User.email) == email))
        if u and u.locked_until and u.locked_until > utcnow():
            return False, f"Too many failed attempts. Try again in {LOCK_MINUTES} minutes."
        if u and u.is_active and verify_password(password or "", u.password_hash):
            if needs_rehash(u.password_hash):
                u.password_hash = hash_password(password)
            u.failed_logins, u.locked_until = 0, None
            if config.LOGIN_OTP and u.email_verified:        # password OK -> now ask for the emailed code
                need_code = u.id
            else:
                u.last_login = utcnow()
                user = _to_dict(u)
            result = (True, "")
        elif u:
            u.failed_logins = (u.failed_logins or 0) + 1
            if u.failed_logins >= MAX_FAILS:
                u.failed_logins, u.locked_until = 0, utcnow() + timedelta(minutes=LOCK_MINUTES)
    if need_code:
        ok, err = _send_login_code(need_code)
        if not ok:
            return False, f"Could not send the login code ({err}). Please try again or contact support."
        st.session_state["pending_login"] = {"user_id": need_code, "email": email}
        return True, ""
    if user:
        st.session_state.user = user
        activity_service.audit(user, "Logged in", "user", user["id"])
    return result


def logout():
    user = current_user()
    if user:
        activity_service.audit(user, "Logged out", "user", user["id"])
    st.session_state.clear()


def request_reset(email):
    email = (email or "").strip().lower()
    with session_scope() as s:
        u = s.scalar(select(User).where(func.lower(User.email) == email))
        if u and u.email_verified:
            token, _ = _issue_token(s, u.id, "reset", config.RESET_TOKEN_HOURS)
            name, uid = u.name, u.id
        else:
            return          # same message either way (does not reveal which emails exist)
    email_service.send_reset(name, email, token, uid)


def token_is_valid(token, purpose):
    with session_scope() as s:
        return _valid_token_row(s, token, purpose) is not None


def reset_password(token, new_password):
    problem = password_problem(new_password)
    if problem:
        return False, problem
    with session_scope() as s:
        row = _valid_token_row(s, token, "reset")
        if not row:
            return False, "This reset link is invalid or has expired."
        u = s.get(User, row.user_id)
        u.password_hash, u.failed_logins, u.locked_until = hash_password(new_password), 0, None
        row.used_at = utcnow()
        uid, email = u.id, u.email
    activity_service.audit({"id": uid, "email": email}, "Password reset", "user", uid)
    return True, "Password changed. You can log in now."


def change_password(user, old, new):
    problem = password_problem(new)
    if problem:
        return False, problem
    with session_scope() as s:
        u = s.get(User, user["id"])
        if not u or not verify_password(old or "", u.password_hash):
            return False, "Current password is incorrect."
        u.password_hash = hash_password(new)
    activity_service.audit(user, "Changed password", "user", user["id"])
    return True, "Password changed."


# ---------------- team members (created by an Agency Admin inside their own agency) ----------------
def create_user(actor, name, email, password, role, client_id=None):
    require(actor, "users.manage")
    name, email = (name or "").strip(), (email or "").strip().lower()
    if role not in config.TEAM_ROLES:
        return False, "Invalid role."
    err = (not name and "Name is required.") or (not valid_email(email) and "Enter a valid email.") or password_problem(password)
    if err:
        return False, err
    tid = actor["tenant_id"]
    with session_scope() as s:
        team = s.scalar(select(func.count(User.id)).where(User.tenant_id == tid, User.id != tid)) or 0
        if team >= limits(actor)["max_team"]:
            return False, "Your plan's team-member limit is reached."
        if s.scalar(select(User.id).where(func.lower(User.email) == email)):
            return False, "That email already exists."
        if role == "Client User":
            if not client_id or not s.scalar(select(Client.id).where(Client.id == client_id, Client.tenant_id == tid)):
                return False, "Choose one of YOUR clients for a Client User."
        s.add(User(name=name, email=email, password_hash=hash_password(password), role=role, tenant_id=tid,
                   business_name=actor.get("business_name"), email_verified=True, status="active",
                   client_id=client_id if role == "Client User" else None))
    activity_service.audit(actor, "Created team member", "user", None, f"{email} ({role})")
    return True, "Team member created."


def list_users(actor):
    require(actor, "users.manage")
    with session_scope() as s:
        rows = s.scalars(select(User).where(User.tenant_id == actor["tenant_id"]).order_by(User.id))
        return [{"id": u.id, "name": u.name, "email": u.email, "role": u.role, "active": u.is_active} for u in rows]


def set_user_active(actor, user_id, active):
    require(actor, "users.manage")
    if user_id == actor["id"]:
        return False, "You cannot disable your own account."
    with session_scope() as s:
        u = s.get(User, user_id)
        if not u or u.tenant_id != actor["tenant_id"]:
            return False, "User not found."
        u.is_active = active
    activity_service.audit(actor, "Enabled user" if active else "Disabled user", "user", user_id)
    return True, "Updated."
