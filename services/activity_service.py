from database import session_scope
from models import ActivityLog, AuditLog


def log(user, action, detail="", client_id=None):
    """Everyday activity shown on the dashboard (scoped to the agency)."""
    with session_scope() as s:
        s.add(ActivityLog(user_id=(user or {}).get("id"), user_name=(user or {}).get("name", "system"),
                          tenant_id=(user or {}).get("tenant_id"), action=action, detail=detail, client_id=client_id))


def audit(actor, action, target_type="", target_id=None, detail=""):
    """Security audit trail: payment approvals, account changes, logins. Visible only to the owner."""
    with session_scope() as s:
        s.add(AuditLog(actor_id=(actor or {}).get("id"), actor_email=(actor or {}).get("email", "system"),
                       action=action, target_type=target_type, target_id=target_id, detail=detail))
