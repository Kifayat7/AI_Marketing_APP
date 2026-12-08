"""Manual payment flow: submit proof -> owner reviews -> approve (activates subscription) or reject."""
from datetime import timedelta
from sqlalchemy import select, func
import config
from database import session_scope
from models import Payment, PaymentAttachment, Subscription, SubscriptionPlan, User
from utils.permissions import require
from utils.validators import upload_problem, sniff_mime
from utils.helpers import utcnow
from services import activity_service, email_service
from services.subscription_service import access_state, active_subscription


def submit_payment(user, plan_id, method, reference, upload):
    """An uploaded screenshot only creates a PENDING record. It never activates anything."""
    if user["role"] != "Agency Admin":
        return False, "Only the agency account owner can submit payments."
    if access_state(user) in ("email_pending", "suspended", "rejected", "payment_pending"):
        return False, "You cannot submit a payment right now (verify your email, or wait for your pending payment to be reviewed)."
    reference = (reference or "").strip()
    if len(reference) < 4:
        return False, "Enter your payment reference / transaction ID."
    if method not in config.PAYMENT_METHODS:
        return False, "Choose a payment method."
    problem = upload_problem(upload, config.MAX_UPLOAD_MB)
    if problem:
        return False, problem
    data = upload.getvalue()
    with session_scope() as s:
        plan = s.get(SubscriptionPlan, plan_id)
        if not plan or not plan.is_active:
            return False, "That plan is not available."
        if s.scalar(select(Payment.id).where(func.lower(Payment.reference) == reference.lower(), Payment.status != "rejected")):
            return False, "This payment reference was already submitted."
        p = Payment(user_id=user["id"], plan_id=plan.id, plan_name=plan.name, amount=plan.price, method=method,
                    reference=reference, status="pending")
        s.add(p); s.flush()
        s.add(PaymentAttachment(payment_id=p.id, filename=upload.name[-120:], mime=sniff_mime(data), size_bytes=len(data), data=data))
        pid, pname, amount = p.id, plan.name, plan.price
    activity_service.audit(user, "Payment submitted", "payment", pid, f"{pname} / {reference}")
    email_service.send_payment_received(user["name"], user["email"], pname, amount, reference, user["id"])
    email_service.notify_owner("New payment to review",
                               [f"{user['name']} ({user['email']}, {user.get('business_name') or '-'}) submitted a payment.",
                                f"Plan: {pname}, amount PKR {amount:,.0f}, reference: {reference}. Open Payment Management to review."])
    return True, "Payment proof submitted. The owner will review it. You will receive an email."


def my_payments(user):
    with session_scope() as s:
        rows = s.scalars(select(Payment).where(Payment.user_id == (user.get("tenant_id") or user["id"]))
                         .order_by(Payment.created_at.desc()))
        return [{"id": p.id, "date": p.created_at, "plan": p.plan_name, "amount": p.amount, "method": p.method,
                 "reference": p.reference, "status": p.status, "reason": p.rejection_reason} for p in rows]


def get_attachment(user, payment_id):
    """Private file access: only the owner, or the agency that submitted it."""
    with session_scope() as s:
        p = s.get(Payment, payment_id)
        if not p:
            return None
        if user["role"] != "Super Admin" and p.user_id != user.get("tenant_id"):
            raise PermissionError("Not allowed.")
        a = s.scalar(select(PaymentAttachment).where(PaymentAttachment.payment_id == payment_id))
        return {"filename": a.filename, "mime": a.mime, "data": a.data} if a else None


# ------------------------------ owner only ------------------------------
def all_payments(owner, status=None):
    require(owner, "owner")
    with session_scope() as s:
        q = select(Payment, User).join(User, User.id == Payment.user_id).order_by(Payment.created_at.desc())
        if status:
            q = q.where(Payment.status == status)
        return [{"id": p.id, "name": u.name, "email": u.email, "business": u.business_name, "plan": p.plan_name,
                 "amount": p.amount, "method": p.method, "reference": p.reference, "status": p.status,
                 "note": p.owner_note, "reason": p.rejection_reason, "created": p.created_at} for p, u in s.execute(q)]


def approve(owner, payment_id, note=""):
    require(owner, "owner")
    with session_scope() as s:
        p = s.get(Payment, payment_id)
        if not p or p.status != "pending":
            return False, "This payment is not pending."
        plan = s.get(SubscriptionPlan, p.plan_id) if p.plan_id else None
        days = plan.duration_days if plan else 30
        now, current = utcnow(), active_subscription(s, p.user_id)
        start = current.end_date if current else now            # renewals stack after the current period
        end = start + timedelta(days=days)
        s.add(Subscription(user_id=p.user_id, plan_id=p.plan_id, plan_name=p.plan_name, status="active",
                           start_date=now if not current else start, end_date=end, payment_id=p.id))
        p.status, p.owner_note, p.reviewed_by, p.reviewed_at = "approved", (note or "").strip() or None, owner["id"], now
        u = s.get(User, p.user_id)
        name, email, uid, pname = u.name, u.email, u.id, p.plan_name
    activity_service.audit(owner, "Payment approved", "payment", payment_id, f"{email} / {pname} until {end:%Y-%m-%d}")
    email_service.send_payment_approved(name, email, pname, end, uid)
    return True, f"Approved. Subscription active until {end:%d %b %Y}."


def reject(owner, payment_id, reason, note=""):
    require(owner, "owner")
    reason = (reason or "").strip()
    if not reason:
        return False, "Please write a rejection reason (the user will see it)."
    with session_scope() as s:
        p = s.get(Payment, payment_id)
        if not p or p.status != "pending":
            return False, "This payment is not pending."
        p.status, p.rejection_reason, p.owner_note = "rejected", reason, (note or "").strip() or None
        p.reviewed_by, p.reviewed_at = owner["id"], utcnow()
        u = s.get(User, p.user_id)
        name, email, uid = u.name, u.email, u.id
    activity_service.audit(owner, "Payment rejected", "payment", payment_id, f"{email}: {reason}")
    email_service.send_payment_rejected(name, email, reason, uid)
    return True, "Payment rejected. The user was notified."
