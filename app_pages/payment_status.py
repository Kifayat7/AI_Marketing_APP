import pandas as pd
import streamlit as st
from services import payment_service
from services.subscription_service import access_state, STATE_LABELS
from utils import ui
from utils.authentication import current_user
from utils.helpers import fmt_dt

user = current_user()
state = access_state(user)
ui.header("Payment status", STATE_LABELS[state])
ui.show_flash()
msgs = {"payment_pending": ("info", "Your payment is waiting for the owner to verify it. You will get an email when it is approved or rejected."),
        "payment_rejected": ("error", "Your last payment was rejected. See the reason below and submit a new proof from 'Choose a plan'."),
        "expired": ("warning", "Your subscription has expired. Renew from 'Choose a plan'.")}
if state in msgs:
    getattr(st, msgs[state][0])(msgs[state][1])
rows = payment_service.my_payments(user)
if rows:
    st.dataframe(pd.DataFrame([{"Date": fmt_dt(r["date"]), "Plan": r["plan"], "Amount": ui.fmt_pkr(r["amount"]), "Method": r["method"],
                                "Reference": r["reference"], "Status": r["status"].title(), "Reason": r["reason"] or ""} for r in rows]),
                 use_container_width=True, hide_index=True)
else:
    st.caption("No payments yet.")
if st.button("🔄 Refresh status"):
    st.rerun()
st.divider()
ui.contact_box()
