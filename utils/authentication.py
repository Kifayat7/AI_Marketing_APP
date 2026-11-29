from datetime import datetime
import streamlit as st
from sqlalchemy.orm import Session
from models import User
from utils.security import verify_password


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Authenticate an active user by email and password."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        return None
    user = db.query(User).filter(User.email == clean_email, User.is_active.is_(True)).first()
    if not user:
        return None
    if not verify_password(password, user.password_hash):
        return None
    user.last_login = datetime.utcnow()
    db.flush()
    return user


def login_session(user: User) -> None:
    """Store authenticated user metadata in Streamlit session state."""
    st.session_state["auth_user"] = {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role.name if user.role else "Content Creator",
        "client_id": user.client_id,
    }


def logout_session() -> None:
    """Clear authentication and active workspace state."""
    for key in ("auth_user", "active_client_id", "nav_section"):
        st.session_state.pop(key, None)


def get_current_user() -> dict | None:
    """Return the active authenticated user dictionary or None."""
    return st.session_state.get("auth_user")
