import streamlit as st
from services import subscription_service as subs
from utils import ui
from utils.authentication import current_user

ui.header("Subscription Plans", "Simple pricing. Pay manually, get approved by the owner, start right away")
plans = subs.list_plans()
if not plans:
    st.info("No plans are available yet.")
for col, p in zip(st.columns(max(1, len(plans))), plans):
    with col:
        ui.kpi(p.name, ui.fmt_pkr(p.price), f"{p.duration_days} days")
        st.markdown("\n".join(f"- {f.strip()}" for f in (p.features or "").splitlines() if f.strip()))
        st.caption(f"Up to {p.max_clients} clients · {p.max_social_accounts} social accounts · {p.max_team_users} team members")
st.write("")
if current_user():
    try:
        st.page_link("app_pages/subscribe.py", label="Choose a plan and pay →")
    except Exception:
        st.info("Complete the earlier steps to subscribe.")
else:
    st.page_link("app_pages/register.py", label="Create an account to subscribe →")
