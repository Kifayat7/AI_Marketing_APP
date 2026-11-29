from datetime import datetime
import pandas as pd
import streamlit as st
from database import get_db
from models import AnalyticsRecord, Campaign, Post
from utils.helpers import log_activity
from utils.workspace import resolve_user_client


def render(user: dict, preview_mode: bool = False, phase_label: str = "Phase 9") -> None:
    with get_db() as db:
        client = resolve_user_client(db, user)
        if not client:
            st.warning("No workspace found for this account.")
            return
        records = db.query(AnalyticsRecord).filter(AnalyticsRecord.client_id == client.id).all()
        post_count = db.query(Post).filter(Post.client_id == client.id).count()
        camp_count = db.query(Campaign).filter(Campaign.client_id == client.id).count()
        rows = [
            {
                "Month": rec.month_label,
                "Platform": rec.platform,
                "Reach": rec.reach,
                "Impressions": rec.impressions,
                "Clicks": rec.clicks,
                "Likes": rec.likes,
                "Source": rec.source_type,
            }
            for rec in records
        ]

    st.subheader(f"Analytics & Reports — {client.business_name}")

    total_reach = sum(r["Reach"] for r in rows)
    total_clicks = sum(r["Clicks"] for r in rows)
    total_likes = sum(r["Likes"] for r in rows)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Reach", f"{total_reach:,}")
    m2.metric("Total Clicks", f"{total_clicks:,}")
    m3.metric("Total Likes", f"{total_likes:,}")
    m4.metric("Posts / Campaigns", f"{post_count} / {camp_count}")

    with st.expander("Log Analytics Metrics"):
        with st.form("add_analytics_form"):
            month_label = st.text_input("Month (YYYY-MM)", value=datetime.utcnow().strftime("%Y-%m"))
            platform = st.selectbox("Platform", ["Instagram", "Facebook", "LinkedIn"])
            reach = st.number_input("Reach", min_value=0, step=50, value=1000)
            impressions = st.number_input("Impressions", min_value=0, step=50, value=1500)
            clicks = st.number_input("Clicks", min_value=0, step=10, value=75)
            likes = st.number_input("Likes", min_value=0, step=10, value=120)
            save_btn = st.form_submit_button("Save Analytics Record", type="primary")
            if save_btn:
                with get_db() as db:
                    rec = AnalyticsRecord(
                        client_id=client.id,
                        platform=platform,
                        month_label=(month_label or "2026-11").strip(),
                        reach=int(reach),
                        impressions=int(impressions),
                        clicks=int(clicks),
                        likes=int(likes),
                        source_type="Manual Entry",
                    )
                    db.add(rec)
                    db.flush()
                    log_activity(db, "Logged analytics record", f"{platform} ({month_label})", user_id=user["id"], client_id=client.id)
                st.success("Analytics record saved.")
                st.rerun()

    if rows:
        df = pd.DataFrame(rows)
        st.dataframe(df, use_container_width=True)
        chart_df = df.groupby("Month", as_index=False)[["Reach", "Clicks", "Likes"]].sum()
        st.line_chart(chart_df.set_index("Month"))
    else:
        st.info("No analytics records yet for this workspace. Add your first metric record above.")
