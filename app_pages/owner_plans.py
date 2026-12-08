import streamlit as st
from services import admin_service as adm, subscription_service as subs
from utils import ui
from utils.authentication import current_user
from utils.permissions import require

owner = current_user()
require(owner, "owner")
ui.header("Plans & Fees", "Set names, prices, durations, features and account limits")
ui.show_flash()
plans = subs.list_plans(active_only=False)


def plan_form(key, p=None):
    g = lambda f, d: getattr(p, f, d) if p else d
    with st.form(key):
        c1, c2, c3 = st.columns(3)
        name = c1.text_input("Plan name", g("name", ""))
        price = c2.number_input("Price (PKR)", 0.0, step=500.0, value=float(g("price", 2000)))
        days = c3.number_input("Duration (days)", 1, 3650, int(g("duration_days", 30)))
        feats = st.text_area("Features (one per line)", g("features", "") or "")
        d1, d2, d3, d4 = st.columns(4)
        mc = d1.number_input("Max clients", 0, 10000, int(g("max_clients", 5)))
        ms = d2.number_input("Max social accounts", 0, 10000, int(g("max_social_accounts", 10)))
        mt = d3.number_input("Max team members", 0, 10000, int(g("max_team_users", 3)))
        order = d4.number_input("Sort order", 0, 100, int(g("sort_order", 0)))
        active = st.checkbox("Plan is available to customers", bool(g("is_active", True)))
        ok = st.form_submit_button("Save plan", type="primary")
    if ok:
        done, msg = adm.save_plan(owner, p.id if p else None, {"name": name, "price": price, "duration_days": days,
                                  "features": feats, "max_clients": mc, "max_social_accounts": ms, "max_team_users": mt,
                                  "is_active": active, "sort_order": order})
        if done:
            ui.flash(msg)
            st.rerun()
        else:
            st.error(msg)


for p in plans:
    with st.expander(f"{p.name}: {ui.fmt_pkr(p.price)} / {p.duration_days} days" + ("" if p.is_active else "  (hidden)")):
        plan_form(f"plan_{p.id}", p)
with st.expander("➕ Add a new plan"):
    plan_form("plan_new")
st.caption("Changing a price does not affect payments already submitted or subscriptions already active.")
