import streamlit as st
from utils import ui, authentication as auth

ui.header("Create your account", "Register, verify your email, choose a plan and start marketing")
_, mid, _ = st.columns([1, 1.6, 1])
with mid:
    with st.form("register"):
        name = st.text_input("Full name")
        business = st.text_input("Business or agency name")
        email = st.text_input("Email address")
        phone = st.text_input("Phone number", placeholder="+92 300 1234567")
        pw = st.text_input("Password (8+ characters, letters and numbers)", type="password")
        pw2 = st.text_input("Confirm password", type="password")
        ok = st.form_submit_button("Create account", type="primary", use_container_width=True)
    if ok:
        done, msg = auth.register(name, business, email, phone, pw, pw2)
        if done:
            ui.flash(msg)
            st.rerun()
        else:
            st.error(msg)
    st.page_link("app_pages/login.py", label="Already registered? Log in →")
    st.divider()
    ui.contact_box()
