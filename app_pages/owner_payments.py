import pandas as pd
import streamlit as st
from services import payment_service as pay
from utils import ui
from utils.authentication import current_user
from utils.permissions import require
from utils.helpers import fmt_dt

owner = current_user()
require(owner, "owner")
ui.header("Payment Management", "Verify each payment and its screenshot before approving")
ui.show_flash()

pending = pay.all_payments(owner, "pending")
st.subheader(f"⏳ Pending ({len(pending)})")
if not pending:
    st.caption("Nothing to review.")
for p in pending:
    with st.expander(f"{p['name']} · {p['plan']} · {ui.fmt_pkr(p['amount'])} · ref {p['reference']}"):
        st.write(f"**Customer:** {p['name']} ({p['email']}), {p['business'] or '-'}  \n**Plan:** {p['plan']}  \n"
                 f"**Amount:** {ui.fmt_pkr(p['amount'])}  \n**Method:** {p['method']}  \n**Reference:** {p['reference']}  \n"
                 f"**Submitted:** {fmt_dt(p['created'])}")
        att = pay.get_attachment(owner, p["id"])
        if att and att["mime"] in ("image/png", "image/jpeg"):
            st.image(att["data"], caption=att["filename"], width=460)
        elif att:
            st.download_button("📄 Download PDF proof", att["data"], file_name=att["filename"], mime="application/pdf", key=f"dl{p['id']}")
        else:
            st.warning("No attachment found.")
        note = st.text_input("Internal note (optional)", key=f"note{p['id']}")
        reason = st.text_input("Rejection reason (required to reject; the user sees it)", key=f"rs{p['id']}")
        a, b = st.columns(2)
        if a.button("✅ Approve payment", key=f"ok{p['id']}", type="primary", use_container_width=True):
            ok, msg = pay.approve(owner, p["id"], note)
            ui.flash(msg, "success" if ok else "error")
            st.rerun()
        if b.button("❌ Reject payment", key=f"no{p['id']}", use_container_width=True):
            ok, msg = pay.reject(owner, p["id"], reason, note)
            ui.flash(msg, "success" if ok else "error")
            st.rerun()

st.subheader("📜 All payments")
status = st.selectbox("Filter", ["All", "pending", "approved", "rejected"])
rows = pay.all_payments(owner, None if status == "All" else status)
if rows:
    st.dataframe(pd.DataFrame([{"Date": fmt_dt(r["created"]), "Customer": r["name"], "Email": r["email"], "Plan": r["plan"],
                                "Amount": r["amount"], "Reference": r["reference"], "Status": r["status"],
                                "Note": r["note"] or "", "Reason": r["reason"] or ""} for r in rows]),
                 use_container_width=True, hide_index=True)
    approved = sum(r["amount"] for r in rows if r["status"] == "approved")
    st.caption(f"Approved total in this view: {ui.fmt_pkr(approved)}")
