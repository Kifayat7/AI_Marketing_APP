"""Engagement numbers. Real API numbers are marked 'api', typed-in numbers 'manual', sample data 'demo'."""
import pandas as pd
from sqlalchemy import select, delete
from database import engine, session_scope
from models import Analytics, Post, SocialAccount
from utils.permissions import require
from utils.helpers import utcnow
from services import social_service
from services.scope import scoped
from services.subscription_service import require_active
from integrations import facebook_service, instagram_service

COLS = ["likes", "comments", "shares", "reach", "impressions", "clicks", "followers"]


def report(user, client_id=None, platform=None, campaign_id=None, start=None, end=None):
    q = scoped(user, select(Analytics), Analytics)
    if client_id:
        q = q.where(Analytics.client_id == client_id)
    if platform and platform != "All":
        q = q.where(Analytics.platform == platform)
    if campaign_id:
        q = q.where(Analytics.campaign_id == campaign_id)
    if start:
        q = q.where(Analytics.date >= start)
    if end:
        q = q.where(Analytics.date <= end)
    df = pd.read_sql(q, engine)
    if not df.empty:
        df["engagement"] = df["likes"] + df["comments"] + df["shares"]
        df["date"] = pd.to_datetime(df["date"])
    return df


def _store(post, values, source):
    with session_scope() as s:
        s.execute(delete(Analytics).where(Analytics.post_id == post.id, Analytics.source == source))
        s.add(Analytics(client_id=post.client_id, post_id=post.id, campaign_id=post.campaign_id, platform=post.platform,
                        date=(post.published_at or utcnow()).date(), source=source, **{k: int(values.get(k, 0) or 0) for k in COLS}))


def add_manual(user, post_id, values):
    require(user, "posts.publish"); require_active(user)
    with session_scope() as s:
        p = s.scalar(scoped(user, select(Post).where(Post.id == post_id), Post))
        if not p:
            return False, "Post not found."
    _store(p, values, "manual")
    return True, "Saved."


def fetch_from_platform(user, post_id):
    """Facebook and Instagram: likes, comments, shares from the official API. Returns (ok, message)."""
    require(user, "posts.publish"); require_active(user)
    with session_scope() as s:
        p = s.scalar(scoped(user, select(Post).where(Post.id == post_id), Post))
        if not p or p.status != "published" or not p.external_post_id or p.is_demo:
            return False, "Only really published posts can be fetched."
        acc_id = p.account_id
    token = social_service.token_for(acc_id) if acc_id else None
    if not token:
        return False, "Account token missing or expired."
    if p.platform == "Facebook":
        ok, res = facebook_service.engagement(p.external_post_id, token)
    elif p.platform == "Instagram":
        ok, res = instagram_service.engagement(p.external_post_id, token)
    else:
        return False, "LinkedIn engagement cannot be fetched here yet. Enter the numbers manually."
    if not ok:
        return False, str(res)
    _store(p, res, "api")
    return True, f"Updated: {res['likes']} likes, {res['comments']} comments, {res['shares']} shares."
