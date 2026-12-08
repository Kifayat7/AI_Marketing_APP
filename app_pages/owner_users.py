import pandas as pd
import streamlit as st
from services import admin_service as adm
from utils import ui
from utils.authentication import current_user
from utils.permissions import require
from utils.helpers import fmt_dt

owner = current_user()
require(owner, "owner")
ui.header("Users & Subscriptions", "Control every account on the platform")
ui.show_flash()
T = st.tabs(["👥 Users", "🗓️ Subscriptions", "🧾 Audit log"])

with T[0]:
    term = st.text_input("Search by name, business or email")
    users = adm.list_agencies(owner, term)
    st.caption(f"{len(users)} account(s)")
    if users:
        st.dataframe(pd.DataFrame([{"Name": u["name"], "Business": u["business"], "Email": u["email"], "Phone": u["phone"],
                                    "Email verified": u["verified"], "State": u["state"], "Plan": u["plan"],
                                    "Expires": fmt_dt(u["expires"]) if u["expires"] else "-", "Joined": fmt_dt(u["joined"])} for u in users]),
                     use_container_width=True, hide_index=True)
        pick = st.selectbox("Manage an account", [u["id"] for u in users],
                            format_func=lambda i: next(f"{u['name']} ({u['email']})" for u in users if u["id"] == i))
        reason = st.text_input("Reason (shown to the user when suspending)")
        a, b, c = st.columns(3)
        for col, label, status in ((a, "✅ Activate / restore", "active"), (b, "⏸️ Suspend", "suspended"), (c, "⛔ Reject account", "rejected")):
            if col.button(label, use_container_width=True):
                ok, msg = adm.set_account_status(owner, pick, status, reason)
                ui.flash(msg, "success" if ok else "error")
                st.rerun()
        st.caption("Registration approval = approving their payment in Payment Management. Here you can also reject or suspend accounts.")

with T[1]:
    subs_ = adm.list_subscriptions(owner)
    if subs_:
        st.dataframe(pd.DataFrame([{"Agency": r["agency"], "Email": r["email"], "Plan": r["plan"], "Status": r["status"],
                                    "Start": fmt_dt(r["start"]), "Expires": fmt_dt(r["end"]), "Days left": r["days_left"]} for r in subs_]),
                     use_container_width=True, hide_index=True)
    else:
        st.caption("No subscriptions yet.")

with T[2]:
    log = adm.audit_log(owner)
    if log:
        st.dataframe(pd.DataFrame([{**r, "when": fmt_dt(r["when"])} for r in log]), use_container_width=True, hide_index=True)
    else:
        st.caption("Nothing logged yet.")
