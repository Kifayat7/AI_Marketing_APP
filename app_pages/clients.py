import streamlit as st
import config
from services import client_service as svc
from utils import ui
from utils.authentication import current_user
from utils.permissions import can

user = current_user()
ui.header("Client Management", "Add, edit and organise every client workspace")
ui.show_flash()
CAN_WRITE, CAN_DELETE = can(user, "clients.write"), can(user, "clients.delete")


def client_form(key, c=None, submit_label="Save"):
    """Shows the client form; returns a dict when submitted, else None."""
    g = lambda f, d="": (getattr(c, f, None) or d) if c else d
    cats = list(config.CLIENT_CATEGORIES)
    if g("category") and g("category") not in cats:
        cats.append(g("category"))
    with st.form(key):
        a, b = st.columns(2)
        name = a.text_input("Business name *", g("business_name"))
        contact = b.text_input("Contact person", g("contact_person"))
        email = a.text_input("Email address", g("email"))
        phone = b.text_input("Phone number", g("phone"), placeholder="+92 300 1234567")
        category = a.selectbox("Business category", cats, index=cats.index(g("category")) if g("category") else 0)
        website = b.text_input("Website", g("website"), placeholder="https://example.com")
        desc = st.text_area("Business description", g("description"))
        c1, c2 = st.columns(2)
        prim = c1.color_picker("Brand color (primary)", g("brand_primary", "#6d4aff"))
        sec = c2.color_picker("Brand color (secondary)", g("brand_secondary", "#1e1b4b"))
        audience = st.text_area("Target audience", g("target_audience"))
        objectives = st.text_area("Marketing objectives", g("objectives"))
        notes = st.text_area("Client notes", g("notes"))
        ok = st.form_submit_button(submit_label, type="primary")
    if ok:
        return dict(business_name=name, contact_person=contact, email=email, phone=phone, category=category,
                    website=website, description=desc, brand_primary=prim, brand_secondary=sec,
                    target_audience=audience, objectives=objectives, notes=notes)
    return None


tab_list, tab_add = st.tabs(["📋 All clients", "➕ Add client"])

with tab_add:
    if not CAN_WRITE:
        st.warning("You do not have permission to add clients.")
    else:
        data = client_form("add_client", None, "Add client")
        if data:
            ok, msg = svc.create_client(user, data)
            if ok:
                ui.flash(msg)
                st.rerun()
            else:
                st.error(msg)

with tab_list:
    f1, f2, f3 = st.columns([2, 1, 1])
    search = f1.text_input("Search", placeholder="Business, contact or email")
    status = f2.selectbox("Status", ["All", "Active", "Inactive"])
    category = f3.selectbox("Category", ["All"] + config.CLIENT_CATEGORIES)
    clients = svc.list_clients(user, search, status, category)
    st.caption(f"{len(clients)} client(s)")
    if not clients:
        st.info("No clients found. Use the **Add client** tab.")
    else:
        st.dataframe([{"Business": c.business_name, "Contact": c.contact_person, "Email": c.email, "Phone": c.phone,
                       "Category": c.category, "Status": "Active" if c.is_active else "Inactive"} for c in clients],
                     use_container_width=True, hide_index=True)
        st.markdown("---")
        ids = [c.id for c in clients]
        pick = st.selectbox("Open a client workspace", ids,
                            format_func=lambda i: next(x.business_name for x in clients if x.id == i))
        c = svc.get_client(user, pick)
        if c:
            st.subheader(c.business_name + ("  (DEMO)" if c.is_demo else ""))
            st.markdown(f'<span style="display:inline-block;width:18px;height:18px;border-radius:4px;'
                        f'background:{c.brand_primary}"></span> Brand colors: {c.brand_primary} / {c.brand_secondary}',
                        unsafe_allow_html=True)
            d1, d2 = st.columns(2)
            d1.write(f"**Contact:** {c.contact_person or '-'}  \n**Email:** {c.email or '-'}  \n**Phone:** {c.phone or '-'}")
            d2.write(f"**Category:** {c.category or '-'}  \n**Website:** {c.website or '-'}  \n"
                     f"**Status:** {'Active' if c.is_active else 'Inactive'}")
            st.write(f"**Description:** {c.description or '-'}")
            st.write(f"**Target audience:** {c.target_audience or '-'}")
            st.write(f"**Objectives:** {c.objectives or '-'}")
            st.write(f"**Notes:** {c.notes or '-'}")
            if CAN_WRITE:
                with st.expander("✏️ Edit client"):
                    data = client_form(f"edit_{c.id}", c, "Save changes")
                    if data:
                        ok, msg = svc.update_client(user, c.id, data)
                        if ok:
                            ui.flash(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                label = "Deactivate client" if c.is_active else "Activate client"
                if st.button(label, key=f"toggle_{c.id}"):
                    ok, msg = svc.set_active(user, c.id, not c.is_active)
                    ui.flash(msg)
                    st.rerun()
            if CAN_DELETE:
                with st.expander("🗑️ Delete client"):
                    st.warning("This permanently deletes the client and ALL its posts, campaigns, customers and media records.")
                    sure = st.checkbox("I understand, delete this client", key=f"sure_{c.id}")
                    if st.button("Delete permanently", key=f"del_{c.id}", disabled=not sure):
                        ok, msg = svc.delete_client(user, c.id)
                        ui.flash(msg)
                        st.rerun()
