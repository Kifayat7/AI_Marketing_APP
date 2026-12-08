import time
import streamlit as st
import config
from utils import ui, authentication as auth
from utils.authentication import current_user

user = current_user()
ui.header("Verify your email", "Enter the 6-digit code we sent you")
ui.show_flash()
st.info(f"We emailed a 6-digit code to **{user['email']}**. It expires in {config.VERIFY_CODE_MINUTES} minutes. "
        "Check your Spam folder if you don't see it.")
with st.form("otp"):
    code = st.text_input("Verification code", max_chars=6, placeholder="123456")
    go = st.form_submit_button("Verify", type="primary", use_container_width=True)
if go:
    ok, msg = auth.verify_code(user, code)
    if ok:
        ui.flash("Email verified! Next, choose a plan.")
        st.rerun()
    else:
        st.error(msg)
if st.button("Send a new code", use_container_width=True):
    if time.time() - st.session_state.get("_last_resend", 0) < 60:
        st.warning("Please wait a minute before requesting another code.")
    else:
        st.session_state["_last_resend"] = time.time()
        ok, msg = auth.resend_verification(user)
        (st.success if ok else st.error)(msg)
ui.dev_outbox(user["email"])
st.caption("You can also click the button inside the email instead of typing the code.")
st.divider()
ui.contact_box()
