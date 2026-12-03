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
                verify_submitted = st.form_submit_button("Verify Email", type="primary", use_container_width=True)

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
        info = _get_payment_instructions()
        st.markdown('<div class="hub-card">', unsafe_allow_html=True)
        st.markdown("**Workspace Access Fee (PKR / USD)**")
        st.caption(f"**PKR:** {info['pkr_fee']} — {info['pkr_details']}")
        st.caption(f"**USD:** {info['usd_fee']} — {info['usd_details']}")
        st.divider()
        st.markdown("**Local Demo Admin**")
        st.caption("Super Admin: `admin@aimarketinghub.local` / `Admin@123`")
        st.markdown("</div>", unsafe_allow_html=True)


def _render_payment_gate(user: dict) -> None:
    info = _get_payment_instructions()
    st.markdown(
        """
        <div class="hub-header">
            <h1>Payment & Approval Required</h1>
            <p>Complete your fee in PKR or USD and submit your transaction reference for Super Admin approval</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with get_db() as db:
        db_user = db.query(User).filter(User.id == user["id"]).first()
        if db_user and (db_user.is_payment_approved or (db_user.email or "").strip().lower() == "kifayathussain0909@gmail.com"):
            login_session(db_user)
            st.rerun()

        latest_req = (
            db.query(PaymentRequest)
            .filter(PaymentRequest.user_id == user["id"])
            .order_by(PaymentRequest.submitted_at.desc())
            .first()
        )
        latest_status = latest_req.status if latest_req else "Not Submitted"
        latest_ref = latest_req.reference_code if latest_req else ""

    c1, c2 = st.columns(2)
    with c1:
        st.info(f"**Pay in PKR ({info['pkr_fee']})**\n\n{info['pkr_details']}")
    with c2:
        st.info(f"**Pay in USD ({info['usd_fee']})**\n\n{info['usd_details']}")

    if latest_req:
        st.warning(f"Latest Payment Status: **{latest_status}** | Reference: `{latest_ref}` ({latest_req.amount} {latest_req.currency})")

    with st.form("submit_payment_form"):
        currency = st.selectbox("Currency", ["PKR", "USD"])
        method = st.selectbox(
            "Payment Method",
            ["JazzCash", "EasyPaisa", "Bank Transfer (PKR)", "PayPal / Wise / Card (USD)", "Other"],
        )
        amount = st.number_input("Amount Paid", min_value=1.0, step=10.0, value=2500.0 if currency == "PKR" else 15.0)
        reference_code = st.text_input("Transaction ID / Receipt Reference", placeholder="e.g., TXN-987654321")
        notes = st.text_input("Notes (Optional)", placeholder="Sender name or extra note")
        submitted = st.form_submit_button("Submit Payment for Approval", type="primary", use_container_width=True)

    if submitted:
        with get_db() as db:
            ok, msg = submit_payment_proof(db, user["id"], currency, amount, method, reference_code, notes)
            if ok:
                log_activity(db, "Submitted payment proof", f"{amount} {currency} ({reference_code})", user_id=user["id"], client_id=user.get("client_id"))
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

    col_refresh, col_out = st.columns(2)
    if col_refresh.button("Check Approval Status", use_container_width=True):
        with get_db() as db:
            db_user = db.query(User).filter(User.id == user["id"]).first()
            if db_user and (db_user.is_payment_approved or (db_user.email or "").strip().lower() == "kifayathussain0909@gmail.com"):
                login_session(db_user)
                st.rerun()
            else:
                st.info("Still pending Super Admin approval.")

    if col_out.button("Sign Out", use_container_width=True):
        logout_session()
        st.rerun()


def _render_admin_payment_approvals(admin_user: dict) -> None:
    info = _get_payment_instructions()
    with st.expander("Super Admin: Payment Approvals & Fee Settings (PKR / USD)", expanded=True):
        with st.form("fee_settings_form"):
            f1, f2 = st.columns(2)
            pkr_fee = f1.text_input("PKR Fee Label", value=info["pkr_fee"])
            usd_fee = f2.text_input("USD Fee Label", value=info["usd_fee"])
            pkr_details = st.text_input("PKR Payment Instructions", value=info["pkr_details"])
            usd_details = st.text_input("USD Payment Instructions", value=info["usd_details"])
            if st.form_submit_button("Update Payment Instructions"):
                st.session_state["payment_info"] = {
                    "pkr_fee": pkr_fee.strip() or "2500 PKR",
                    "pkr_details": pkr_details.strip(),
                    "usd_fee": usd_fee.strip() or "$15 USD",
                    "usd_details": usd_details.strip(),
                }
                st.success("Payment instructions updated.")

        with get_db() as db:
            users_list = db.query(User).order_by(User.created_at.desc()).all()
            role_map = {r.id: r.name for r in db.query(Role).all()}
            user_items = []
            for u in users_list:
                role_name = role_map.get(u.role_id, "Agency Admin")
                if role_name == "Super Admin":
                    continue
                latest_req = (
                    db.query(PaymentRequest)
                    .filter(PaymentRequest.user_id == u.id)
                    .order_by(PaymentRequest.submitted_at.desc())
                    .first()
                )
                user_items.append(
                    {
                        "id": u.id,
                        "full_name": u.full_name,
                        "email": u.email,
                        "verified": u.is_email_verified,
                        "approved": u.is_payment_approved,
                        "currency": latest_req.currency if latest_req else u.payment_currency,
                        "amount": latest_req.amount if latest_req else u.payment_amount,
                        "method": latest_req.method if latest_req else "-",
                        "ref": latest_req.reference_code if latest_req else u.payment_reference,
                        "status": latest_req.status if latest_req else ("Approved" if u.is_payment_approved else "Unpaid"),
                        "req_id": latest_req.id if latest_req else None,
                    }
                )

        if not user_items:
            st.caption("No customer accounts registered yet.")
            return

        for item in user_items:
            with st.container(border=True):
                st.markdown(
                    f"**{item['full_name']}** (`{item['email']}`) — Email Verified: `{item['verified']}` | "
                    f"Payment: `{item['amount']} {item['currency']}` ({item['method']}) | Ref: `{item['ref'] or 'None'}` | "
                    f"Status: **{item['status']}** | Access Approved: **`{item['approved']}`**"
                )
                b1, b2 = st.columns(2)
                if b1.button("Approve Access", key=f"approve_u_{item['id']}", type="primary"):
                    with get_db() as db:
                        ok, msg = approve_user_payment(db, item["id"], item["req_id"])
                        if ok:
                            log_activity(db, "Approved user payment", f"Approved {item['email']}", user_id=admin_user["id"])
                    st.success(msg)
                    st.rerun()
                if b2.button("Revoke / Reject", key=f"reject_u_{item['id']}"):
                    with get_db() as db:
                        ok, msg = reject_user_payment(db, item["id"], item["req_id"])
                        if ok:
                            log_activity(db, "Revoked user payment", f"Revoked {item['email']}", user_id=admin_user["id"])
                    st.warning(msg)
                    st.rerun()



def is_app_owner(user_dict) -> bool:
    return (user_dict.get("email") or "").strip().lower() == "kifayathussain0909@gmail.com"


def render_owner_dashboard(user_dict) -> None:
    import streamlit as st
    from database import SessionLocal
    from models import PaymentRequest, User

    st.markdown("## Owner Command Center — Users & Payment Requests")
    st.caption(f"Signed in as App Owner: {user_dict.get('email', 'kifayathussain0909@gmail.com')}")
    top_l, top_r = st.columns([3, 1])
    switch_ws = top_l.toggle("Preview Marketing Workspace", value=False)
    if top_r.button("Sign Out", use_container_width=True):
        logout_session()
        st.rerun()
    if switch_ws:
        return "workspace"

    db = SessionLocal()
    try:
        all_users = db.query(User).order_by(User.id.desc()).all()
        pending_requests = db.query(PaymentRequest).filter(PaymentRequest.status == "pending").order_by(PaymentRequest.id.desc()).all()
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
                    st.write(f"**{email_label}** — {req.amount} {req.currency} via **{req.method}** | Ref: `{req.reference}`")
                    if req.notes:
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
        is_approved = True if (role_name == "Super Admin" or (db_user.email or "").lower() == "kifayathussain0909@gmail.com") else bool(db_user.is_payment_approved)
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

    if user["role"] == "Super Admin" or (user.get("email") or "").lower() == "kifayathussain0909@gmail.com":
        _render_admin_payment_approvals(user)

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
