import time
import streamlit as st
import config
from utils import ui, authentication as auth

ui.header("Welcome back", "Log in to your AI Marketing Hub account")
ui.show_flash()
_, mid, _ = st.columns([1, 1.6, 1])
with mid:
    pending = st.session_state.get("pending_login")
    if pending:
        # ----- step 2: the 6-digit code from the email -----
        e = pending["email"]
        st.info(f"Step 2 of 2: we emailed a 6-digit login code to **{e[0]}***{e[e.index('@'):]}**. It expires in {config.LOGIN_CODE_MINUTES} minutes. "
                "Check Spam if you don't see it.")
        with st.form("login_code"):
            code = st.text_input("Login code", max_chars=6, placeholder="123456")
            go = st.form_submit_button("Verify and log in", type="primary", use_container_width=True)
        if go:
            ok, msg = auth.verify_login_code(code)
            if ok:
                st.rerun()
            else:
                st.error(msg)
        c1, c2 = st.columns(2)
        if c1.button("Send a new code", use_container_width=True):
            if time.time() - st.session_state.get("_last_login_resend", 0) < 60:
                st.warning("Please wait a minute before requesting another code.")
            else:
                st.session_state["_last_login_resend"] = time.time()
                ok, msg = auth.resend_login_code()
                (st.success if ok else st.error)(msg)
        if c2.button("← Use a different account", use_container_width=True):
            auth.cancel_login(); st.rerun()
        ui.dev_outbox(e)
    else:
        # ----- step 1: email + password -----
        with st.form("login"):
            email = st.text_input("Email")
            pw = st.text_input("Password", type="password")
            ok = st.form_submit_button("Login", type="primary", use_container_width=True)
        if ok:
            done, msg = auth.login(email, pw)
            if done:
                st.rerun()
            else:
                st.error(msg)
        with st.expander("Forgot password?"):
            r_email = st.text_input("Your account email", key="r_email")
            if st.button("Email me a reset link"):
                auth.request_reset(r_email)
                st.success("If that email is registered and verified, a reset link was sent.")
                ui.dev_outbox(r_email)
        st.page_link("app_pages/register.py", label="New here? Create an account →")
    st.divider()
    ui.contact_box()
