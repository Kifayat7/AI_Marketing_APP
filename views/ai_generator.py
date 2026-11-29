from datetime import datetime
import streamlit as st
from database import get_db
from models import Campaign, Post
from utils.helpers import log_activity
from utils.workspace import resolve_user_client


def render(user: dict, preview_mode: bool = False, phase_label: str = "Phase 4") -> None:
    with get_db() as db:
        client = resolve_user_client(db, user)
        if not client:
            st.warning("No workspace found for this account.")
            return
        campaigns = db.query(Campaign).filter(Campaign.client_id == client.id).all()
        camp_options = {"None": None} | {f"{c.name} ({c.status})": c.id for c in campaigns}

    st.subheader(f"AI Content Generator — {client.business_name}")

    with st.form("ai_gen_form"):
        topic = st.text_input("Topic / Offer", placeholder="e.g., Weekend Flash Sale or New Service Launch")
        platform = st.selectbox("Platform", ["Instagram", "Facebook", "LinkedIn"])
        tone = st.selectbox("Tone", ["Professional", "Energetic", "Friendly", "Persuasive"])
        cta = st.text_input("Call to Action", value="Message us or click the link to get started.")
        selected_camp = st.selectbox("Link to Campaign", list(camp_options.keys()))
        generate_btn = st.form_submit_button("Generate Copy", type="primary", use_container_width=True)

    if generate_btn:
        clean_topic = (topic or "").strip() or f"{client.business_name} Highlight"
        st.session_state["ai_draft"] = {
            "title": f"{clean_topic[:80]}",
            "headline": f"{clean_topic.title()} — {client.business_name}",
            "caption": (
                f"{clean_topic.capitalize()}. Written in a {tone.lower()} style for {platform}"
                f"{' targeting ' + client.target_audience if client.target_audience else ''}."
            ),
            "hashtags": f"#{client.business_name.replace(' ', '')} #{platform} #DigitalMarketing",
            "cta": cta.strip(),
            "platform": platform,
            "campaign_id": camp_options[selected_camp],
        }

    draft = st.session_state.get("ai_draft")
    if draft:
        st.markdown("### Review & Save Draft")
        title_val = st.text_input("Post Title", value=draft["title"], key="ai_title")
        headline_val = st.text_input("Headline", value=draft["headline"], key="ai_headline")
        caption_val = st.text_area("Caption", value=draft["caption"], height=120, key="ai_caption")
        tags_val = st.text_input("Hashtags", value=draft["hashtags"], key="ai_tags")
        cta_val = st.text_input("Call to Action", value=draft["cta"], key="ai_cta")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Save as Draft", type="primary", use_container_width=True):
                with get_db() as db:
                    post = Post(
                        client_id=client.id,
                        campaign_id=draft["campaign_id"],
                        title=title_val[:200],
                        headline=headline_val[:255],
                        caption=caption_val,
                        hashtags=tags_val,
                        cta=cta_val[:160],
                        platforms=draft["platform"],
                        status="Draft",
                    )
                    db.add(post)
                    db.flush()
                    log_activity(db, "Saved AI draft post", f"Post #{post.id}: {title_val}", user_id=user["id"], client_id=client.id)
                st.success("Draft saved to Content Studio.")
        with col2:
            if st.button("Publish Immediately", use_container_width=True):
                with get_db() as db:
                    post = Post(
                        client_id=client.id,
                        campaign_id=draft["campaign_id"],
                        title=title_val[:200],
                        headline=headline_val[:255],
                        caption=caption_val,
                        hashtags=tags_val,
                        cta=cta_val[:160],
                        platforms=draft["platform"],
                        status="Published",
                        published_at=datetime.utcnow(),
                    )
                    db.add(post)
                    db.flush()
                    log_activity(db, "Published AI post", f"Post #{post.id}: {title_val}", user_id=user["id"], client_id=client.id)
                st.success("Post published in your workspace.")
