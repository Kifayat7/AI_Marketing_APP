import streamlit as st
import config
from services import support_service as sup
from utils import ui
from utils.authentication import current_user
from utils.permissions import require
from utils.helpers import fmt_dt

owner = current_user()
require(owner, "owner")
ui.header("Support Tickets", "Reply to users. They are notified by email")
ui.show_flash()
flt = st.selectbox("Status", ["All"] + config.TICKET_STATUSES, index=0)
tickets = sup.all_tickets(owner, None if flt == "All" else flt)
st.caption(f"{len(tickets)} ticket(s)")
if not tickets:
    st.info("No tickets."); st.stop()
st.dataframe([{"Ticket": t["code"], "User": t["user"], "Email": t["email"], "Category": t["category"],
               "Subject": t["subject"], "Status": t["status"], "Updated": fmt_dt(t["updated"])} for t in tickets],
             use_container_width=True, hide_index=True)
pick = st.selectbox("Open ticket", [t["id"] for t in tickets],
                    format_func=lambda i: next(f"{t['code']}: {t['subject']} ({t['user']})" for t in tickets if t["id"] == i))
th = sup.thread(owner, pick)
st.markdown(f"**{th['ticket']['code']}** · {th['ticket']['category']} · **{th['ticket']['status']}**")
for staff, msg, when in th["messages"]:
    with st.chat_message("assistant" if staff else "user"):
        st.caption(("You (owner)" if staff else "User") + " · " + fmt_dt(when))
        st.write(msg)
with st.form(f"owner_reply_{pick}"):
    reply = st.text_area("Reply (leave empty to only change the status)")
    cur = th["ticket"]["status"]
    new_status = st.selectbox("Set status", config.TICKET_STATUSES, index=config.TICKET_STATUSES.index(cur))
    ok = st.form_submit_button("Send / Save", type="primary")
if ok:
    done, msg = sup.owner_reply(owner, pick, reply, new_status)
    ui.flash(msg, "success" if done else "error")
    st.rerun()
