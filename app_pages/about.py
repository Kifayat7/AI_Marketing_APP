import streamlit as st
from utils import ui

ui.header("About AI Marketing Hub", "One dashboard for every client's social media, content and email marketing")
st.markdown("""
**AI Marketing Hub** helps agencies and businesses manage marketing for many clients in one private workspace.

- 👥 **Client workspaces**: each client's data is kept separate
- 🤖 **AI content** written on your own computer with free open-source models
- 📅 **Scheduling and publishing** through official Facebook, Instagram and LinkedIn APIs
- ✉️ **Email marketing** with consent and unsubscribe management
- 📈 **Analytics and reports**

**Your data is private.** Every agency sees only its own clients, content and accounts.

**How to join:** create an account, verify your email, choose a plan, pay, upload your receipt. The owner checks it and activates your account.
""")
ui.contact_box()
