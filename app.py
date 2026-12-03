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

    with get_db() as db:
        db_user = db.query(User).filter(User.id == user["id"]).first()
        if not db_user or not db_user.is_active:
            logout_session()
            st.rerun()
        role_name = db_user.role.name if db_user.role else "Agency Admin"
        is_approved = True if (role_name == "Super Admin" or (db_user.email or "").lower() == "kifayathussain0909@gmail.com") else bool(db_user.is_payment_approved)
        user = {
            "id": db_user.id,
            "full_name": db_user.full_name,
            "email": db_user.email,
            "role": role_name,
            "client_id": db_user.client_id,
            "is_payment_approved": is_approved,
        }
        st.session_state["auth_user"] = user

    if not is_approved:
        _render_payment_gate(user)
        return

    if is_app_owner(user):
        if render_owner_dashboard(user) != "workspace":
            return

    with st.sidebar:
        logo_file = Config.ASSETS_DIR / "logo.png"
        if Path(logo_file).exists():
            st.image(str(logo_file), width=160)
        st.markdown(f"### {Config.APP_NAME}")
        st.caption(f"**{user['full_name']}** · `{user['role']}`")

        allowed_sections = [s for s in Config.NAV_SECTIONS if can_access_section(user["role"], s)]
        if "nav_section" not in st.session_state or st.session_state["nav_section"] not in allowed_sections:
            st.session_state["nav_section"] = allowed_sections[0]

        selected_section = st.radio(
            "Navigation",
            options=allowed_sections,
            key="nav_section",
            label_visibility="collapsed",
        )

        st.divider()
        theme_note = st.toggle("Compact Metric View", value=False, key="compact_metrics")
        if st.button("Sign Out", use_container_width=True):
            with get_db() as db:
                log_activity(db, "User logged out", user_id=user["id"], client_id=user.get("client_id"))
            logout_session()
            st.rerun()

    st.markdown(
        f"""
        <div class="hub-header">
            <h1>{selected_section}</h1>
            <p>AI Marketing Hub · Workspace: {user['role']}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if user["role"] == "Super Admin" or (user.get("email") or "").lower() == "kifayathussain0909@gmail.com":
        _render_admin_payment_approvals(user)

    page_phase_map = {
        "Client Management": ("Phase 2", clients.render),
        "Social Media Accounts": ("Phase 3", social_accounts.render),
        "AI Content Generator": ("Phase 4", ai_generator.render),
        "Content Studio": ("Phase 5", content_studio.render),
        "Media Library": ("Phase 5", media_library.render),
        "Content Calendar": ("Phase 6", calendar.render),
        "Social Media Publishing": ("Phase 7", publishing.render),
        "Campaign Management": ("Phase 8", campaigns.render),
        "Email Marketing": ("Phase 8", email_marketing.render),
        "Customer Management": ("Phase 8", customers.render),
        "Analytics & Reports": ("Phase 9", analytics.render),
    }

    if selected_section == "Dashboard":
        dashboard.render(user, compact=theme_note)
    elif selected_section == "Settings":
        settings.render(user)
    elif selected_section in page_phase_map:
        phase_label, renderer = page_phase_map[selected_section]
        renderer(user, preview_mode=True, phase_label=phase_label)


if __name__ == "__main__":
    main()
