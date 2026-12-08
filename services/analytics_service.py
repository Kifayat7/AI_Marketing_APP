"""Dashboard numbers. Everything is read from the database (nothing hardcoded)."""
import pandas as pd
from sqlalchemy import select, func
from database import session_scope, engine
from models import Client, SocialAccount, Post, Campaign, EmailCampaign, Analytics, ActivityLog
from services.scope import scoped
from utils.helpers import utcnow, to_local


def _count(s, model, user, *conds):
    q = scoped(user, select(func.count(model.id)), model)
    for c in conds:
        q = q.where(c)
    return s.scalar(q) or 0


def _df(query, user, model):
    return pd.read_sql(scoped(user, query, model), engine)


def has_demo_data(user) -> bool:
    with session_scope() as s:
        return (_count(s, Client, user, Client.is_demo.is_(True))) > 0


def dashboard(user):
    out = {}
    with session_scope() as s:
        out["clients"] = _count(s, Client, user)
        out["accounts"] = _count(s, SocialAccount, user, SocialAccount.status.in_(["connected", "demo"]))
        out["scheduled"] = _count(s, Post, user, Post.status == "scheduled")
        out["published"] = _count(s, Post, user, Post.status == "published")
        out["pending"] = _count(s, Post, user, Post.status == "draft")
        out["campaigns"] = _count(s, Campaign, user, Campaign.status == "active")
        out["emails"] = _count(s, EmailCampaign, user)

        q = select(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(8)
        if user["role"] != "Super Admin":
            q = q.where(ActivityLog.tenant_id == user.get("tenant_id"))
            if user["role"] == "Client User":
                q = q.where(ActivityLog.client_id == (user.get("client_id") or -1))
        out["activity"] = [(to_local(a.created_at), a.user_name, a.action, a.detail or "") for a in s.scalars(q)]

        q = (select(Post).where(Post.status == "scheduled", Post.scheduled_at >= utcnow())
             .order_by(Post.scheduled_at).limit(6))
        q = scoped(user, q, Post)
        rows = []
        for p in s.scalars(q):
            c = s.get(Client, p.client_id)
            rows.append((to_local(p.scheduled_at), c.business_name if c else "-", p.platform,
                         (p.headline or p.caption or "")[:60]))
        out["upcoming"] = rows

    an = _df(select(Analytics), user, Analytics)
    posts = _df(select(Post.status, Post.platform, Post.scheduled_at, Post.published_at, Post.created_at), user, Post)
    camps = _df(select(Campaign.id, Campaign.name), user, Campaign)
    emails = _df(select(EmailCampaign.name, EmailCampaign.sent_count, EmailCampaign.open_count,
                        EmailCampaign.click_count), user, EmailCampaign)

    if not an.empty:
        an["engagement"] = an["likes"] + an["comments"] + an["shares"]
    out["engagement"] = int(an["engagement"].sum()) if not an.empty else 0
    reach = int(an["reach"].sum()) if not an.empty else 0
    out["eng_rate"] = round(out["engagement"] / reach * 100, 1) if reach else 0.0
    out["has_demo_rows"] = (not an.empty) and (an["source"] == "demo").any()

    # chart data
    if not posts.empty:
        d = posts["published_at"].fillna(posts["scheduled_at"]).fillna(posts["created_at"])
        posts["month"] = pd.to_datetime(d, errors="coerce").dt.strftime("%Y-%m")
        out["monthly_posts"] = posts.groupby(["month", "status"]).size().reset_index(name="posts")
    else:
        out["monthly_posts"] = pd.DataFrame()
    out["by_platform"] = (an.groupby("platform")[["engagement", "reach", "impressions", "clicks"]].sum().reset_index()
                          if not an.empty else pd.DataFrame())
    if not an.empty and not camps.empty:
        m = an.merge(camps, left_on="campaign_id", right_on="id", how="inner")
        out["by_campaign"] = m.groupby("name")[["engagement", "reach"]].sum().reset_index()
    else:
        out["by_campaign"] = pd.DataFrame()
    if not emails.empty:
        sent = emails["sent_count"].where(emails["sent_count"] > 0)
        emails["Open rate %"] = (emails["open_count"] / sent * 100).round(1)
        emails["Click rate %"] = (emails["click_count"] / sent * 100).round(1)
    out["emails_df"] = emails
    return out
