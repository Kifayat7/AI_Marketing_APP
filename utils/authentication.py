from datetime import datetime
import streamlit as st
from sqlalchemy.orm import Session
from config import Config
from models import Client, ClientSetting, PaymentRequest, Role, User
from utils.email_verification import (
    generate_verification_code,
    is_valid_email,
    send_verification_email,
    verification_expiry,
)
from utils.security import hash_password, verify_password


def authenticate_user(db: Session, email: str, password: str) -> tuple[User | None, str]:
    """Authenticate an active, email-verified user by email and password."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        return None, "Please enter both email and password."
    user = db.query(User).filter(User.email == clean_email, User.is_active.is_(True)).first()
    if not user:
        return None, "Invalid email or password."
    if not verify_password(password, user.password_hash):
        return None, "Invalid email or password."
    if not user.is_email_verified:
        return None, "Email not verified yet. Open the Verify Email tab and enter your 6-digit code."
    user.last_login = datetime.utcnow()
    db.flush()
    return user, ""


def register_user_with_verification(
    db: Session,
    full_name: str,
    email: str,
    password: str,
    workspace_name: str,
) -> tuple[bool, str]:
    """Register a user with a valid email and send a 6-digit verification code."""
    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()
    clean_workspace = (workspace_name or "").strip() or f"{clean_name or 'User'} Workspace"

    if not clean_name:
        return False, "Please enter your full name."
    if not is_valid_email(clean_email):
        return False, "Please enter a valid email address."
    if len(password or "") < 6:
        return False, "Password must be at least 6 characters long."

    existing = db.query(User).filter(User.email == clean_email).first()
    if existing:
        return False, "An account with this email already exists. Try signing in or verifying your email."

    role = db.query(Role).filter(Role.name == "Agency Admin").first() or db.query(Role).first()
    if not role:
        return False, "Roles are not initialized yet."

    code = generate_verification_code()
    new_user = User(
        full_name=clean_name,
        email=clean_email,
        password_hash=hash_password(password),
        role_id=role.id,
        client_id=None,
        is_active=True,
        is_email_verified=False,
        is_payment_approved=False,
        verification_code=code,
        verification_expires_at=verification_expiry(30),
    )
    db.add(new_user)
    db.flush()

    st.session_state[f"pending_workspace_{clean_email}"] = clean_workspace
    sent, msg = send_verification_email(clean_email, code)
    if not sent:
        return True, f"Account created, but email could not be sent ({msg}). Code for testing: {code}"
    return True, f"Account created. {msg}"


def verify_user_email_code(db: Session, email: str, code: str) -> tuple[bool, str]:
    """Verify 6-digit code and create a dedicated isolated Client workspace for the user."""
    clean_email = (email or "").strip().lower()
    clean_code = (code or "").strip()
    if not clean_email or not clean_code:
        return False, "Enter both your email address and the 6-digit verification code."

    user = db.query(User).filter(User.email == clean_email).first()
    if not user:
        return False, "No account found with that email."
    if user.is_email_verified and user.client_id:
        return True, "This email is already verified. Sign in to submit payment or open your workspace."
    if not user.verification_code or user.verification_code != clean_code:
        return False, "Invalid verification code."
    if user.verification_expires_at and datetime.utcnow() > user.verification_expires_at:
        return False, "Verification code expired. Register again to get a new code."

    user.is_email_verified = True
    user.verification_code = None
    user.verification_expires_at = None

    if not user.client_id:
        desired_name = st.session_state.pop(f"pending_workspace_{clean_email}", None) or f"{user.full_name} Workspace"
        unique_name = desired_name
        suffix = 2
        while db.query(Client).filter(Client.business_name == unique_name).first():
            unique_name = f"{desired_name} ({suffix})"
            suffix += 1

        workspace = Client(
            owner_user_id=user.id,
            business_name=unique_name,
            contact_person=user.full_name,
            email=user.email,
            category="General",
            is_active=True,
        )
        db.add(workspace)
        db.flush()
        db.add(ClientSetting(client_id=workspace.id, timezone=Config.DEFAULT_TIMEZONE, demo_mode=False))
        user.client_id = workspace.id

    db.flush()
    return True, "Email verified and your workspace is created. Sign in and submit your PKR or USD payment for admin approval."


def submit_payment_proof(
    db: Session,
    user_id: int,
    currency: str,
    amount: float,
    method: str,
    reference_code: str,
    notes: str = "",
) -> tuple[bool, str]:
    clean_ref = (reference_code or "").strip()
    if not clean_ref:
        return False, "Please enter your Transaction ID or payment reference."
    if amount <= 0:
        return False, "Please enter a valid payment amount greater than 0."

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return False, "User account not found."

    req = PaymentRequest(
        user_id=user.id,
        currency=currency,
        amount=float(amount),
        method=(method or "Bank / Wallet").strip(),
        reference_code=clean_ref,
        notes=(notes or "").strip(),
        status="Pending",
    )
    db.add(req)

    user.payment_currency = currency
    user.payment_amount = float(amount)
    user.payment_reference = clean_ref
    user.payment_notes = (notes or "").strip()
    db.flush()
    return True, "Payment details submitted. Waiting for Super Admin verification."


def approve_user_payment(db: Session, user_id: int, request_id: int | None = None) -> tuple[bool, str]:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return False, "User not found."

    user.is_payment_approved = True
    if request_id:
        req = db.query(PaymentRequest).filter(PaymentRequest.id == request_id).first()
        if req:
            req.status = "Approved"
            req.reviewed_at = datetime.utcnow()
    else:
        pending_reqs = db.query(PaymentRequest).filter(PaymentRequest.user_id == user.id, PaymentRequest.status == "Pending").all()
        for r in pending_reqs:
            r.status = "Approved"
            r.reviewed_at = datetime.utcnow()

    db.flush()
    return True, f"Access approved for {user.email}."


def reject_user_payment(db: Session, user_id: int, request_id: int | None = None) -> tuple[bool, str]:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return False, "User not found."

    user.is_payment_approved = False
    if request_id:
        req = db.query(PaymentRequest).filter(PaymentRequest.id == request_id).first()
        if req:
            req.status = "Rejected"
            req.reviewed_at = datetime.utcnow()
    db.flush()
    return True, f"Payment marked as rejected/unapproved for {user.email}."


def login_session(user: User) -> None:
    """Store authenticated user metadata in Streamlit session state."""
    st.session_state["auth_user"] = {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": "Super Admin" if (user.email or "").lower() == "kifayathussain0909@gmail.com" else (user.role.name if user.role else "Agency Admin"),
        "client_id": user.client_id,
        "is_payment_approved": bool(user.is_payment_approved),
    }


def logout_session() -> None:
    """Clear authentication and active workspace state."""
    for key in ("auth_user", "active_client_id", "nav_section", "payment_info"):
        st.session_state.pop(key, None)


def get_current_user() -> dict | None:
    """Return the active authenticated user dictionary or None."""
    return st.session_state.get("auth_user")
