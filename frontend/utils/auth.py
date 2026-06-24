"""
Shared session/auth helpers used by every Streamlit page.
"""
import os
import streamlit as st


def load_css():
    css_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "style", "dark_theme.css")
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


def require_login():
    """Call at the top of every page (except the login page itself).

    Redirects to the main login screen if the user isn't authenticated.
    """
    if "access_token" not in st.session_state or not st.session_state.access_token:
        st.warning("Please log in first.")
        st.page_link("streamlit_app.py", label="⬅ Go to Login", icon="🔐")
        st.stop()


def agent_badge_html(agent: str) -> str:
    label = agent.upper() if agent else "SYSTEM"
    css_class = f"agent-{agent}" if agent else "agent-research"
    return f'<span class="agent-badge {css_class}">{label}</span>'


def chat_bubble_class(agent: str) -> str:
    return f"border-{agent}" if agent else ""
