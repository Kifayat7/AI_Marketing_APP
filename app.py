"""AI Marketing Hub: entry point. Decides which pages each visitor may see (public, account flow, user, owner)."""
import streamlit as st
import config

st.set_page_config(page_title=config.APP_NAME, page_icon="🚀", layout="wide")

from database import init_db
from utils import ui, authentication as auth
from utils.permissions import can_view
from services.subscription_service import access_state, summary, STATE_LABELS


@st.cache_resource
def _setup():
    init_db()
    return True


_setup()
ui.load_css()


@st.cache_resource
def _scheduler():
    """Checks every minute for scheduled posts that are due. Works only while this app is running."""
    if not config.ENABLE_SCHEDULER:
        return None
    from apscheduler.schedulers.background import BackgroundScheduler
    from services.publishing_service import publish_due
    sch = BackgroundScheduler(timezone="UTC")
    sch.add_job(lambda: publish_due(), "interval", seconds=60, id="publish_due", max_instances=1, coalesce=True)
    sch.start()
    return sch


_scheduler()


# ---------------- links from emails: ?verify=TOKEN and ?reset=TOKEN ----------------
def _centered():
    return st.columns([1, 1.6, 1])[1]


def email_link_screens():
    qp = st.query_params
    if qp.get("verify"):
        tok = qp["verify"]
        if st.session_state.get("_vtok") != tok:          # a token works once, so remember the result
            st.session_state["_vtok"] = tok
            st.session_state["_vres"] = auth.verify_email(tok)
        ok, msg = st.session_state["_vres"]
        with _centered():
            ui.header("Email verification", "")
            (st.success if ok else st.error)(msg)
            if st.button("Continue to the app", type="primary"):
                st.query_params.clear(); st.session_state.pop("_vtok", None); st.rerun()
        st.stop()
    if qp.get("reset"):
        tok = qp["reset"]
        with _centered():
            ui.header("Choose a new password", "")
            if st.session_state.get("_reset_done"):
                st.success("Password changed. You can log in now.")
            elif not auth.token_is_valid(tok, "reset"):
                st.error("This reset link is invalid or has expired.")
            else:
                with st.form("reset"):
                    p1 = st.text_input("New password", type="password")
                    p2 = st.text_input("Confirm new password", type="password")
                    go = st.form_submit_button("Change password", type="primary")
                if go:
                    if p1 != p2:
                        st.error("Passwords do not match.")
                    else:
                        ok, msg = auth.reset_password(tok, p1)
                        if ok:
                            st.session_state["_reset_done"] = True; st.rerun()
                        else:
                            st.error(msg)
            if st.button("Back to login"):
                st.query_params.clear(); st.session_state.pop("_reset_done", None); st.rerun()
        st.stop()


def oauth_screen():
    """Facebook / LinkedIn send the user back here with ?code=...&state=..."""
    qp = st.query_params
    if not (qp.get("state") and (qp.get("code") or qp.get("error"))):
        return
    key = qp["state"]
    if st.session_state.get("_ostate") != key:                  # the code works once: remember the result
        st.session_state["_ostate"] = key
        if qp.get("error"):
            st.session_state["_ores"] = (False, "The connection was cancelled or refused: " + qp.get("error_description", qp["error"]))
        else:
            from integrations import oauth
            st.session_state["_ores"] = oauth.handle_callback(qp["code"], key)
    ok, msg = st.session_state["_ores"]
    with _centered():
        ui.header("Social account connection", "")
        (st.success if ok else st.error)(msg)
        st.caption("Please log in again to continue. Your accounts are saved." if ok else "Go to Social Media Accounts and try again.")
        if st.button("Continue to the app", type="primary"):
            st.query_params.clear(); st.session_state.pop("_ostate", None); st.rerun()
    st.stop()


email_link_screens()
oauth_screen()


def P(key, title, icon, default=False):
    return st.Page(f"app_pages/{key}.py", title=title, icon=icon, url_path=key, default=default)


HUB = [("dashboard", "Dashboard", "📊"), ("clients", "Client Management", "👥"), ("social_accounts", "Social Media Accounts", "🔗"),
       ("content_studio", "Content Studio", "🎨"), ("ai_generator", "AI Content Generator", "🤖"), ("content_calendar", "Content Calendar", "📅"),
       ("publishing", "Social Media Publishing", "📤"), ("campaigns", "Campaign Management", "🎯"),
       ("email_marketing", "Email Marketing", "✉️"), ("customers", "Customer Management", "🧑‍🤝‍🧑"),
       ("analytics", "Analytics & Reports", "📈"), ("media_library", "Media Library", "🖼️"), ("settings", "Settings", "⚙️")]

user = auth.refresh()
state = access_state(user) if user else None

if not user:
    pages = [P("login", "Login", "🔐", True), P("register", "Create Account", "📝"), P("plans", "Subscription Plans", "💳"),
             P("about", "About the Platform", "ℹ️"), P("contact", "Contact & Support", "📞")]
elif user["role"] == "Super Admin":
    pages = [P("owner_dashboard", "Platform Overview", "🏠", True), P("owner_payments", "Payment Management", "💰"),
             P("owner_users", "Users & Subscriptions", "👥"), P("owner_plans", "Plans & Fees", "🏷️"),
             P("owner_tickets", "Support Tickets", "🎫"), P("clients", "Client Management", "🗂️"), P("settings", "Settings", "⚙️")]
elif state == "active":
    pages = [P(k, t, i, k == "dashboard") for k, t, i in HUB if can_view(user, k)]
    if can_view(user, "subscription"):
        pages.append(P("subscription", "My Subscription", "💳"))
        pages.append(P("subscribe", "Renew / Change Plan", "🔄"))
    pages.append(P("contact", "Contact & Support", "📞"))
elif user["role"] != "Agency Admin" or state in ("suspended", "rejected"):
    pages = [P("account_blocked", "Account notice", "⚠️", True), P("contact", "Contact & Support", "📞")]
elif state == "email_pending":
    pages = [P("verify_email", "Verify Email", "✉️", True), P("contact", "Contact & Support", "📞")]
elif state == "plan_needed":
    pages = [P("subscribe", "Choose a Plan", "💳", True), P("contact", "Contact & Support", "📞")]
elif state == "payment_pending":
    pages = [P("payment_status", "Payment Status", "⏳", True), P("contact", "Contact & Support", "📞")]
else:   # payment_rejected / expired
    pages = [P("payment_status", "Payment Status", "⏳", True), P("subscribe", "Choose a Plan", "💳"),
             P("contact", "Contact & Support", "📞")]

nav = st.navigation(pages)

with st.sidebar:
    st.markdown("---")
    if user:
        st.caption(f"👤 {user['name']}  \n{user['role']} · {STATE_LABELS.get(state, '')}")
        sm = summary(user) if state == "active" and user["role"] != "Super Admin" else None
        if sm:
            st.caption(f"📅 {sm['plan']}: {sm['days_left']} days left")
        if st.button("Logout", use_container_width=True):
            auth.logout()
            st.rerun()
    st.link_button("💬 WhatsApp support", config.WHATSAPP_URL, use_container_width=True)

nav.run()
