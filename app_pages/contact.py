import streamlit as st
import config
from services import support_service as sup
from utils import ui
from utils.authentication import current_user
from utils.helpers import fmt_dt

user = current_user()
ui.header("Contact & Support", "We are here to help")
ui.show_flash()

tabs = ["📞 Contact owner"] + (["🎫 Submit a ticket", "📂 My tickets"] if user else [])
T = dict(zip(tabs, st.tabs(tabs)))

with T["📞 Contact owner"]:
    st.markdown(f"### {config.OWNER_NAME}\n**Email:** {config.OWNER_EMAIL}  \n**Phone / WhatsApp:** {config.OWNER_PHONE_DISPLAY}")
    c1, c2 = st.columns(2)
    c1.link_button("💬 Contact via WhatsApp", config.WHATSAPP_URL, use_container_width=True)
    c2.link_button("✉️ Send Email", config.MAILTO_URL, use_container_width=True)
    if not user:
        st.info("Log in to submit a support ticket and track its status.")


def show_thread(t, can_reply):
    st.markdown(f"**{t['ticket']['code']}** · {t['ticket']['category']} · status: **{t['ticket']['status']}**")
    for staff, msg, when in t["messages"]:
        with st.chat_message("assistant" if staff else "user"):
            st.caption(("Support" if staff else "You") + " · " + fmt_dt(when))
            st.write(msg)


if user:
    with T["🎫 Submit a ticket"]:
        with st.form("ticket"):
            st.text_input("Your name", user["name"], disabled=True)
            st.text_input("Registered email", user["email"], disabled=True)
            cat = st.selectbox("Issue category", config.TICKET_CATEGORIES)
            subject = st.text_input("Subject")
            message = st.text_area("Message", height=150)
            ok = st.form_submit_button("Submit Support Ticket", type="primary")
        if ok:
            done, msg, _ = sup.create_ticket(user, cat, subject, message)
            if done:
                ui.flash(msg)
                st.rerun()
            else:
                st.error(msg)

    with T["📂 My tickets"]:
        tickets = sup.my_tickets(user)
        if not tickets:
            st.caption("You have no tickets yet.")
        else:
            st.dataframe([{"Ticket": t["code"], "Subject": t["subject"], "Category": t["category"], "Status": t["status"],
                           "Updated": fmt_dt(t["updated"])} for t in tickets], use_container_width=True, hide_index=True)
            pick = st.selectbox("Open a ticket", [t["id"] for t in tickets],
                                format_func=lambda i: next(f"{t['code']}: {t['subject']}" for t in tickets if t["id"] == i))
            th = sup.thread(user, pick)
            show_thread(th, True)
            if th["ticket"]["status"] != "Closed":
                with st.form(f"reply_{pick}"):
                    msg = st.text_area("Add a reply")
                    sent = st.form_submit_button("Send reply")
                if sent:
                    done, m = sup.user_reply(user, pick, msg)
                    if done:
                        ui.flash(m)
                        st.rerun()
                    else:
                        st.error(m)
