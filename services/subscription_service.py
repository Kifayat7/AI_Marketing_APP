"""Account states, subscription lookups and plan limits. The state is ALWAYS computed from the database."""
from datetime import timedelta
from sqlalchemy import select, func
from database import session_scope
from models import User, Subscription, SubscriptionPlan, Payment
from utils.helpers import utcnow

STATE_LABELS = {
    "active": "Active", "email_pending": "Email Verification Pending", "plan_needed": "Email Verified: choose a plan",
    "payment_pending": "Payment Pending / Admin Approval Pending", "payment_rejected": "Rejected: payment not accepted",
    "rejected": "Rejected", "suspended": "Suspended", "expired": "Subscription Expired",
}


def active_subscription(s, tenant_id):
    now = utcnow()
    return s.scalar(select(Subscription).where(
        Subscription.user_id == tenant_id, Subscription.status == "active",
        Subscription.start_date <= now, Subscription.end_date > now).order_by(Subscription.end_date.desc()).limit(1))


def access_state(user) -> str:
    if not user:
        return "email_pending"
    if user["role"] == "Super Admin":
        return "active"
    with session_scope() as s:
        me = s.get(User, user["id"])
        if not me or not me.is_active:
            return "suspended"
        tenant = s.get(User, me.tenant_id) if me.tenant_id else me
        for u in (me, tenant):
            if u and u.status == "suspended":
                return "suspended"
            if u and u.status == "rejected":
                return "rejected"
        if not me.email_verified:
            return "email_pending"
        tid = tenant.id if tenant else me.id
        if active_subscription(s, tid):
            return "active"
        last_pay = s.scalar(select(Payment).where(Payment.user_id == tid).order_by(Payment.created_at.desc(), Payment.id.desc()).limit(1))
        if last_pay and last_pay.status == "pending":
            return "payment_pending"
        if s.scalar(select(Subscription.id).where(Subscription.user_id == tid).limit(1)):
            return "expired"
        if last_pay and last_pay.status == "rejected":
            return "payment_rejected"
        return "plan_needed"


def require_active(user):
    if access_state(user) != "active":
        raise PermissionError("Your subscription is not active.")


def summary(user):
    """Plan name, dates and limits for the dashboard / subscription page. None if no active plan."""
    tid = user.get("tenant_id") or user["id"]
    with session_scope() as s:
        sub = active_subscription(s, tid)
        if not sub:
            return None
        plan = s.get(SubscriptionPlan, sub.plan_id) if sub.plan_id else None
        return {"plan": sub.plan_name, "start": sub.start_date, "end": sub.end_date,
                "days_left": max(0, (sub.end_date - utcnow()).days),
                "max_clients": plan.max_clients if plan else 0, "max_social": plan.max_social_accounts if plan else 0,
                "max_team": plan.max_team_users if plan else 0}


def limits(user):
    if user["role"] == "Super Admin":
        return {"max_clients": 10**9, "max_social": 10**9, "max_team": 10**9}
    sm = summary(user)
    return {k: (sm[k] if sm else 0) for k in ("max_clients", "max_social", "max_team")}


def list_plans(active_only=True):
    with session_scope() as s:
        q = select(SubscriptionPlan).order_by(SubscriptionPlan.sort_order, SubscriptionPlan.price)
        if active_only:
            q = q.where(SubscriptionPlan.is_active.is_(True))
        return list(s.scalars(q))


def run_maintenance():
    """Marks expired subscriptions and sends expiry reminders (once per subscription). Safe to run often."""
    from services import email_service
    now, sent, expired = utcnow(), 0, 0
    with session_scope() as s:
        for sub in s.scalars(select(Subscription).where(Subscription.status == "active", Subscription.end_date <= now)):
            sub.status = "expired"; expired += 1
        soon = list(s.scalars(select(Subscription).where(
            Subscription.status == "active", Subscription.end_date > now,
            Subscription.end_date <= now + timedelta(days=3), Subscription.reminded_at.is_(None))))
        todo = []
        for sub in soon:
            u = s.get(User, sub.user_id)
            if u:
                todo.append((u.name, u.email, sub.end_date, u.id)); sub.reminded_at = now
    for name, email, end, uid in todo:
        email_service.send_expiry_reminder(name, email, end, uid); sent += 1
    return {"expired": expired, "reminders": sent}
