"""Client CRUD. Every function checks permission, subscription state and tenant scope."""
from sqlalchemy import select, func, or_
from database import session_scope
from models import Client
from utils.permissions import require
from utils.validators import valid_email, valid_url, valid_phone
from services import activity_service
from services.scope import scoped
from services.subscription_service import require_active, limits

FIELDS = ["business_name", "contact_person", "email", "phone", "category", "website", "description",
          "brand_primary", "brand_secondary", "target_audience", "objectives", "notes"]


def validate(data: dict):
    if not (data.get("business_name") or "").strip():
        return "Business name is required."
    if data.get("email") and not valid_email(data["email"]):
        return "Email address is not valid."
    if data.get("phone") and not valid_phone(data["phone"]):
        return "Phone number is not valid."
    if data.get("website") and not valid_url(data["website"]):
        return "Website must start with http:// or https://"
    return None


def _clean(data):
    return {k: str(data.get(k) or "").strip() for k in FIELDS}


def list_clients(user, search="", status="All", category="All"):
    with session_scope() as s:
        q = scoped(user, select(Client), Client).order_by(Client.business_name)
        if search.strip():
            like = f"%{search.strip()}%"
            q = q.where(or_(Client.business_name.ilike(like), Client.contact_person.ilike(like), Client.email.ilike(like)))
        if status == "Active":
            q = q.where(Client.is_active.is_(True))
        elif status == "Inactive":
            q = q.where(Client.is_active.is_(False))
        if category != "All":
            q = q.where(Client.category == category)
        return list(s.scalars(q))


def get_client(user, client_id):
    with session_scope() as s:
        return s.scalar(scoped(user, select(Client).where(Client.id == client_id), Client))


def create_client(user, data):
    require(user, "clients.write")
    require_active(user)
    err = validate(data)
    if err:
        return False, err
    with session_scope() as s:
        used = s.scalar(select(func.count(Client.id)).where(Client.tenant_id == user.get("tenant_id"))) or 0
        if user["role"] != "Super Admin" and used >= limits(user)["max_clients"]:
            return False, "Your plan's client limit is reached. Upgrade your plan to add more clients."
        c = Client(**_clean(data), tenant_id=user.get("tenant_id"))
        s.add(c); s.flush()
        cid, name = c.id, c.business_name
    activity_service.log(user, "Added client", name, cid)
    return True, f"Client '{name}' added."


def update_client(user, client_id, data):
    require(user, "clients.write")
    require_active(user)
    err = validate(data)
    if err:
        return False, err
    with session_scope() as s:
        c = s.scalar(scoped(user, select(Client).where(Client.id == client_id), Client))
        if not c:
            return False, "Client not found."
        for k, v in _clean(data).items():
            setattr(c, k, v)
        name = c.business_name
    activity_service.log(user, "Updated client", name, client_id)
    return True, "Client updated."


def set_active(user, client_id, active):
    require(user, "clients.write")
    require_active(user)
    with session_scope() as s:
        c = s.scalar(scoped(user, select(Client).where(Client.id == client_id), Client))
        if not c:
            return False, "Client not found."
        c.is_active = active
        name = c.business_name
    activity_service.log(user, "Activated client" if active else "Deactivated client", name, client_id)
    return True, "Client activated." if active else "Client deactivated."


def delete_client(user, client_id):
    """Deletes the client and ALL of its data."""
    require(user, "clients.delete")
    require_active(user)
    with session_scope() as s:
        c = s.scalar(scoped(user, select(Client).where(Client.id == client_id), Client))
        if not c:
            return False, "Client not found."
        name = c.business_name
        s.delete(c)
    activity_service.log(user, "Deleted client", name)
    return True, f"Client '{name}' and all its data were deleted."
