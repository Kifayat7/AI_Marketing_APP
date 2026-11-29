import streamlit as st
from config import Config
from database import get_db
from models import Role, User
from utils.helpers import log_activity
from utils.security import hash_password


def render(user: dict, **_kwargs) -> None:
    st.subheader("Application & User Settings")

    tab_env, tab_users = st.tabs(["Environment & Ollama Config", "User Accounts (RBAC)"])

    with tab_env:
        st.markdown('<div class="hub-card">', unsafe_allow_html=True)
        st.write("**Local Runtime Configuration**")
        st.write(f"- **Environment:** `{Config.APP_ENV}`")
        st.write(f"- **Database:** `{Config.DATABASE_URL}`")
        st.write(f"- **Ollama Base URL:** `{Config.OLLAMA_BASE_URL}`")
        st.write(f"- **Default Ollama Model:** `{Config.OLLAMA_MODEL}`")
        st.write(f"- **Default Timezone:** `{Config.DEFAULT_TIMEZONE}`")
        st.caption("Update `.env` and restart Streamlit to change environment variables.")
        st.markdown("</div>", unsafe_allow_html=True)

    with tab_users:
        with get_db() as db:
            users = db.query(User).all()
            roles = db.query(Role).all()
            user_rows = [
                {
                    "ID": u.id,
                    "Name": u.full_name,
                    "Email": u.email,
                    "Role": u.role.name if u.role else "",
                    "Active": u.is_active,
                }
                for u in users
            ]

        st.dataframe(user_rows, use_container_width=True, hide_index=True)

        with st.form("add_user_form"):
            st.markdown("**Create New Workspace User**")
            c1, c2 = st.columns(2)
            full_name = c1.text_input("Full Name")
            email = c2.text_input("Email")
            c3, c4 = st.columns(2)
            password = c3.text_input("Temporary Password", type="password")
            role_names = [r.name for r in roles] or Config.ROLES
            selected_role = c4.selectbox("Role", role_names)
            submitted = st.form_submit_button("Create User", type="primary")

        if submitted:
            if not full_name.strip() or not email.strip() or len(password) < 8:
                st.error("Provide full name, valid email, and a password of at least 8 characters.")
            else:
                try:
                    with get_db() as db:
                        clean_email = email.strip().lower()
                        if db.query(User).filter(User.email == clean_email).first():
                            st.error("A user with that email already exists.")
                        else:
                            role_obj = db.query(Role).filter(Role.name == selected_role).first()
                            if not role_obj:
                                role_obj = Role(name=selected_role, description=f"{selected_role} role")
                                db.add(role_obj)
                                db.flush()
                            new_u = User(
                                full_name=full_name.strip(),
                                email=clean_email,
                                password_hash=hash_password(password),
                                role_id=role_obj.id,
                                is_active=True,
                            )
                            db.add(new_u)
                            db.flush()
                            log_activity(db, "Created user account", f"{clean_email} ({selected_role})", user_id=user["id"])
                            st.success(f"Created user `{clean_email}`.")
                            st.rerun()
                except Exception as exc:
                    st.error(f"Could not create user: {exc}")
