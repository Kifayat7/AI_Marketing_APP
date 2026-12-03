from pathlib import Path
import streamlit as st
from config import Config
from database import get_db, init_db
from models import PaymentRequest, Role, User
from views import (
    analytics,
    calendar,
    campaigns,
    clients,
    content_studio,
    customers,
    dashboard,
    email_marketing,
    media_library,
    publishing,
    settings,
    social_accounts,
    ai_generator,
)
from utils.authentication import (
    approve_user_payment,
    authenticate_user,
    get_current_user,
    login_session,
    logout_session,
    register_user_with_verification,
    reject_user_payment,
    submit_payment_proof,
    verify_user_email_code,
)
from utils.helpers import log_activity, seed_demo_data
from utils.permissions import can_access_section


def _load_css() -> None:
    css_path = Config.ASSETS_DIR / "styles.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _get_payment_instructions() -> dict:
    if "payment_info" not in st.session_state:
        st.session_state["payment_info"] = {
            "pkr_fee": "2500 PKR",
            "pkr_details": "JazzCash / EasyPaisa / Bank Transfer: Add your account number & title here",
            "usd_fee": "$15 USD",
            "usd_details": "PayPal / Wise / Bank Wire: Add your USD payment details here",
        }
    return st.session_state["payment_info"]


def _render_login_screen() -> None:
    st.markdown(
        """
        <div class="hub-header">
            <h1>AI Marketing Hub</h1>
            <p>Multi-Client Marketing Command Center — Sign In, Verify Email & Activate Workspace</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.info("New users create an account, verify their email with a 6-digit code, and submit PKR or USD payment for admin approval.")

    col_form, col_demo = st.columns([1.3, 1])
    with col_form:
        tab_signin, tab_signup, tab_verify = st.tabs(["Sign In", "Create Account", "Verify Email"])

        with tab_signin:
            with st.form("login_form"):
                email = st.text_input("Email Address", placeholder="you@example.com")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

            if submitted:
                try:
                    with get_db() as db:
                        user, message = authenticate_user(db, email, password)
                        if user:
                            login_session(user)
                            log_activity(db, "User logged in", f"Role: {user.role.name}", user_id=user.id, client_id=user.client_id)
                            st.rerun()
                        else:
                            st.error(message)
                except Exception as exc:
                    st.error(f"Authentication error: {exc}")

        with tab_signup:
            with st.form("signup_form"):
                full_name = st.text_input("Full Name", placeholder="Your Name")
                reg_email = st.text_input("Valid Email Address", placeholder="name@example.com")
                workspace_name = st.text_input("Your Workspace / Brand Name", placeholder="My Brand Workspace")
                reg_password = st.text_input("Create Password", type="password", placeholder="At least 6 characters")
                reg_submitted = st.form_submit_button("Send Verification Code", type="primary", use_container_width=True)

                        if reg_submitted:
                try:
                    with get_db() as db:
                        ok, msg = register_user_with_verification(
                            db, full_name, reg_email, reg_password, workspace_name
                        )
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
                except Exception as exc:
                    st.error(f"Registration error: {exc}")
