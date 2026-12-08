"""Support tickets. Users see only their own tickets; the owner sees and answers all."""
import secrets
from sqlalchemy import select
import config
from database import session_scope
from models import SupportTicket, TicketMessage, User
from utils.helpers import utcnow
from services import activity_service, email_service


def _code(s):
    while True:
        code = f"TKT-{utcnow():%y%m%d}-{secrets.token_hex(3).upper()}"
        if not s.scalar(select(SupportTicket.id).where(SupportTicket.code == code)):
            return code


def create_ticket(user, category, subject, message):
    subject, message = (subject or "").strip(), (message or "").strip()
    if category not in config.TICKET_CATEGORIES:
        return False, "Choose a category.", None
    if len(subject) < 3 or len(message) < 10:
        return False, "Please write a subject and a message of at least 10 characters.", None
    with session_scope() as s:
        t = SupportTicket(code=_code(s), user_id=user["id"], category=category, subject=subject[:200], status="Open")
        s.add(t); s.flush()
        s.add(TicketMessage(ticket_id=t.id, author_id=user["id"], is_staff=False, message=message))
        code = t.code
    activity_service.audit(user, "Ticket created", "ticket", None, code)
    email_service.notify_owner(f"New support ticket {code}", [f"From: {user['name']} ({user['email']})", f"Category: {category}",
                                                            f"Subject: {subject}", message])
    return True, f"Ticket {code} created. The owner will reply by email.", code


def my_tickets(user):
    with session_scope() as s:
        rows = s.scalars(select(SupportTicket).where(SupportTicket.user_id == user["id"]).order_by(SupportTicket.updated_at.desc()))
        return [{"id": t.id, "code": t.code, "category": t.category, "subject": t.subject, "status": t.status,
                 "updated": t.updated_at} for t in rows]


def all_tickets(owner, status=None):
    if owner["role"] != "Super Admin":
        raise PermissionError("Owner only.")
    with session_scope() as s:
        q = select(SupportTicket, User).join(User, User.id == SupportTicket.user_id).order_by(SupportTicket.updated_at.desc())
        if status:
            q = q.where(SupportTicket.status == status)
        return [{"id": t.id, "code": t.code, "user": u.name, "email": u.email, "category": t.category,
                 "subject": t.subject, "status": t.status, "updated": t.updated_at} for t, u in s.execute(q)]


def thread(user, ticket_id):
    """Messages of one ticket. Raises PermissionError if it is not yours (owner may read all)."""
    with session_scope() as s:
        t = s.get(SupportTicket, ticket_id)
        if not t:
            return None
        if user["role"] != "Super Admin" and t.user_id != user["id"]:
            raise PermissionError("Not allowed.")
        msgs = s.scalars(select(TicketMessage).where(TicketMessage.ticket_id == ticket_id).order_by(TicketMessage.created_at, TicketMessage.id))
        return {"ticket": {"id": t.id, "code": t.code, "subject": t.subject, "status": t.status, "category": t.category},
                "messages": [(m.is_staff, m.message, m.created_at) for m in msgs]}


def user_reply(user, ticket_id, message):
    message = (message or "").strip()
    if len(message) < 2:
        return False, "Write a message."
    with session_scope() as s:
        t = s.get(SupportTicket, ticket_id)
        if not t or t.user_id != user["id"]:
            return False, "Ticket not found."
        if t.status == "Closed":
            return False, "This ticket is closed. Please open a new one."
        s.add(TicketMessage(ticket_id=ticket_id, author_id=user["id"], is_staff=False, message=message))
        t.status, t.updated_at, code = "Open", utcnow(), t.code
    email_service.notify_owner(f"New reply on ticket {code}", [f"From {user['name']}:", message])
    return True, "Reply sent."


def owner_reply(owner, ticket_id, message, new_status):
    if owner["role"] != "Super Admin":
        raise PermissionError("Owner only.")
    message = (message or "").strip()
    if new_status not in config.TICKET_STATUSES:
        return False, "Invalid status."
    with session_scope() as s:
        t = s.get(SupportTicket, ticket_id)
        if not t:
            return False, "Ticket not found."
        if message:
            s.add(TicketMessage(ticket_id=ticket_id, author_id=owner["id"], is_staff=True, message=message))
        t.status, t.updated_at = new_status, utcnow()
        u = s.get(User, t.user_id)
        name, email, uid, code = u.name, u.email, u.id, t.code
    activity_service.audit(owner, "Ticket updated", "ticket", ticket_id, f"{code} -> {new_status}")
    if message:
        email_service.send_ticket_reply(name, email, code, message, uid)
    return True, "Saved." + (" The user was notified by email." if message else "")
