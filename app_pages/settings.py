import streamlit as st
import config
from services import demo_service, client_service
from utils import ui, authentication as auth
from utils.authentication import current_user
from utils.permissions import can

user = current_user()
ui.header("Settings", "Account, team members and demo data")
ui.show_flash()

tabs = ["🔑 My account"]
if can(user, "users.manage"):
    tabs.append("👤 Team")
if can(user, "demo.manage"):
    tabs.append("🧪 Demo data")
tabs.append("ℹ️ System")
T = dict(zip(tabs, st.tabs(tabs)))

with T["🔑 My account"]:
    st.write(f"**{user['name']}** · {user['email']} · {user['role']}")
    with st.form("pw"):
        old = st.text_input("Current password", type="password")
        new = st.text_input("New password", type="password")
        new2 = st.text_input("Confirm new password", type="password")
        ok = st.form_submit_button("Change password", type="primary")
    if ok:
        if new != new2:
            st.error("Passwords do not match.")
        else:
            done, msg = auth.change_password(user, old, new)
            (st.success if done else st.error)(msg)

if "👤 Team" in T:
    with T["👤 Team"]:
        st.subheader("Add a team member (inside your agency only)")
        roles = config.TEAM_ROLES
        all_clients = client_service.list_clients(user)
        with st.form("new_user"):
            n = st.text_input("Name")
            e = st.text_input("Email")
            p = st.text_input("Temporary password", type="password")
            r = st.selectbox("Role", roles, index=roles.index("Content Creator"))
            cl = st.selectbox("Client (only for Client User)", [None] + [c.id for c in all_clients],
                              format_func=lambda i: "-" if i is None else next(c.business_name for c in all_clients if c.id == i))
            ok = st.form_submit_button("Create user", type="primary")
        if ok:
            done, msg = auth.create_user(user, n, e, p, r, cl)
            if done:
                ui.flash(msg)
                st.rerun()
            else:
                st.error(msg)
        st.subheader("All users")
        users = auth.list_users(user)
        st.dataframe([{k: v for k, v in u.items() if k != "id"} for u in users], use_container_width=True, hide_index=True)
        who = st.selectbox("Enable / disable a user", [u["id"] for u in users],
                           format_func=lambda i: next(u["email"] for u in users if u["id"] == i))
        c1, c2 = st.columns(2)
        if c1.button("Disable user"):
            done, msg = auth.set_user_active(user, who, False)
            ui.flash(msg, "success" if done else "error")
            st.rerun()
        if c2.button("Enable user"):
            done, msg = auth.set_user_active(user, who, True)
            ui.flash(msg, "success" if done else "error")
            st.rerun()

if "🧪 Demo data" in T:
    with T["🧪 Demo data"]:
        st.write("Demo data creates 3 sample clients (named **DEMO**) with accounts, posts, analytics, "
                 "campaigns and emails so you can explore every chart. It is clearly labelled and never real API data.")
        if demo_service.has_demo(user):
            st.success("Demo data is currently loaded.")
            if st.button("Remove all demo data"):
                done, msg = demo_service.clear_demo(user)
                ui.flash(msg)
                st.rerun()
        elif st.button("Load demo data", type="primary"):
            done, msg = demo_service.seed_demo(user)
            ui.flash(msg, "success" if done else "error")
            st.rerun()

with T["ℹ️ System"]:
    st.write(f"**Database:** `{config.DB_PATH}`  \n**Timezone:** {config.TIMEZONE}  \n"
             f"**Ollama:** {config.OLLAMA_HOST} (model `{config.OLLAMA_MODEL}`, used from Phase 4)")
