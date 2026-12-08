"""Tenant isolation. EVERY data query goes through scoped(): an agency only ever sees its own clients' data."""
from sqlalchemy import select
from models import Client


def visible_client_ids(user):
    q = select(Client.id)
    if user.get("role") != "Super Admin":
        q = q.where(Client.tenant_id == (user.get("tenant_id") or -1))
        if user.get("role") == "Client User":
            q = q.where(Client.id == (user.get("client_id") or -1))
    return q


def scoped(user, query, model):
    """Restrict a query on a client-owned table to the clients this user may see."""
    if user.get("role") == "Super Admin":
        return query
    col = model.id if model is Client else model.client_id
    return query.where(col.in_(visible_client_ids(user)))
