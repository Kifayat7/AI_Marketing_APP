import pandas as pd
import streamlit as st
from services import subscription_service as subs, payment_service
from sqlalchemy import select, func
from database import session_scope
from models import Client, User
from utils import ui
from utils.authentication import current_user
from utils.helpers import fmt_dt

user = current_user()
ui.header("My Subscription", "Plan, expiry date and payment history")
sm = subs.summary(user)
if sm:
    c = st.columns(3)
    with c[0]: ui.kpi("Plan", sm["plan"])
    with c[1]: ui.kpi("Expires", fmt_dt(sm["end"]).split(",")[0], f"{sm['days_left']} days left")
    with c[2]: ui.kpi("Started", fmt_dt(sm["start"]).split(",")[0])
    with session_scope() as s:
        used_c = s.scalar(select(func.count(Client.id)).where(Client.tenant_id == user["tenant_id"])) or 0
        used_t = (s.scalar(select(func.count(User.id)).where(User.tenant_id == user["tenant_id"])) or 1) - 1
    st.write(f"**Clients:** {used_c} / {sm['max_clients']}  ·  **Team members:** {used_t} / {sm['max_team']}  ·  "
             f"**Social accounts allowed:** {sm['max_social']}")
    if sm["days_left"] <= 7:
        st.warning("Your subscription ends soon. Renew to keep access.")
try:
    st.page_link("app_pages/subscribe.py", label="Renew or change plan →")
except Exception:
    pass
st.subheader("Payment history")
rows = payment_service.my_payments(user)
if rows:
    st.dataframe(pd.DataFrame([{"Date": fmt_dt(r["date"]), "Plan": r["plan"], "Amount": ui.fmt_pkr(r["amount"]),
                                "Reference": r["reference"], "Status": r["status"].title()} for r in rows]),
                 use_container_width=True, hide_index=True)
else:
    st.caption("No payments yet.")
