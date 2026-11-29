from datetime import datetime
import streamlit as st
from database import get_db
from models import Post
from utils.helpers import log_activity
from utils.workspace import resolve_user_client


def render(user: dict, preview_mode: bool = False, phase_label: str = "Phase 5") -> None:
    with get_db() as db:
        client = resolve_user_client(db, user)
        if not client:
            st.warning("No workspace found for this account.")
            return
        posts = db.query(Post).filter(Post.client_id == client.id).order_by(Post.created_at.desc()).all()
        post_rows = [
            {
                "id": p.id,
                "title": p.title or p.headline or f"Post #{p.id}",
                "platform": p.platforms,
                "status": p.status,
                "caption": p.caption,
                "headline": p.headline,
                "hashtags": p.hashtags,
                "cta": p.cta,
            }
            for p in posts
        ]

    st.subheader(f"Content Studio — {client.business_name}")

    with st.expander("Create New Post Manually", expanded=len(post_rows) == 0):
        with st.form("new_studio_post"):
            title = st.text_input("Title", placeholder="Launch Announcement")
            headline = st.text_input("Headline", placeholder="Big News for Our Community")
            caption = st.text_area("Caption", height=100, placeholder="Write your post copy...")
            hashtags = st.text_input("Hashtags", placeholder="#Brand #Update")
            cta = st.text_input("Call to Action", placeholder="Visit our website today")
            platform = st.selectbox("Platform", ["Facebook", "Instagram", "LinkedIn"])
            status = st.selectbox("Status", ["Draft", "Scheduled", "Published"])
            create_btn = st.form_submit_button("Create Post", type="primary")
            if create_btn and caption.strip():
                with get_db() as db:
                    p = Post(
                        client_id=client.id,
                        title=(title or headline or "Untitled Post")[:200],
                        headline=headline[:255],
                        caption=caption.strip(),
                        hashtags=hashtags.strip(),
                        cta=cta.strip()[:160],
                        platforms=platform,
                        status=status,
                        published_at=datetime.utcnow() if status == "Published" else None,
                    )
                    db.add(p)
                    db.flush()
                    log_activity(db, "Created post in Content Studio", f"Post #{p.id}", user_id=user["id"], client_id=client.id)
                st.success("Post created.")
                st.rerun()

    if not post_rows:
        st.info("No posts yet in this workspace. Generate copy in AI Content Generator or create one above.")
        return

    for row in post_rows:
        with st.container(border=True):
            st.markdown(f"**{row['title']}** · `{row['platform']}` · Status: **{row['status']}**")
            if row["headline"]:
                st.caption(f"Headline: {row['headline']}")
            st.write(row["caption"])
            if row["hashtags"]:
                st.caption(row["hashtags"])
            c1, c2, c3 = st.columns(3)
            if c1.button("Mark Draft", key=f"draft_{row['id']}"):
                with get_db() as db:
                    obj = db.query(Post).filter(Post.id == row["id"]).first()
                    if obj:
                        obj.status = "Draft"
                st.rerun()
            if c2.button("Mark Scheduled", key=f"sched_{row['id']}"):
                with get_db() as db:
                    obj = db.query(Post).filter(Post.id == row["id"]).first()
                    if obj:
                        obj.status = "Scheduled"
                st.rerun()
            if c3.button("Publish Now", key=f"pub_{row['id']}"):
                with get_db() as db:
                    obj = db.query(Post).filter(Post.id == row["id"]).first()
                    if obj:
                        obj.status = "Published"
                        obj.published_at = datetime.utcnow()
                st.rerun()
