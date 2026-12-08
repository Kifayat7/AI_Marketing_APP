import pandas as pd
import streamlit as st
import config
from services import publishing_service as pub
from utils import ui
from utils.authentication import current_user
from utils.permissions import can
from utils.helpers import fmt_dt

user = current_user()
ui.header("Social Media Publishing", "Queue, history, errors and retries")
ui.show_flash()
st.info("Scheduled posts are sent automatically **only while this app (or worker.py) is running**. "
        "A post is marked Published only after Facebook, Instagram or LinkedIn confirms it.")
CAN = can(user, "posts.publish")
T = st.tabs(["⏳ Queue", "✅ History", "🛠️ Tools"])

with T[0]:
    q = [p for p in pub.list_posts(user, status="scheduled")]
    q.sort(key=lambda p: p["scheduled_at"] or 0)
    if not q:
        st.caption("No scheduled posts.")
    for p in q:
        with st.container(border=True):
            c1, c2 = st.columns([4, 2])
            c1.markdown(f"**{ui.PLATFORM_ICON.get(p['platform'], '')} {p['platform']}** · {p['client']} · {p['account'] or ''}  \n🕒 {fmt_dt(p['scheduled_at'])}  \n{(p['caption'] or '')[:140]}")
            if CAN:
                if c2.button("Publish now", key=f"now{p['id']}", type="primary"):
                    ok, msg = pub.publish_post(p["id"], user); ui.flash(msg, "success" if ok else "error"); st.rerun()
                if c2.button("Unschedule", key=f"un{p['id']}"):
                    ok, msg = pub.unschedule(user, p["id"]); ui.flash(msg, "success" if ok else "error"); st.rerun()

with T[1]:
    flt = st.selectbox("Show", ["All", "published", "failed"])
    hist = [p for p in pub.list_posts(user) if p["status"] in ("published", "failed") and (flt == "All" or p["status"] == flt)]
    st.caption(f"{len(hist)} post(s)")
    if hist:
        st.dataframe(pd.DataFrame([{"ID": p["id"], "Status": f"{ui.STATUS_ICON[p['status']]} {p['status']}" + (" (DEMO)" if p["demo"] else ""),
                                    "Client": p["client"], "Platform": p["platform"], "When": fmt_dt(p["published_at"] or p["scheduled_at"]),
                                    "Platform post ID": p["external_id"] or "", "Error": p["error"] or "", "Retries": p["retries"]} for p in hist]),
                     use_container_width=True, hide_index=True)
    failed = [p for p in hist if p["status"] == "failed"]
    if failed and CAN:
        st.subheader("Retry a failed post")
        pid = st.selectbox("Failed post", [p["id"] for p in failed], format_func=lambda i: next(f"#{i} {p['platform']} · {p['client']} · {(p['error'] or '')[:60]}" for p in failed if p["id"] == i))
        if st.button("🔁 Retry now", type="primary"):
            ok, msg = pub.retry(user, pid); ui.flash(msg, "success" if ok else "error"); st.rerun()
        st.caption("If a post failed after being sent (for example a network timeout), check the platform first to avoid a duplicate.")

with T[2]:
    if CAN:
        if st.button("Run due posts now"):
            res = pub.publish_due()
            st.success(f"Processed {len(res)} post(s)." if res else "Nothing is due.")
            for pid, ok, msg in res:
                (st.write if ok else st.error)(f"#{pid}: {msg}")
        if st.button("Release posts stuck in 'publishing'"):
            st.success(f"Released {pub.reset_stuck(user)} post(s).")
    else:
        st.caption("Only Agency Admins and Marketing Managers can publish.")
