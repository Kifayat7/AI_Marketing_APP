import pandas as pd
import plotly.express as px
import streamlit as st
from services import admin_service as adm, subscription_service as subs
from utils import ui
from utils.authentication import current_user
from utils.permissions import require
from utils.helpers import fmt_dt

owner = current_user()
require(owner, "owner")
ui.header("Platform Overview", f"Welcome, {owner['name']}. You are the owner of this platform")
ui.show_flash()
st_ = adm.platform_stats(owner)

rows = [[("Registered agencies", st_["agencies"], ""), ("Verified users", st_["verified"], f"{st_['unverified']} not verified yet"),
         ("Active subscriptions", st_["active"], f"{st_['expiring']} expiring within 7 days")],
        [("Pending payments", st_["pending_payments"], "need your review"), ("Total revenue", ui.fmt_pkr(st_["revenue"]), "approved payments"),
         ("This month", ui.fmt_pkr(st_["monthly"]), "")],
        [("Open support tickets", st_["open_tickets"], ""), ("Clients (all agencies)", st_["clients"], ""),
         ("Posts (all agencies)", st_["posts"], "")]]
for row in rows:
    for col, (l, v, s) in zip(st.columns(3), row):
        with col:
            ui.kpi(l, v, s)
    st.write("")

c1, c2 = st.columns(2)
if not st_["signups"].empty:
    c1.plotly_chart(px.bar(st_["signups"], x="day", y="signups", title="Registrations per day",
                           color_discrete_sequence=["#6d4aff"]), use_container_width=True)
if not st_["revenue_by_month"].empty:
    c2.plotly_chart(px.bar(st_["revenue_by_month"], x="month", y="amount", title="Revenue by month (PKR)",
                           color_discrete_sequence=["#3b82f6"]), use_container_width=True)

st.subheader("🔔 Notifications")
notes = adm.unread_notifications(owner)
if notes:
    st.dataframe(pd.DataFrame([(fmt_dt(a), b, c) for a, b, c in notes], columns=["When", "Title", "Details"]),
                 use_container_width=True, hide_index=True)
    if st.button("Mark all as read"):
        adm.unread_notifications(owner, mark_read=True)
        st.rerun()
else:
    st.caption("No new notifications.")

st.subheader("🛠️ Maintenance")
st.caption("Marks expired subscriptions and emails reminders (also done automatically by worker.py).")
if st.button("Run maintenance now"):
    r = subs.run_maintenance()
    st.success(f"Expired: {r['expired']} · Reminders sent: {r['reminders']}")
