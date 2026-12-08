import streamlit as st
import config
from services import campaign_service as camp
from utils import ui
from utils.authentication import current_user
from utils.permissions import can
from utils.helpers import to_local, utcnow

user = current_user()
ui.header("Campaign Management", "Plan campaigns and track their posts")
ui.show_flash()
cid, client = ui.client_picker(user)
CAN = can(user, "campaigns.write")
rows = camp.list_campaigns(user, cid)

def form(key, c=None):
    g = lambda f, d="": (c.get(f) if c and c.get(f) is not None else d)
    with st.form(key):
        name = st.text_input("Campaign name", g("name"))
        a, b = st.columns(2)
        ctype = a.selectbox("Type", config.CAMPAIGN_TYPES, index=config.CAMPAIGN_TYPES.index(g("type")) if g("type") in config.CAMPAIGN_TYPES else 0)
        status = b.selectbox("Status", ["active", "paused", "completed"], index=["active", "paused", "completed"].index(g("status", "active")))
        obj = st.text_input("Objective", g("objective"))
        d1, d2, d3 = st.columns(3)
        start = d1.date_input("Start date", g("start", to_local(utcnow()).date()))
        end = d2.date_input("End date", g("end", to_local(utcnow()).date()))
        budget = d3.number_input("Budget (PKR)", 0.0, step=1000.0, value=float(g("budget", 0)))
        plats = st.multiselect("Platforms", config.PLATFORMS, [p.strip() for p in g("platforms").split(",") if p.strip()])
        desc = st.text_area("Description", g("description"))
        ok = st.form_submit_button("Save campaign", type="primary")
    if ok:
        done, msg = camp.save_campaign(user, c["id"] if c else None, cid, {"name": name, "type": ctype, "status": status, "objective": obj,
                                       "start": start, "end": end, "budget": budget, "platforms": plats, "description": desc})
        if done:
            ui.flash(msg); st.rerun()
        else:
            st.error(msg)

t1, t2 = st.tabs(["📋 Campaigns", "➕ New campaign"])
with t1:
    if not rows:
        st.info("No campaigns yet.")
    for c in rows:
        with st.expander(f"{c['name']} · {c['type']} · {c['status']} · {c['posts']} post(s)"):
            st.write(f"**Objective:** {c['objective'] or '-'}  \n**Dates:** {c['start']} → {c['end']}  \n**Platforms:** {c['platforms'] or '-'}  \n"
                     f"**Budget:** {ui.fmt_pkr(c['budget'])}  \n**Published:** {c['published']} · **Scheduled:** {c['scheduled']}  \n{c['description'] or ''}")
            if CAN:
                form(f"edit{c['id']}", c)
                if st.button("Delete campaign", key=f"del{c['id']}"):
                    ok, msg = camp.delete_campaign(user, c["id"]); ui.flash(msg, "success" if ok else "error"); st.rerun()
with t2:
    if CAN:
        form("new_campaign")
    else:
        st.warning("You do not have permission to create campaigns.")
