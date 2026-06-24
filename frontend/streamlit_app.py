"""
Streamlit frontend entrypoint.

Handles login / registration. Once authenticated, the user is directed to
use the pages in the sidebar (auto-discovered by Streamlit's multipage app
mechanism from the `pages/` directory):

    Chat | Documents | Quiz | Dashboard | Analytics | Reports

Run with:  streamlit run frontend/streamlit_app.py
"""
import streamlit as st

from utils.api_client import login, register, APIError
from utils.auth import load_css

st.set_page_config(
    page_title="AI Multi-Agent Research & Coding Assistant",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_css()

if "access_token" not in st.session_state:
    st.session_state.access_token = None
    st.session_state.user = None


def _do_login(username: str, password: str):
    try:
        result = login(username, password)
        st.session_state.access_token = result["access_token"]
        st.session_state.user = result["user"]
        st.success(f"Welcome back, {result['user']['username']}!")
        st.rerun()
    except APIError as e:
        st.error(f"Login failed: {e.detail}")


def _do_register(username: str, email: str, password: str, full_name: str):
    try:
        result = register(username, email, password, full_name)
        st.session_state.access_token = result["access_token"]
        st.session_state.user = result["user"]
        st.success(f"Account created! Welcome, {result['user']['username']}.")
        st.rerun()
    except APIError as e:
        st.error(f"Registration failed: {e.detail}")


# ============================================================ Logged in ====
if st.session_state.access_token:
    user = st.session_state.user
    st.title("🧠 AI Multi-Agent Research & Coding Assistant")
    st.markdown(
        f"Signed in as **{user['username']}**. Use the navigation in the sidebar "
        "to access Chat, Documents, Quiz, Dashboard, Analytics, and Reports."
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(
            """<div class="app-card">
            <span class="agent-badge agent-research">RESEARCH</span><br>
            <span class="agent-badge agent-rag">RAG</span><br>
            Search and chat with your uploaded documents.
            </div>""",
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            """<div class="app-card">
            <span class="agent-badge agent-coding">CODING</span><br>
            <span class="agent-badge agent-debug">DEBUG</span><br>
            Generate, explain, debug, and optimize code.
            </div>""",
            unsafe_allow_html=True,
        )
    with col3:
        st.markdown(
            """<div class="app-card">
            <span class="agent-badge agent-quiz">QUIZ</span><br>
            <span class="agent-badge agent-report">REPORT</span><br>
            Test your knowledge and export detailed reports.
            </div>""",
            unsafe_allow_html=True,
        )

    st.divider()
    st.subheader("Getting started")
    st.markdown(
        "1. Open **📁 Documents** and upload a PDF, DOCX, or TXT file.\n"
        "2. Open **💬 Chat** and ask questions — the system automatically routes "
        "your message to the right agent (Research, RAG, Coding, or Debug).\n"
        "3. Open **🧪 Quiz** to auto-generate MCQs from a document and test yourself.\n"
        "4. Open **📄 Reports** to compile a polished PDF report.\n"
        "5. Open **📊 Dashboard** and **📈 Analytics** to track your usage."
    )

    if st.button("Log out"):
        st.session_state.access_token = None
        st.session_state.user = None
        st.rerun()

# ============================================================ Logged out ===
else:
    st.title("🧠 AI Multi-Agent Research & Coding Assistant")
    st.caption("Research automation · RAG · Multi-agent orchestration · Code generation · Document intelligence")

    tab_login, tab_register = st.tabs(["🔐 Login", "🆕 Create Account"])

    with tab_login:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in", type="primary", use_container_width=True)
            if submitted:
                if username and password:
                    _do_login(username, password)
                else:
                    st.error("Please enter both username and password.")

    with tab_register:
        with st.form("register_form"):
            r_username = st.text_input("Username", key="r_username")
            r_email = st.text_input("Email", key="r_email")
            r_full_name = st.text_input("Full name (optional)", key="r_full_name")
            r_password = st.text_input("Password", type="password", key="r_password")
            r_submitted = st.form_submit_button("Create account", type="primary", use_container_width=True)
            if r_submitted:
                if r_username and r_email and r_password:
                    _do_register(r_username, r_email, r_password, r_full_name)
                else:
                    st.error("Username, email, and password are required.")

st.markdown('<div class="app-footer">AI Multi-Agent Research &amp; Coding Assistant · FastAPI + LangGraph + ChromaDB</div>', unsafe_allow_html=True)
