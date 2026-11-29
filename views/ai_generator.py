import streamlit as st


def render(_user: dict, phase_label: str = "Upcoming Phase", **_kwargs) -> None:
    st.info(f"This module is connected in the navigation bar and will be implemented in **{phase_label}**.")
