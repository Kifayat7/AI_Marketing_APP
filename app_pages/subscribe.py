import streamlit as st
import config
from services import subscription_service as subs, payment_service, email_service
from utils import ui
from utils.authentication import current_user

user = current_user()
ui.header("Choose your plan", "Pay with JazzCash, EasyPaisa or bank transfer, then upload your proof. Renewals start after your current period ends")
ui.show_flash()
plans = subs.list_plans()
if not plans:
    st.warning("No plans are available right now. Please contact the owner.")
    ui.contact_box(); st.stop()

for col, p in zip(st.columns(len(plans)), plans):
    with col:
        ui.kpi(p.name, ui.fmt_pkr(p.price), f"{p.duration_days} days · {p.max_clients} clients · {p.max_team_users} team members")
        st.markdown("\n".join(f"- {f.strip()}" for f in (p.features or "").splitlines() if f.strip()))
pid = st.radio("Select a plan", [p.id for p in plans], horizontal=True,
               format_func=lambda i: next(f"{p.name}: {ui.fmt_pkr(p.price)}" for p in plans if p.id == i))
plan = next(p for p in plans if p.id == pid)

st.subheader("Payment instructions")
st.markdown(f"Send **{ui.fmt_pkr(plan.price)}** to one of the accounts below, then fill in the form.")
shown = {k: v for k, v in config.PAYMENT_INFO.items() if v}
if shown:
    for k, v in shown.items():
        st.write(f"**{k}:** {v}")
else:
    st.warning("Payment account details are not configured yet. Please contact the owner on WhatsApp.")
if st.button("📧 Email me these instructions"):
    ok, msg = email_service.send_payment_instructions(user["name"], user["email"], plan.name, plan.price, user["id"])
    (st.success("Instructions emailed.") if ok else st.error(f"Could not send: {msg}"))
    ui.dev_outbox(user["email"])

st.subheader("Submit payment proof")
with st.form("pay"):
    method = st.selectbox("Payment method", config.PAYMENT_METHODS)
    ref = st.text_input("Payment reference / transaction ID")
    shot = st.file_uploader("Payment screenshot (JPG, PNG or PDF, max 5 MB)", type=["jpg", "jpeg", "png", "pdf"])
    ok = st.form_submit_button("Submit for review", type="primary")
if ok:
    done, msg = payment_service.submit_payment(user, plan.id, method, ref, shot)
    if done:
        ui.flash(msg)
        st.rerun()
    else:
        st.error(msg)
st.caption("Uploading a receipt does not activate your account. The owner must verify and approve it first.")
st.divider()
ui.contact_box()
