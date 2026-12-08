import html
import streamlit as st
import config


def load_css():
    css = (config.BASE_DIR / "assets" / "styles.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def header(title, subtitle=""):
    st.markdown(f'<div class="hero"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>',
                unsafe_allow_html=True)


def kpi(label, value, sub=""):
    e = lambda x: html.escape(str(x))
    st.markdown(f'<div class="kpi"><div class="l">{e(label)}</div><div class="v">{e(value)}</div>'
                f'<div class="s">{e(sub)}</div></div>', unsafe_allow_html=True)


def flash(msg, kind="success"):
    """Remember a message across st.rerun() so the user sees it."""
    st.session_state["_flash"] = (kind, msg)


def show_flash():
    f = st.session_state.pop("_flash", None)
    if f:
        {"success": st.success, "error": st.error, "warning": st.warning}.get(f[0], st.info)(f[1])


def coming_soon(title, phase, features):
    header(title, f"Planned for {phase}")
    st.info(f"This page is built in **{phase}** of the roadmap. The database tables it needs already exist.")
    st.markdown("**What it will include:**\n" + "\n".join(f"- {f}" for f in features))


def contact_box(title="Need help? Contact the owner"):
    """Small support section: WhatsApp, email and (when logged in) the ticket page."""
    st.markdown(f"**{title}**")
    c1, c2, c3 = st.columns(3)
    c1.link_button("💬 Contact via WhatsApp", config.WHATSAPP_URL, use_container_width=True)
    c2.link_button("✉️ Send Email", config.MAILTO_URL, use_container_width=True)
    with c3:
        try:
            st.page_link("app_pages/contact.py", label="🎫 Submit Support Ticket", use_container_width=True)
        except Exception:
            pass


def dev_outbox(email):
    """DEV_MODE only: show 'sent' emails so you can click links without a mail server."""
    from services.email_service import dev_outbox_for
    msgs = dev_outbox_for(email)
    if msgs:
        with st.expander("🧪 DEV MODE: emails that would have been sent", expanded=True):
            for m in msgs:
                st.write(f"**{m['subject']}** to {m['to']}")
                if m.get("code"):
                    st.markdown(f"**Verification code: `{m['code']}`**")
                if m["link"]:
                    st.code(m["link"])


def fmt_pkr(x):
    return f"PKR {float(x or 0):,.0f}"


def client_picker(user, key="client", label="Client"):
    """Select box of the user's clients. Returns (client_id, client object). Stops the page if there are none."""
    from services import client_service
    clients = client_service.list_clients(user)
    if not clients:
        st.info("Add a client first in **Client Management**.")
        st.stop()
    cid = st.selectbox(label, [c.id for c in clients], key=key,
                       format_func=lambda i: next(c.business_name for c in clients if c.id == i))
    return cid, next(c for c in clients if c.id == cid)


STATUS_ICON = {"published": "🟢", "scheduled": "🕒", "draft": "📝", "failed": "🔴", "publishing": "⏳"}
PLATFORM_ICON = {"Facebook": "📘", "Instagram": "📸", "LinkedIn": "💼"}
