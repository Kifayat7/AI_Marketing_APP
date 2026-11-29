import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy.orm import Session
from database import get_db
from models import (
    ActivityLog,
    AnalyticsRecord,
    Campaign,
    Client,
    Customer,
    EmailCampaign,
    Post,
    ScheduledPost,
    SocialAccount,
)


def _scoped_client_ids(db: Session, user: dict) -> list[int]:
    if user.get("role") == "Client User" and user.get("client_id"):
        return [int(user["client_id"])]
    return [c.id for c in db.query(Client).all()]


def render(user: dict, compact: bool = False, **_kwargs) -> None:
    st.markdown('<span class="demo-badge">SQLite Live Data · Demo Dataset Active</span>', unsafe_allow_html=True)
    st.write("")

    with get_db() as db:
        client_ids = _scoped_client_ids(db, user)
        if not client_ids:
            st.warning("No client workspaces available for your account.")
            return

        total_clients = db.query(Client).filter(Client.id.in_(client_ids)).count()
        total_accounts = db.query(SocialAccount).filter(SocialAccount.client_id.in_(client_ids)).count()
        scheduled_count = db.query(Post).filter(Post.client_id.in_(client_ids), Post.status == "Scheduled").count()
        published_count = db.query(Post).filter(Post.client_id.in_(client_ids), Post.status == "Published").count()
        pending_count = (
            db.query(ScheduledPost)
            .join(Post)
            .filter(Post.client_id.in_(client_ids), ScheduledPost.status == "Pending")
            .count()
        )
        active_campaigns = db.query(Campaign).filter(
            Campaign.client_id.in_(client_ids), Campaign.status == "Active"
        ).count()
        total_email_campaigns = db.query(EmailCampaign).filter(EmailCampaign.client_id.in_(client_ids)).count()
        customer_count = db.query(Customer).filter(Customer.client_id.in_(client_ids)).count()

        analytics_q = db.query(AnalyticsRecord).filter(AnalyticsRecord.client_id.in_(client_ids)).all()
        analytics_data = [
            {
                "Month": r.month_label or "Unknown",
                "Platform": r.platform or "Unknown",
                "Engagement": int((r.likes or 0) + (r.comments or 0) + (r.shares or 0)),
                "Reach": int(r.reach or 0),
                "Clicks": int(r.clicks or 0),
                "Campaign ID": r.campaign_id,
            }
            for r in analytics_q
        ]
        total_engagement = sum(row["Engagement"] for row in analytics_data)
        total_reach = sum(row["Reach"] for row in analytics_data)

        upcoming_q = (
            db.query(ScheduledPost, Post, Client)
            .join(Post, ScheduledPost.post_id == Post.id)
            .join(Client, Post.client_id == Client.id)
            .filter(Post.client_id.in_(client_ids))
            .order_by(ScheduledPost.scheduled_for.asc())
            .limit(8)
            .all()
        )
        sched_table = [
            {
                "Post": post.title or (post.caption[:36] if post.caption else "Untitled"),
                "Client": client.business_name,
                "Platforms": post.platforms,
                "Scheduled For": sched.scheduled_for.strftime("%Y-%m-%d %H:%M") if sched.scheduled_for else "",
                "Status": sched.status,
            }
            for sched, post, client in upcoming_q
        ]

        activity_q = db.query(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(8).all()
        act_table = [
            {
                "When": log.created_at.strftime("%Y-%m-%d %H:%M") if log.created_at else "",
                "Action": log.action,
                "Details": log.details,
            }
            for log in activity_q
        ]

        email_q = db.query(EmailCampaign).filter(EmailCampaign.client_id.in_(client_ids)).all()
        sent_emails_data = [
            {
                "Campaign": e.name,
                "Open Rate (%)": float(e.open_rate or 0.0),
                "Click Rate (%)": float(e.click_rate or 0.0),
            }
            for e in email_q
            if (e.open_rate or 0) > 0 or (e.click_rate or 0) > 0
        ]

        campaign_q = db.query(Campaign).filter(Campaign.client_id.in_(client_ids)).all()
        campaign_data = [
            {
                "Campaign": c.name,
                "Budget ($)": float(c.budget or 0.0),
                "Status": c.status,
            }
            for c in campaign_q
        ]

    row1 = st.columns(5)
    row1[0].metric("Total Clients", total_clients)
    row1[1].metric("Connected Accounts", total_accounts)
    row1[2].metric("Scheduled Posts", scheduled_count)
    row1[3].metric("Published Posts", published_count)
    row1[4].metric("Pending Queue", pending_count)

    row2 = st.columns(4)
    row2[0].metric("Active Campaigns", active_campaigns)
    row2[1].metric("Email Campaigns", total_email_campaigns)
    row2[2].metric("Total Engagement", f"{total_engagement:,}")
    row2[3].metric("CRM Contacts & Reach", f"{customer_count} / {total_reach:,}")

    if compact:
        return

    st.divider()

    if analytics_data:
        df_a = pd.DataFrame(analytics_data)

        c1, c2 = st.columns(2)
        with c1:
            monthly_df = df_a.groupby("Month", as_index=False)[["Engagement", "Reach"]].sum()
            fig_monthly = px.line(
                monthly_df,
                x="Month",
                y=["Engagement", "Reach"],
                markers=True,
                title="Monthly Post Performance (Engagement & Reach)",
            )
            st.plotly_chart(fig_monthly, use_container_width=True)

        with c2:
            plat_df = df_a.groupby("Platform", as_index=False)[["Engagement", "Clicks"]].sum()
            fig_plat = px.bar(
                plat_df,
                x="Platform",
                y=["Engagement", "Clicks"],
                barmode="group",
                title="Platform-Wise Performance",
            )
            st.plotly_chart(fig_plat, use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        if campaign_data:
            fig_camp = px.bar(
                pd.DataFrame(campaign_data),
                x="Campaign",
                y="Budget ($)",
                color="Status",
                title="Campaign Budget Overview",
            )
            st.plotly_chart(fig_camp, use_container_width=True)
        else:
            st.info("No campaigns recorded yet.")

    with c4:
        if sent_emails_data:
            fig_em = px.bar(
                pd.DataFrame(sent_emails_data),
                x="Campaign",
                y=["Open Rate (%)", "Click Rate (%)"],
                barmode="group",
                title="Email Open & Click Rates",
            )
            st.plotly_chart(fig_em, use_container_width=True)
        else:
            st.info("No sent email engagement metrics recorded yet.")

    st.divider()
    u_col, a_col = st.columns(2)

    with u_col:
        st.subheader("Upcoming Scheduled Posts")
        if sched_table:
            st.dataframe(pd.DataFrame(sched_table), use_container_width=True, hide_index=True)
        else:
            st.info("No scheduled posts in queue.")

    with a_col:
        st.subheader("Recent Activity")
        if act_table:
            st.dataframe(pd.DataFrame(act_table), use_container_width=True, hide_index=True)
        else:
            st.info("No recent activity logs.")


            