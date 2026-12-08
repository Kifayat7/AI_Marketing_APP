import pandas as pd
import plotly.express as px
import streamlit as st
from services import analytics_service as svc, demo_service
from utils import ui
from utils.authentication import current_user
from utils.permissions import can

user = current_user()
COLORS = ["#6d4aff", "#3b82f6", "#22c55e", "#f59e0b", "#ef4444"]
ui.header("Dashboard", f"Welcome back, {user['name']}!")
ui.show_flash()
from services import subscription_service as _subs
_sm = _subs.summary(user)
if _sm and _sm['days_left'] <= 7:
    st.warning(f"Your {_sm['plan']} ends in {_sm['days_left']} day(s). Renew from 'My Subscription'.")

d = svc.dashboard(user)
if d["clients"] == 0:
    st.info("No clients yet. Add one in **Client Management**, or load demo data to explore the app.")
if can(user, "demo.manage") and not demo_service.has_demo(user) and d["clients"] == 0:
    if st.button("Load demo data", type="primary"):
        ok, msg = demo_service.seed_demo(user)
        ui.flash(msg)
        st.rerun()
if svc.has_demo_data(user):
    st.markdown('<span class="badge">Includes DEMO data (see Settings to remove)</span>', unsafe_allow_html=True)

rows = [
    [("Total clients", d["clients"], ""), ("Connected social accounts", d["accounts"], "incl. demo accounts"),
     ("Scheduled posts", d["scheduled"], "")],
    [("Published posts", d["published"], ""), ("Pending posts", d["pending"], "drafts"),
     ("Active campaigns", d["campaigns"], "")],
    [("Email campaigns", d["emails"], ""), ("Customer engagement", f"{d['engagement']:,}", "likes + comments + shares"),
     ("Engagement rate", f"{d['eng_rate']}%", "engagement / reach")],
]
for row in rows:
    for col, (l, v, s) in zip(st.columns(3), row):
        with col:
            ui.kpi(l, v, s)
    st.write("")


def chart(df, fig_fn, title):
    if df is None or df.empty:
        st.caption(f"{title}: no data yet")
        return
    fig = fig_fn(df)
    fig.update_layout(title=title, margin=dict(l=10, r=10, t=40, b=10), legend_title_text="")
    st.plotly_chart(fig, use_container_width=True)


c1, c2 = st.columns(2)
with c1:
    chart(d["monthly_posts"], lambda x: px.bar(x, x="month", y="posts", color="status", barmode="stack",
                                              color_discrete_sequence=COLORS), "Monthly post performance")
with c2:
    chart(d["by_platform"], lambda x: px.bar(x, x="platform", y="engagement", color="platform",
                                             color_discrete_sequence=COLORS), "Social media engagement")
c3, c4 = st.columns(2)
with c3:
    chart(d["by_platform"], lambda x: px.bar(x.melt(id_vars="platform", value_vars=["reach", "impressions", "clicks"]),
                                             x="platform", y="value", color="variable", barmode="group",
                                             color_discrete_sequence=COLORS), "Platform-wise performance")
with c4:
    chart(d["by_campaign"], lambda x: px.bar(x, x="name", y="engagement", color_discrete_sequence=COLORS),
          "Campaign performance")
em = d["emails_df"]
if em is not None and not em.empty:
    chart(em, lambda x: px.bar(x.melt(id_vars="name", value_vars=["Open rate %", "Click rate %"]), x="name", y="value",
                               color="variable", barmode="group", color_discrete_sequence=COLORS),
          "Email open & click rates (%)")

a, b = st.columns(2)
with a:
    st.subheader("Recent activity")
    if d["activity"]:
        st.dataframe(pd.DataFrame(d["activity"], columns=["When", "Who", "Action", "Detail"]),
                     use_container_width=True, hide_index=True)
    else:
        st.caption("Nothing yet.")
with b:
    st.subheader("Upcoming scheduled posts")
    if d["upcoming"]:
        st.dataframe(pd.DataFrame(d["upcoming"], columns=["When", "Client", "Platform", "Post"]),
                     use_container_width=True, hide_index=True)
    else:
        st.caption("No upcoming posts.")

st.divider()
ui.contact_box()
