"""
Dashboard page — the "Project Dashboard" requirement.

Shows top-line usage metrics for the current user at a glance.
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from utils.api_client import get, APIError
from utils.auth import load_css, require_login

st.set_page_config(page_title="Dashboard · AI Assistant", page_icon="📊", layout="wide")
load_css()
require_login()

st.title("📊 Project Dashboard")
st.caption("A snapshot of your activity across every agent in the platform.")

try:
    summary = get("/api/dashboard/summary")
except APIError as e:
    st.error(f"Could not load dashboard: {e.detail}")
    st.stop()


def metric_card(label: str, value):
    st.markdown(
        f"""<div class="metric-card">
            <div class="metric-value">{value}</div>
            <div class="metric-label">{label}</div>
        </div>""",
        unsafe_allow_html=True,
    )


row1 = st.columns(3)
with row1[0]:
    metric_card("Documents uploaded", summary["total_documents"])
with row1[1]:
    metric_card("Chat sessions", summary["total_chat_sessions"])
with row1[2]:
    metric_card("Total messages", summary["total_messages"])

row2 = st.columns(3)
with row2[0]:
    metric_card("Quizzes generated", summary["total_quizzes"])
with row2[1]:
    metric_card("Reports created", summary["total_reports"])
with row2[2]:
    metric_card("Average quiz score", f"{summary['average_quiz_score']}%")

st.divider()
st.markdown(
    "Use the sidebar to jump straight into **💬 Chat**, **📁 Documents**, **🧪 Quiz**, "
    "or **📄 Reports**. Visit **📈 Analytics** for deeper usage trends."
)
