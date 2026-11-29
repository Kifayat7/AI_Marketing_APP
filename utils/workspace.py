from sqlalchemy.orm import Session
from models import Client


def resolve_user_client(db: Session, user: dict) -> Client | None:
    """Return the Client workspace for the logged-in user."""
    if not user:
        return None
    if user.get("client_id"):
        client = db.query(Client).filter(Client.id == user["client_id"]).first()
        if client:
            return client
    owned = db.query(Client).filter(Client.owner_user_id == user["id"]).first()
    if owned:
        return owned
    if user.get("role") == "Super Admin":
        return db.query(Client).first()
    return None


def list_accessible_clients(db: Session, user: dict) -> list[Client]:
    """Return all clients for Super Admin, or only the user's own workspace."""
    if not user:
        return []
    if user.get("role") == "Super Admin":
        return db.query(Client).order_by(Client.business_name.asc()).all()
    client = resolve_user_client(db, user)
    return [client] if client else []
