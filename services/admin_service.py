"""Owner-only: platform statistics, user control, plans and fees, audit log."""
import pandas as pd
from datetime import timedelta
from sqlalchemy import select, func
from database import session_scope
from models import (User, Payment, Subscription, SubscriptionPlan, AuditLog, SupportTicket, Client, Post,
                    Notification)
from utils.permissions import require
from utils.helpers import utcnow
from services import activity_service, email_service
from services.subscription_service import access_state, STATE_LABELS


def platform_stats(owner):
    require(owner, "owner")
    now = utcnow()
    with session_scope() as s:
        agencies = list(s.scalars(select(User).where(User.role == "Agency Admin")))
        pays = list(s.scalars(select(Payment)))
        approved = [p for p in pays if p.status == "approved"]
        month = now.strftime("%Y-%m")
        active_ids = set(s.scalars(select(Subscription.user_id).where(
            Subscription.status == "active", Subscription.start_date <= now, Subscription.end_date > now)))
        expiring = s.scalar(select(func.count(Subscription.id)).where(
            Subscription.status == "active", Subscription.end_date > now, Subscription.end_date <= now + timedelta(days=7))) or 0
        signups = pd.DataFrame({"day": [u.created_at.date() for u in agencies if u.created_at]})
        rev = pd.DataFrame({"month": [(p.reviewed_at or p.created_at).strftime("%Y-%m") for p in approved],
                            "amount": [p.amount for p in approved]})
        return {
            "agencies": len(agencies), "verified": sum(1 for u in agencies if u.email_verified),
            "unverified": sum(1 for u in agencies if not u.email_verified), "active": len(active_ids),
            "pending_payments": sum(1 for p in pays if p.status == "pending"),
            "revenue": sum(p.amount for p in approved),
            "monthly": sum(p.amount for p in approved if (p.reviewed_at or p.created_at).strftime("%Y-%m") == month),
            "expiring": expiring,
            "open_tickets": s.scalar(select(func.count(SupportTicket.id)).where(SupportTicket.status.in_(["Open", "In Progress"]))) or 0,
            "clients": s.scalar(select(func.count(Client.id))) or 0, "posts": s.scalar(select(func.count(Post.id))) or 0,
            "signups": signups.groupby("day").size().reset_index(name="signups") if not signups.empty else signups,
            "revenue_by_month": rev.groupby("month")["amount"].sum().reset_index() if not rev.empty else rev,
        }


def unread_notifications(owner, mark_read=False):
    require(owner, "owner")
    with session_scope() as s:
        rows = list(s.scalars(select(Notification).where(Notification.user_id == owner["id"], Notification.is_read.is_(False))
                              .order_by(Notification.created_at.desc()).limit(20)))
        out = [(n.created_at, n.title, n.body) for n in rows]
        if mark_read:
            for n in rows:
                n.is_read = True
        return out


def list_agencies(owner, search=""):
    require(owner, "owner")
    with session_scope() as s:
        q = select(User).where(User.role == "Agency Admin").order_by(User.created_at.desc())
        if search.strip():
            like = f"%{search.strip()}%"
            q = q.where((User.name.ilike(like)) | (User.email.ilike(like)) | (User.business_name.ilike(like)))
        users = list(s.scalars(q))
        out = []
        for u in users:
            sub = s.scalar(select(Subscription).where(Subscription.user_id == u.id).order_by(Subscription.end_date.desc()).limit(1))
            out.append({"id": u.id, "name": u.name, "business": u.business_name, "email": u.email, "phone": u.phone,
                        "verified": bool(u.email_verified), "status": u.status, "joined": u.created_at,
                        "plan": sub.plan_name if sub else "-", "expires": sub.end_date if sub else None})
    for r in out:
        r["state"] = STATE_LABELS[access_state({"id": r["id"], "role": "Agency Admin"})]
    return out


def set_account_status(owner, user_id, new_status, reason=""):
    """active / suspended / rejected. The owner is the only one who can do this."""
    require(owner, "owner")
    if new_status not in ("active", "suspended", "rejected"):
        return False, "Invalid status."
    with session_scope() as s:
        u = s.get(User, user_id)
        if not u or u.role == "Super Admin":
            return False, "User not found."
        u.status = new_status
        name, email, uid = u.name, u.email, u.id
    activity_service.audit(owner, f"Account set to {new_status}", "user", user_id, f"{email}: {reason}")
    if new_status == "suspended":
        email_service.send_suspension(name, email, reason, uid)
    return True, f"Account is now {new_status}."


def list_subscriptions(owner):
    require(owner, "owner")
    with session_scope() as s:
        rows = s.execute(select(Subscription, User).join(User, User.id == Subscription.user_id).order_by(Subscription.end_date.desc()))
        return [{"agency": u.business_name or u.name, "email": u.email, "plan": sb.plan_name, "status": sb.status,
                 "start": sb.start_date, "end": sb.end_date, "days_left": max(0, (sb.end_date - utcnow()).days)} for sb, u in rows]


def audit_log(owner, limit=200):
    require(owner, "owner")
    with session_scope() as s:
        return [{"when": a.created_at, "who": a.actor_email, "action": a.action, "target": f"{a.target_type or ''} {a.target_id or ''}".strip(),
                 "detail": a.detail} for a in s.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))]


def save_plan(owner, plan_id, data):
    require(owner, "owner")
    name = (data.get("name") or "").strip()
    try:
        price, days = float(data["price"]), int(data["duration_days"])
        limits = [int(data["max_clients"]), int(data["max_social_accounts"]), int(data["max_team_users"])]
    except (KeyError, ValueError, TypeError):
        return False, "Price, duration and limits must be numbers."
    if not name or price < 0 or days < 1 or min(limits) < 0:
        return False, "Enter a name, a price of 0 or more, and a duration of at least 1 day."
    with session_scope() as s:
        clash = s.scalar(select(SubscriptionPlan.id).where(func.lower(SubscriptionPlan.name) == name.lower(),
                                                          SubscriptionPlan.id != (plan_id or -1)))
        if clash:
            return False, "A plan with this name already exists."
        p = s.get(SubscriptionPlan, plan_id) if plan_id else SubscriptionPlan()
        if plan_id and not p:
            return False, "Plan not found."
        p.name, p.price, p.duration_days, p.features = name, price, days, (data.get("features") or "").strip()
        p.max_clients, p.max_social_accounts, p.max_team_users = limits
        p.is_active, p.sort_order = bool(data.get("is_active", True)), int(data.get("sort_order") or 0)
        if not plan_id:
            s.add(p)
    activity_service.audit(owner, "Plan saved", "plan", plan_id, f"{name} PKR {price:,.0f}/{days}d")
    return True, "Plan saved."
