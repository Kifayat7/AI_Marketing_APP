from pathlib import Path
import streamlit as st
from config import Config
from database import get_db, init_db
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
    authenticate_user,
    get_current_user,
    login_session,
    logout_session,
    register_user_with_verification,
    verify_user_email_code,
)
from utils.helpers import log_activity, seed_demo_data
from utils.permissions import can_access_section


def _load_css() -> None:
    css_path = Config.ASSETS_DIR / "styles.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _render_login_screen() -> None:
    st.markdown(
        """
        <div class="hub-header">
            <h1>AI Marketing Hub</h1>
            <p>Multi-Client Marketing Command Center — Cloud & Local Ready</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.info("Sign in with a verified account, or create a new account and verify your email.")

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
                        ok, msg = register_user_with_verification(db, full_name, reg_email, reg_password, workspace_name)
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
                except Exception as exc:
                    st.error(f"Registration error: {exc}")

        with tab_verify:
            with st.form("verify_form"):
                verify_email = st.text_input("Registered Email Address", placeholder="name@example.com")
                code = st.text_input("6-Digit Verification Code", placeholder="123456")
                verify_submitted = st.form_submit_button("Verify & Create Workspace", type="primary", use_container_width=True)

            if verify_submitted:
                try:
                    with get_db() as db:
                        ok, msg = verify_user_email_code(db, verify_email, code)
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
                except Exception as exc:
                    st.error(f"Verification error: {exc}")

    with col_demo:
        st.markdown('<div class="hub-card">', unsafe_allow_html=True)
        st.markdown("**Demo Accounts (Local Testing)**")
        st.caption("Super Admin: `admin@aimarketinghub.local` / `Admin@123`")
        st.caption("Content Creator: `creator@aimarketinghub.local` / `Creator@123`")
        st.caption("Client User: `claire@northwindroasters.example` / `Client@123`")
        st.markdown("</div>", unsafe_allow_html=True)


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
