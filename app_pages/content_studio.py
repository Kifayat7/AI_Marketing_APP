from datetime import datetime, time, timedelta
import streamlit as st
import config
from services import social_service as soc, media_service as med, publishing_service as pub, campaign_service as camp
from utils import ui
from utils.authentication import current_user
from utils.permissions import can
from utils.helpers import fmt_dt, from_local, to_local, utcnow

user = current_user()
ui.header("Content Studio", "Write, preview, schedule and publish posts for each platform")
ui.show_flash()
cid, client = ui.client_picker(user)
CAN_PUBLISH = can(user, "posts.publish")
accounts = [a for a in soc.list_accounts(user, cid) if a["status"] in ("connected", "demo")]
label = lambda a: f"{ui.PLATFORM_ICON.get(a['platform'], '')} {a['platform']} · {a['name']}"
library = med.list_media(user, cid)
campaigns = camp.list_campaigns(user, cid)
pre = st.session_state.pop("studio_prefill", None)
if pre and pre["cid"] != cid:
    st.info("A generated post is waiting for another client. Select that client to use it.")
    st.session_state["studio_prefill"] = pre
    pre = None

t1, t2 = st.tabs(["✍️ New post", "📝 Posts & drafts"])

with t1:
    sel = st.multiselect("Publish to these accounts", [a["id"] for a in accounts],
                         format_func=lambda i: label(next(a for a in accounts if a["id"] == i)))
    draft_plats = []
    if not sel:
        draft_plats = st.multiselect("…or just save a draft for these platforms", config.PLATFORMS)
    if not accounts:
        st.caption("No connected accounts yet: connect one in Social Media Accounts to schedule or publish.")
    headline = st.text_input("Headline (internal note, not posted)", pre["headline"] if pre else "")
    caption = st.text_area("Caption", pre["caption"] if pre else "", height=150)
    hashtags = st.text_input("Hashtags", pre["hashtags"] if pre else "")
    plats = sorted({next(a["platform"] for a in accounts if a["id"] == i) for i in sel}) or draft_plats
    captions = {"default": caption}
    if len(plats) > 1:
        with st.expander("Customise the text for each platform (optional)"):
            for p in plats:
                v = st.text_area(f"{p} caption", "", key=f"cap_{p}", placeholder="Leave empty to use the caption above")
                if v.strip():
                    captions[p] = v

    m1, m2 = st.columns(2)
    media_id = m1.selectbox("Picture / video from the library", [None] + [m["id"] for m in library],
                            format_func=lambda i: "None" if i is None else next(m["filename"] for m in library if m["id"] == i))
    if media_id:
        f = med.get_file(user, media_id)
        (m1.image if f["mime"].startswith("image") else m1.video)(f["data"])
    media_url = m2.text_input("Public image/video link (required for Instagram)", placeholder="https://...jpg",
                              help="Instagram downloads the media from this link. Use a public https URL (JPEG image or MP4).")
    camp_id = m2.selectbox("Campaign (optional)", [None] + [c["id"] for c in campaigns],
                           format_func=lambda i: "None" if i is None else next(c["name"] for c in campaigns if c["id"] == i))

    actions = ["Save as draft"] + (["Schedule", "Publish now"] if CAN_PUBLISH else [])
    action = st.radio("What now?", actions, horizontal=True)
    when = None
    if action == "Schedule":
        tomorrow = to_local(utcnow()) + timedelta(days=1)
        d1, d2 = st.columns(2)
        day = d1.date_input("Date", tomorrow.date())
        tm = d2.time_input("Time", time(10, 0))
        when = from_local(datetime.combine(day, tm))
        st.caption(f"Times are in {config.TIMEZONE}. The app (or worker.py) must be running at that time.")

    st.markdown("**Preview and checks**")
    media = None
    if media_id:
        mm = next(m for m in library if m["id"] == media_id)
        media = {"kind": "video" if mm["mime"].startswith("video") else "image"}
    targets = [(next(a for a in accounts if a["id"] == i)["platform"], i) for i in sel] or [(p, None) for p in draft_plats]
    for plat, aid in targets:
        text = pub.full_text(captions.get(plat) or captions["default"], hashtags)
        problems = pub.validate_post(plat, captions.get(plat) or captions["default"], hashtags, media, media_url) if (aid or action != "Save as draft") else []
        with st.container(border=True):
            st.markdown(f"**{ui.PLATFORM_ICON.get(plat, '')} {plat}** · {len(text)}/{config.CAPTION_LIMITS[plat]} characters")
            st.text(text or "(empty)")
            for p in problems:
                st.error(p)

    if st.button("Go", type="primary", disabled=not targets):
        if action != "Save as draft" and any(a is None for _, a in targets):
            st.error("To schedule or publish, select connected accounts above (not just platforms).")
            st.stop()
        ok, msg, ids = pub.create_posts(user, cid, targets, captions, headline, hashtags, media_id, media_url, camp_id,
                                        schedule_utc=when if action == "Schedule" else None)
        if ok and action == "Publish now":
            out = [pub.publish_post(i, user) for i in ids]
            msg = " | ".join(m for _, m in out)
            ok = all(o for o, _ in out)
        ui.flash(msg, "success" if ok else "error")
        st.rerun()

