import streamlit as st
import config
from services import social_service as soc
from integrations import oauth
from utils import ui
from utils.authentication import current_user
from utils.permissions import can
from utils.helpers import fmt_dt

user = current_user()
ui.header("Social Media Accounts", "Connect each client's Facebook Page, Instagram and LinkedIn with the official login")
ui.show_flash()
cid, client = ui.client_picker(user)
CAN = can(user, "social.manage")
ICON = {"connected": "🟢 Connected", "expired": "🟠 Expired / needs reconnect", "disconnected": "⚪ Disconnected", "demo": "🧪 DEMO"}

t1, t2 = st.tabs(["🔗 Connected accounts", "➕ Connect an account"])
with t1:
    accts = soc.list_accounts(user, cid)
    if not accts:
        st.info("No accounts connected for this client yet. Use the next tab.")
    for a in accts:
        with st.container(border=True):
            c1, c2 = st.columns([3, 2])
            c1.markdown(f"**{ui.PLATFORM_ICON.get(a['platform'], '')} {a['platform']}: {a['name']}**  \n{ICON.get(a['status'], a['status'])}"
                        + (f" · token expires {fmt_dt(a['expires'])}" if a["expires"] else ""))
            if a["error"]:
                c1.caption(f"Last problem: {a['error']}")
            if CAN:
                b1, b2, b3 = c2.columns(3)
                if b1.button("Test", key=f"t{a['id']}"):
                    ok, msg = soc.check_account(user, a["id"]); ui.flash(msg, "success" if ok else "error"); st.rerun()
                if b2.button("Disconnect", key=f"d{a['id']}"):
                    ok, msg = soc.disconnect(user, a["id"]); ui.flash(msg, "success" if ok else "error"); st.rerun()
                if b3.button("Remove", key=f"r{a['id']}"):
                    ok, msg = soc.remove(user, a["id"]); ui.flash(msg, "success" if ok else "error"); st.rerun()

with t2:
    if not CAN:
        st.warning("You do not have permission to connect accounts."); st.stop()
    st.subheader("Official login (recommended)")
    st.caption("You sign in on Facebook or LinkedIn's own page. We only receive a permission token, never your password.")
    c1, c2 = st.columns(2)
    for col, key, label in ((c1, "meta", "Connect Facebook Pages + Instagram"), (c2, "linkedin", "Connect LinkedIn")):
        with col:
            if not oauth.configured(key):
                st.warning(f"{label.split(' ')[1]} login is not set up yet. The owner must add the app keys (see README, 'Social apps').")
            elif st.button(label, key=f"go_{key}", use_container_width=True):
                st.session_state["_oauth_url"] = (key, oauth.start_url(user, cid, key))
    pending = st.session_state.get("_oauth_url")
    if pending:
        st.link_button(f"➡️ Continue to {'Facebook' if pending[0] == 'meta' else 'LinkedIn'} (opens the official login)", pending[1], type="primary")
        st.caption("After approving, you return here and must log in once more. Your accounts will already be connected.")
    st.caption("Instagram must be a Professional (Business/Creator) account linked to a Facebook Page.")

    with st.expander("Advanced: connect with an access token you generated yourself"):
        st.caption("For testing or if you have your own Meta/LinkedIn developer app. Tokens are encrypted before saving.")
        with st.form("fbtok"):
            st.markdown("**Facebook Page**")
            pid = st.text_input("Page ID"); ptok = st.text_input("Page access token", type="password")
            go = st.form_submit_button("Connect Facebook Page")
        if go:
            ok, msg = soc.connect_facebook_token(user, cid, pid, ptok); ui.flash(msg, "success" if ok else "error"); st.rerun()
        with st.form("igtok"):
            st.markdown("**Instagram Professional account**")
            iid = st.text_input("Instagram business account ID"); itok = st.text_input("Access token (from the linked Page)", type="password")
            go = st.form_submit_button("Connect Instagram")
        if go:
            ok, msg = soc.connect_instagram_token(user, cid, iid, itok); ui.flash(msg, "success" if ok else "error"); st.rerun()
        with st.form("litok"):
            st.markdown("**LinkedIn**")
            ltok = st.text_input("Access token (w_member_social)", type="password")
            org = st.text_input("Company page ID (optional, needs organization permissions)")
            go = st.form_submit_button("Connect LinkedIn")
        if go:
            ok, msg = soc.connect_linkedin_token(user, cid, ltok, org); ui.flash(msg, "success" if ok else "error"); st.rerun()

    with st.expander("Try it without real accounts (DEMO)"):
        plat = st.selectbox("Platform", config.PLATFORMS, key="demo_plat")
        if st.button("Add demo account"):
            ok, msg = soc.add_demo_account(user, cid, plat); ui.flash(msg, "success" if ok else "error"); st.rerun()
        st.caption("Posts to demo accounts are marked published but are NEVER sent to Facebook, Instagram or LinkedIn.")
