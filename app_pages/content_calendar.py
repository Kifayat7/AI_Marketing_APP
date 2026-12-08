import calendar as cal
from datetime import datetime, time, timedelta
import streamlit as st
import config
from services import publishing_service as pub, campaign_service as camp, client_service as cs
from utils import ui
from utils.authentication import current_user
from utils.permissions import can
from utils.helpers import from_local, to_local, utcnow, fmt_dt

user = current_user()
ui.header("Content Calendar", f"All posts by date. Times are shown in {config.TIMEZONE}")
ui.show_flash()
clients = cs.list_clients(user)
if not clients:
    st.info("Add a client first."); st.stop()
f1, f2, f3, f4 = st.columns(4)
cid = f1.selectbox("Client", [None] + [c.id for c in clients], format_func=lambda i: "All clients" if i is None else next(c.business_name for c in clients if c.id == i))
plat = f2.selectbox("Platform", ["All"] + config.PLATFORMS)
camps = camp.list_campaigns(user, cid)
camp_id = f3.selectbox("Campaign", [None] + [c["id"] for c in camps], format_func=lambda i: "All campaigns" if i is None else next(c["name"] for c in camps if c["id"] == i))
view = f4.radio("View", ["Month", "Week", "Day", "Upcoming"], horizontal=True)
today = to_local(utcnow()).date()
anchor = st.date_input("Date", today)


def fetch(start_day, end_day):
    start, end = from_local(datetime.combine(start_day, time.min)), from_local(datetime.combine(end_day, time.min))
    posts = pub.list_posts(user, cid, plat, None, camp_id, start, end)
    by_day = {}
    for p in posts:
        if p["scheduled_at"]:
            by_day.setdefault(to_local(p["scheduled_at"]).date(), []).append(p)
    return posts, by_day


def chip(p):
    return f"{ui.STATUS_ICON.get(p['status'], '')}{ui.PLATFORM_ICON.get(p['platform'], '')} {to_local(p['scheduled_at']):%H:%M} {(p['client'] or '')[:12]}"


shown = []
if view == "Month":
    first = anchor.replace(day=1)
    nxt = (first + timedelta(days=32)).replace(day=1)
    shown, by_day = fetch(first, nxt)
    st.subheader(first.strftime("%B %Y"))
    heads = st.columns(7)
    for h, n in zip(heads, cal.day_abbr):
        h.markdown(f"**{n}**")
    for week in cal.Calendar(0).monthdatescalendar(first.year, first.month):
        cols = st.columns(7)
        for col, d in zip(cols, week):
            with col:
                if d.month != first.month:
                    st.caption(" ")
                    continue
                st.markdown(f"**{d.day}**" + (" 🔵" if d == today else ""))
                for p in by_day.get(d, [])[:3]:
                    st.caption(chip(p))
                if len(by_day.get(d, [])) > 3:
                    st.caption(f"+{len(by_day[d]) - 3} more")
elif view == "Week":
    mon = anchor - timedelta(days=anchor.weekday())
    shown, by_day = fetch(mon, mon + timedelta(days=7))
    for col, i in zip(st.columns(7), range(7)):
        d = mon + timedelta(days=i)
        with col:
            st.markdown(f"**{d:%a %d %b}**")
            for p in by_day.get(d, []):
                st.caption(chip(p))
elif view == "Day":
    shown, by_day = fetch(anchor, anchor + timedelta(days=1))
    st.subheader(f"{anchor:%A, %d %B %Y}")
    for p in by_day.get(anchor, []):
        st.write(f"{chip(p)} · {p['platform']} · {(p['caption'] or '')[:100]}")
    if not by_day.get(anchor):
        st.caption("Nothing planned for this day.")
else:
    shown = [p for p in pub.list_posts(user, cid, plat, "scheduled", camp_id) if p["scheduled_at"] and p["scheduled_at"] >= utcnow()]
    shown.sort(key=lambda p: p["scheduled_at"])
    st.dataframe([{"When": fmt_dt(p["scheduled_at"]), "Client": p["client"], "Platform": p["platform"], "Post": (p["caption"] or "")[:80]} for p in shown],
                 use_container_width=True, hide_index=True)

st.caption("🟢 published · 🕒 scheduled · 🔴 failed · 📝 draft")
if shown and can(user, "posts.publish"):
    st.subheader("Change a post")
    pid = st.selectbox("Post", [p["id"] for p in shown], format_func=lambda i: next(f"#{i} {fmt_dt(p['scheduled_at'])} {p['platform']} {(p['caption'] or '')[:30]}" for p in shown if p["id"] == i))
    p = next(x for x in shown if x["id"] == pid)
    if p["error"]:
        st.error(p["error"])
    d1, d2 = st.columns(2)
    day = d1.date_input("New date", to_local(p["scheduled_at"]).date(), key="nd")
    tm = d2.time_input("New time", to_local(p["scheduled_at"]).time().replace(second=0, microsecond=0), key="nt")
    b = st.columns(3)
    if b[0].button("Reschedule", type="primary", disabled=p["status"] in ("published", "publishing")):
        ok, msg = pub.schedule_post(user, pid, from_local(datetime.combine(day, tm))); ui.flash(msg, "success" if ok else "error"); st.rerun()
    if b[1].button("Move to drafts", disabled=p["status"] != "scheduled"):
        ok, msg = pub.unschedule(user, pid); ui.flash(msg, "success" if ok else "error"); st.rerun()
    if b[2].button("Delete"):
        ok, msg = pub.delete_post(user, pid); ui.flash(msg, "success" if ok else "error"); st.rerun()

drafts = pub.list_posts(user, cid, plat, "draft", camp_id)
with st.expander(f"📝 Drafts ({len(drafts)})"):
    for d in drafts:
        st.write(f"{ui.PLATFORM_ICON.get(d['platform'], '')} {d['platform']} · {d['client']} · {(d['caption'] or '')[:90]}")
