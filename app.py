                    "pkr_details": pkr_details.strip(),
                    "usd_fee": usd_fee.strip() or "$15 USD",
                    "usd_details": usd_details.strip(),
                }
                st.success("Payment instructions updated.")

        with get_db() as db:
            users_list = db.query(User).order_by(User.created_at.desc()).all()
            role_map = {r.id: r.name for r in db.query(Role).all()}
            user_items = []
            for u in users_list:
                role_name = role_map.get(u.role_id, "Agency Admin")
                if role_name == "Super Admin":
                    continue
                latest_req = (
                    db.query(PaymentRequest)
                    .filter(PaymentRequest.user_id == u.id)
                    .order_by(PaymentRequest.submitted_at.desc())
                    .first()
                )
                user_items.append(
                    {
                        "id": u.id,
                        "full_name": u.full_name,
                        "email": u.email,
                        "verified": u.is_email_verified,
                        "approved": u.is_payment_approved,
                        "currency": latest_req.currency if latest_req else u.payment_currency,
                        "amount": latest_req.amount if latest_req else u.payment_amount,
                        "method": latest_req.method if latest_req else "-",
                        "ref": latest_req.reference_code if latest_req else u.payment_reference,
                        "status": latest_req.status if latest_req else ("Approved" if u.is_payment_approved else "Unpaid"),
                        "req_id": latest_req.id if latest_req else None,
                    }
                )

        if not user_items:
            st.caption("No customer accounts registered yet.")
            return

        for item in user_items:
            with st.container(border=True):
                st.markdown(
                    f"**{item['full_name']}** (`{item['email']}`) — Email Verified: `{item['verified']}` | "
                    f"Payment: `{item['amount']} {item['currency']}` ({item['method']}) | Ref: `{item['ref'] or 'None'}` | "
                    f"Status: **{item['status']}** | Access Approved: **`{item['approved']}`**"
                )
                b1, b2 = st.columns(2)
                if b1.button("Approve Access", key=f"approve_u_{item['id']}", type="primary"):
                    with get_db() as db:
                        ok, msg = approve_user_payment(db, item["id"], item["req_id"])
                        if ok:
                            log_activity(db, "Approved user payment", f"Approved {item['email']}", user_id=admin_user["id"])
                    st.success(msg)
                    st.rerun()
                if b2.button("Revoke / Reject", key=f"reject_u_{item['id']}"):
                    with get_db() as db:
                        ok, msg = reject_user_payment(db, item["id"], item["req_id"])
                        if ok:
                            log_activity(db, "Revoked user payment", f"Revoked {item['email']}", user_id=admin_user["id"])
                    st.warning(msg)
                    st.rerun()



def is_app_owner(user_dict) -> bool:
    return (user_dict.get("email") or "").strip().lower() == "kifayathussain0909@gmail.com"


def render_owner_dashboard(user_dict) -> None:
    import streamlit as st
    from database import SessionLocal
    from models import PaymentRequest, User

    st.markdown("## Owner Command Center — Users & Payment Requests")
    st.caption(f"Signed in as App Owner: {user_dict.get('email', 'kifayathussain0909@gmail.com')}")
    top_l, top_r = st.columns([3, 1])
    switch_ws = top_l.toggle("Preview Marketing Workspace", value=False)
    if top_r.button("Sign Out", use_container_width=True):
        logout_session()
        st.rerun()
    if switch_ws:
        return "workspace"

    db = SessionLocal()
    try:
        all_users = db.query(User).order_by(User.id.desc()).all()
        pending_requests = db.query(PaymentRequest).filter(PaymentRequest.status == "pending").order_by(PaymentRequest.id.desc()).all()
        pending_users = [u for u in all_users if not getattr(u, "is_payment_approved", False)]
        approved_users = [u for u in all_users if getattr(u, "is_payment_approved", False)]

        c1, c2, c3 = st.columns(3)
        c1.metric("Total Users", len(all_users))
        c2.metric("Pending Requests", max(len(pending_requests), len(pending_users)))
        c3.metric("Approved Users", len(approved_users))

        st.markdown("### Pending Payment Requests")
        if not pending_requests and not pending_users:
            st.info("No pending payment requests right now.")
        else:
            for req in pending_requests:
                req_user = db.query(User).filter(User.id == req.user_id).first()
                email_label = req_user.email if req_user else f"User #{req.user_id}"
                with st.container(border=True):
                    st.write(f"**{email_label}** — {req.amount} {req.currency} via **{req.method}** | Ref: `{req.reference}`")
                    if req.notes:
                        st.caption(f"Notes: {req.notes}")
                    col_a, col_b = st.columns(2)
                    if col_a.button("Approve", key=f"approve_req_{req.id}"):
                        req.status = "approved"
                        if req_user:
                            req_user.is_payment_approved = True
                            req_user.is_active = True
                        db.commit()
                        st.rerun()
                    if col_b.button("Reject", key=f"reject_req_{req.id}"):
                        req.status = "rejected"
                        db.commit()
                        st.rerun()

        st.markdown("### All Registered Users")
        rows = [
            {
                "ID": u.id,
                "Name": u.full_name,
                "Email": u.email,
                "Verified": bool(getattr(u, "is_email_verified", False)),
                "Approved": bool(getattr(u, "is_payment_approved", False)),
                "Currency": getattr(u, "payment_currency", ""),
                "Amount": getattr(u, "payment_amount", 0.0),
                "Reference": getattr(u, "payment_reference", ""),
            }
            for u in all_users
        ]
        st.dataframe(rows, width="stretch")
    finally:
        db.close()

def main() -> None:
    st.set_page_config(
        page_title=Config.APP_NAME,
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _load_css()

    try:
        init_db()
        with get_db() as db:
            seed_demo_data(db)
    except Exception as exc:
        st.error(f"Database initialization failed: {exc}")
        st.stop()

    user = get_current_user()
    if not user:
        _render_login_screen()
        return