with t2:
    f1, f2 = st.columns(2)
    stat = f1.selectbox("Status", ["All"] + config.POST_STATUSES)
    plat = f2.selectbox("Platform", ["All"] + config.PLATFORMS)
    posts = pub.list_posts(user, cid, plat, stat)
    st.caption(f"{len(posts)} post(s)")
    if posts:
        st.dataframe([{"ID": p["id"], "Platform": p["platform"], "Account": p["account"] or "(no account)", "Status": f"{ui.STATUS_ICON.get(p['status'], '')} {p['status']}",
                       "When": fmt_dt(p["scheduled_at"]) if p["scheduled_at"] else "-", "Text": (p["caption"] or "")[:70]} for p in posts],
                     use_container_width=True, hide_index=True)
        pid = st.selectbox("Open a post", [p["id"] for p in posts], format_func=lambda i: f"#{i}: " + next((p["caption"] or "")[:40] for p in posts if p["id"] == i))
        p = next(x for x in posts if x["id"] == pid)
        if p["error"]:
            st.error(p["error"])
        editable = p["status"] not in ("published", "publishing")
        if editable and can(user, "posts.write"):
            accts = [a for a in accounts if a["platform"] == p["platform"]]
            with st.form(f"edit{pid}"):
                h = st.text_input("Headline", p["headline"] or "")
                c = st.text_area("Caption", p["caption"] or "", height=130)
                tags = st.text_input("Hashtags", p["hashtags"] or "")
                acc = st.selectbox("Account", [None] + [a["id"] for a in accts], index=([None] + [a["id"] for a in accts]).index(p["account_id"]) if p["account_id"] in [a["id"] for a in accts] else 0,
                                   format_func=lambda i: "(none)" if i is None else next(label(a) for a in accts if a["id"] == i))
                mu = st.text_input("Public media link", p["media_url"] or "")
                mid = st.selectbox("Library media", [None] + [m["id"] for m in library], index=([None] + [m["id"] for m in library]).index(p["media_id"]) if p["media_id"] in [m["id"] for m in library] else 0,
                                   format_func=lambda i: "None" if i is None else next(m["filename"] for m in library if m["id"] == i))
                if st.form_submit_button("Save changes", type="primary"):
                    ok, msg = pub.update_post(user, pid, headline=h, caption=c, hashtags=tags, account_id=acc, media_url=mu.strip() or None, media_id=mid)
                    ui.flash(msg, "success" if ok else "error"); st.rerun()
        b = st.columns(4)
        if can(user, "posts.write"):
            if b[0].button("Duplicate", key=f"dup{pid}"):
                ok, msg = pub.duplicate_post(user, pid); ui.flash(msg, "success" if ok else "error"); st.rerun()
            if b[1].button("Delete", key=f"rm{pid}"):
                ok, msg = pub.delete_post(user, pid); ui.flash(msg, "success" if ok else "error"); st.rerun()
        if CAN_PUBLISH and editable:
            if b[2].button("Publish now", key=f"pn{pid}", type="primary"):
                ok, msg = pub.publish_post(pid, user); ui.flash(msg, "success" if ok else "error"); st.rerun()
            d1, d2 = st.columns(2)
            day = d1.date_input("Schedule date", to_local(utcnow()).date() + timedelta(days=1), key=f"sd{pid}")
            tm = d2.time_input("Schedule time", time(10, 0), key=f"st{pid}")
            if st.button("Schedule / reschedule", key=f"sc{pid}"):
                ok, msg = pub.schedule_post(user, pid, from_local(datetime.combine(day, tm))); ui.flash(msg, "success" if ok else "error"); st.rerun()
