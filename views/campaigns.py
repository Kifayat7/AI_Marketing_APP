import streamlit as st
from database import get_db
from models import Campaign
from utils.helpers import log_activity
from utils.workspace import resolve_user_client


def render(user: dict, preview_mode: bool = False, phase_label: str = "Phase 8") -> None:
    with get_db() as db:
        client = resolve_user_client(db, user)
        if not client:
            st.warning("No workspace found for this account.")
            return
        items = db.query(Campaign).filter(Campaign.client_id == client.id).order_by(Campaign.created_at.desc()).all()
        rows = [
            {
                "id": c.id,
                "name": c.name,
                "type": c.campaign_type,
                "objective": c.objective,
                "platforms": c.platforms,
                "budget": c.budget,
                "status": c.status,
            }
            for c in items
        ]

    st.subheader(f"Campaign Management — {client.business_name}")

    with st.form("create_campaign_form"):
        name = st.text_input("Campaign Name", placeholder="Q1 Growth Campaign")
        c_type = st.selectbox("Campaign Type", ["Brand Awareness", "Lead Generation", "Product Promotion", "Engagement"])
        objective = st.text_input("Objective", placeholder="Get 100 qualified leads")
        platforms = st.multiselect("Platforms", ["Facebook", "Instagram", "LinkedIn"], default=["Instagram", "Facebook"])
        budget = st.number_input("Budget", min_value=0.0, step=50.0, value=500.0)
        status = st.selectbox("Status", ["Active", "Paused", "Completed"])
        submitted = st.form_submit_button("Create Campaign", type="primary")

    if submitted and name.strip():
        with get_db() as db:
            camp = Campaign(
                client_id=client.id,
                name=name.strip(),
                campaign_type=c_type,
                objective=objective.strip(),
                platforms=", ".join(platforms) if platforms else "Instagram",
                budget=float(budget),
                status=status,
            )
            db.add(camp)
            db.flush()
            log_activity(db, "Created campaign", f"Campaign: {name.strip()}", user_id=user["id"], client_id=client.id)
        st.success("Campaign saved.")
        st.rerun()

    if not rows:
        st.info("No campaigns created yet for this workspace.")
        return

    for r in rows:
        with st.container(border=True):
            st.markdown(f"**{r['name']}** — `{r['status']}` · Type: {r['type']} · Budget: `{r['budget']:.2f}`")
            st.caption(f"Platforms: {r['platforms']} | Objective: {r['objective'] or 'N/A'}")
