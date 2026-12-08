import streamlit as st
from services.subscription_service import access_state, STATE_LABELS
from utils import ui
from utils.authentication import current_user

user = current_user()
state = access_state(user)
ui.header("Account notice", STATE_LABELS.get(state, state))
text = {"suspended": "Your account has been suspended. Please contact the owner to resolve this.",
        "rejected": "Your registration was not approved. Please contact the owner for details."}
if user["role"] != "Agency Admin" and state != "active":
    st.warning("Your agency's subscription is not active. Please ask your agency administrator.")
else:
    st.error(text.get(state, "Your account cannot use the platform right now."))
ui.contact_box()
