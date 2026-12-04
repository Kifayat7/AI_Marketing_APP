from pathlib import Path
import streamlit as st

from config import Config
from database import SessionLocal, get_db, init_db
from models import PaymentRequest, User
from utils.authentication import authenticate_user, get_current_user, login_session, logout_session
from utils.helpers import can_access_section, log_activity, seed_demo_data
from views import (
    ai_generator,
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
)

OWNER_EMAIL = "kifayathussain0909@gmail.com"


def is_app_owner(user_dict: dict | None) -> bool:
    if not user_dict:
        return False
    return (user_dict.get("email") or "").strip().lower() == OWNER_EMAIL


def _load_css() -> None:
    css_file = Config.ASSETS_DIR / "style.css"
    if Path(css_file).exists():
        st.markdown(f"<style>{Path(css_file).read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _render_login_screen() -> None:
    st.markdown(
        f"""
        <div class="hub-header">
            <h1>{Config.APP_NAME}</h1>
            <p>Multi-Client Marketing Command Center — Sign In, Verify Email & Activate Workspace</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.info("New users create an account, verify their email with a 6-digit code, and submit PKR or USD payment for admin approval.")

    col_auth, col_info = st.columns([1.2, 1])

    with col_auth:
        tab_signin, tab_signup, tab_verify = st.tabs(["Sign In", "Create Account", "Verify Email"])

        with tab_signin:
            with st.form("signin_form"):
                email = st.text_input("Email Address", placeholder="you@example.com")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

            if submitted:
                try:
                    with get_db() as db:
                        user, message = authenticate_user(db, email, password)
                        if user:
                            login_session(user)
                            log_activity(
                                db,
                                "User logged in",
                                f"Role: {user.role.name if user.role else 'User'}",
                                user_id=user.id,
                                client_id=user.client_id,
                            )
                            st.rerun()
                        else:
                            st.error(message)
                except Exception as exc:
                    st.error(f"Authentication error: {exc}")

        with tab_signup:
            st.info("Use Create Account to register your account, then check your email for the 6-digit code.")

        with tab_verify:
            st.info("Use Verify Email to enter your 6-digit verification code and activate your account.")

    with col_info:
        with st.container(border=True):
            st.markdown("### Workspace Access Fee (PKR / USD)")
            st.markdown("**PKR:** 2500 PKR — JazzCash / EasyPaisa / Bank Transfer")
            st.markdown("**USD:** $15 USD — PayPal / Wise / Bank Wire")


def _render_payment_gate(user: dict) -> None:
    st.markdown(
        """
        <div class="hub-header">
            <h1>Workspace Payment & Approval</h1>
            <p>Complete your fee in PKR or USD and submit your transaction reference for Super Admin approval</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with get_db() as db:
        db_user = db.query(User).filter(User.id == user["id"]).first()
        if db_user and (
            db_user.is_payment_approved
            or (db_user.email or "").strip().lower() == OWNER_EMAIL
        ):
            login_session(db_user)
            st.rerun()

        latest_req = (
            db.query(PaymentRequest)
            .filter(PaymentRequest.user_id == user["id"])
            .order_by(PaymentRequest.submitted_at.desc())
            .first()
        )
        if latest_req:
            st.info(
                f"Latest request: **{latest_req.amount} {latest_req.currency}** via "
                f"**{latest_req.method}** (`{latest_req.reference}`) — Status: **{latest_req.status}**"
            )

    col_refresh, col_out = st.columns(2)
    if col_refresh.button("Check Approval Status", use_container_width=True):
        with get_db() as db:
            db_user = db.query(User).filter(User.id == user["id"]).first()
            if db_user and (
                db_user.is_payment_approved
                or (db_user.email or "").strip().lower() == OWNER_EMAIL
            ):
                login_session(db_user)
                st.rerun()
            else:
                st.info("Still pending Super Admin approval.")

    if col_out.button("Sign Out", use_container_width=True):
        logout_session()
        st.rerun()


def render_owner_dashboard(user_dict: dict) -> str | None:
    st.markdown("## Owner Command Center — Users & Payment Requests")
    st.caption(f"Signed in as App Owner: {user_dict.get('email', OWNER_EMAIL)}")

    top_l, top_r = st.columns([3, 1])
    switch_ws = top_l.toggle("Preview Marketing Workspace", value=False, key="owner_preview_ws")
    if top_r.button("Sign Out", use_container_width=True, key="owner_sign_out"):
        logout_session()
        st.rerun()

    if switch_ws:
        return "workspace"

    db = SessionLocal()
    try:
        all_users = db.query(User).order_by(User.id.desc()).all()
        pending_requests = (
            db.query(PaymentRequest)
            .filter(PaymentRequest.status == "pending")
            .order_by(PaymentRequest.id.desc())
            .all()
        )
        pending_users = [u for u in all_users if not getattr(u, "is_payment_approved", False)]
        approved_users = [u for u in all_users if getattr(u, "is_payment_approved", False)]

        c1, c2, c3 = st.columns(3)
        c1.metric("Total Users", len(all_users))
        c2.metric("Pending Requests", max(len(pending_requests), len(pending_users)))
        c3.metric("Approved Users", len(approved_users))

        st.markdown("### Pending Payment Requests")
        if not pending_requests and not pending_users:
            st.info("No pending payment requests right now.")
        else:
            for req in pending_requests:
                req_user = db.query(User).filter(User.id == req.user_id).first()
                email_label = req_user.email if req_user else f"User #{req.user_id}"
                with st.container(border=True):
                    st.write(
                        f"**{email_label}** — {req.amount} {req.currency} via "
                        f"**{req.method}** | Ref: `{req.reference}`"
                    )
                    if getattr(req, "notes", None):
                        st.caption(f"Notes: {req.notes}")
                    col_a, col_b = st.columns(2)
                    if col_a.button("Approve", key=f"approve_req_{req.id}"):
                        req.status = "approved"
                        if req_user:
                            req_user.is_payment_approved = True
                            req_user.is_active = True
                        db.commit()
                        st.rerun()
                    if col_b.button("Reject", key=f"reject_req_{req.id}"):
                        req.status = "rejected"
                        db.commit()
                        st.rerun()

        st.markdown("### All Registered Users")
        rows = [
            {
                "ID": u.id,
                "Name": u.full_name,
                "Email": u.email,
                "Verified": bool(getattr(u, "is_email_verified", False)),
                "Approved": bool(getattr(u, "is_payment_approved", False)),
                "Currency": getattr(u, "payment_currency", ""),
                "Amount": getattr(u, "payment_amount", 0.0),
                "Reference": getattr(u, "payment_reference", ""),
            }
            for u in all_users
        ]
        st.dataframe(rows, width="stretch")
    finally:
        db.close()

    return None


def main() -> None:
    st.set_page_config(
        page_title=Config.APP_NAME,
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _load_css()

    try:
        init_db()
        with get_db() as db:
            seed_demo_data(db)
    except Exception as exc:
        st.error(f"Database initialization failed: {exc}")
        st.stop()

    user = get_current_user()
    if not user:
        _render_login_screen()
        return

    with get_db() as db:
        db_user = db.query(User).filter(User.id == user["id"]).first()
        if not db_user or not db_user.is_active:
            logout_session()
            st.rerun()
        role_name = db_user.role.name if db_user.role else "Agency Admin"
        is_approved = (
            True
            if (role_name == "Super Admin" or (db_user.email or "").strip().lower() == OWNER_EMAIL)
            else bool(db_user.is_payment_approved)
        )
        user = {
            "id": db_user.id,
            "full_name": db_user.full_name,
            "email": db_user.email,
            "role": role_name,
            "client_id": db_user.client_id,
            "is_payment_approved": is_approved,
        }
        st.session_state["auth_user"] = user

    if not is_approved:
        _render_payment_gate(user)
        return

    if is_app_owner(user):
        if render_owner_dashboard(user) != "workspace":
            return

    with st.sidebar:
        logo_file = Config.ASSETS_DIR / "logo.png"
        if Path(logo_file).exists():
            st.image(str(logo_file), width=160)
        st.markdown(f"### {Config.APP_NAME}")
        st.caption(f"**{user['full_name']}** · `{user['role']}`")

        allowed_sections = [s for s in Config.NAV_SECTIONS if can_access_section(user["role"], s)]
        if "nav_section" not in st.session_state or st.session_state["nav_section"] not in allowed_sections:
            st.session_state["nav_section"] = allowed_sections[0]

        selected_section = st.radio(
            "Navigation",
            options=allowed_sections,
            key="nav_section",
            label_visibility="collapsed",
        )

        st.divider()
        theme_note = st.toggle("Compact Metric View", value=False, key="compact_metrics")
        if st.button("Sign Out", use_container_width=True):
            with get_db() as db:
                log_activity(db, "User logged out", user_id=user["id"], client_id=user.get("client_id"))
            logout_session()
            st.rerun()

    st.markdown(
        f"""
        <div class="hub-header">
            <h1>{selected_section}</h1>
            <p>AI Marketing Hub · Workspace: {user['role']}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    page_phase_map = {
        "Client Management": ("Phase 2", clients.render),
        "Social Media Accounts": ("Phase 3", social_accounts.render),
        "AI Content Generator": ("Phase 4", ai_generator.render),
        "Content Studio": ("Phase 5", content_studio.render),
        "Media Library": ("Phase 5", media_library.render),
        "Content Calendar": ("Phase 6", calendar.render),
        "Social Media Publishing": ("Phase 7", publishing.render),
        "Campaign Management": ("Phase 8", campaigns.render),
        "Email Marketing": ("Phase 8", email_marketing.render),
        "Customer Management": ("Phase 8", customers.render),
        "Analytics & Reports": ("Phase 9", analytics.render),
    }

    if selected_section == "Dashboard":
        dashboard.render(user, compact=theme_note)
    elif selected_section == "Settings":
        settings.render(user)
    elif selected_section in page_phase_map:
        phase_label, renderer = page_phase_map[selected_section]
        renderer(user, preview_mode=True, phase_label=phase_label)


if __name__ == "__main__":
    main()
