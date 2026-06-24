"""
Analytics page — the "Analytics Page" requirement.

Visualizes agent usage breakdown, message activity over time, quiz score
progress, and document type distribution using Plotly, with each agent's
chart segment colored using the same agent-color taxonomy as the rest of
the app (see frontend/style/dark_theme.css).
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.api_client import get, APIError
from utils.auth import load_css, require_login

st.set_page_config(page_title="Analytics · AI Assistant", page_icon="📈", layout="wide")
load_css()
require_login()

st.title("📈 Analytics")
st.caption("Usage trends across agents, conversations, and quizzes.")

AGENT_COLORS = {
    "research": "#60A5FA",
    "rag": "#A78BFA",
    "coding": "#34D399",
    "debug": "#F87171",
    "quiz": "#FBBF24",
    "report": "#F472B6",
}

PLOT_TEMPLATE = dict(
    paper_bgcolor="#161B22",
    plot_bgcolor="#161B22",
    font=dict(color="#E6EDF3", family="Inter"),
)

try:
    data = get("/api/analytics")
except APIError as e:
    st.error(f"Could not load analytics: {e.detail}")
    st.stop()

col1, col2 = st.columns(2)

# ------------------------------------------------------- agent usage ----
with col1:
    st.subheader("Agent usage breakdown")
    usage = data["agent_usage"]
    if usage:
        df = pd.DataFrame(usage)
        colors = [AGENT_COLORS.get(a, "#5EEAD4") for a in df["agent_name"]]
        fig = go.Figure(data=[go.Pie(
            labels=df["agent_name"].str.upper(), values=df["count"],
            marker=dict(colors=colors), hole=0.45,
        )])
        fig.update_layout(**PLOT_TEMPLATE, showlegend=True, height=350)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No agent activity yet — start a chat to see this chart populate.")

# ----------------------------------------------------- documents/type ----
with col2:
    st.subheader("Documents by file type")
    docs = data["documents_per_type"]
    if docs:
        df = pd.DataFrame(docs)
        fig = px.bar(df, x="filetype", y="count", color="filetype",
                     color_discrete_sequence=px.colors.qualitative.Set2)
        fig.update_layout(**PLOT_TEMPLATE, showlegend=False, height=350)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No documents uploaded yet.")

st.divider()

# ---------------------------------------------------- messages per day ----
st.subheader("Message activity over time")
msgs = data["messages_per_day"]
if msgs:
    df = pd.DataFrame(msgs)
    fig = px.line(df, x="date", y="count", markers=True)
    fig.update_traces(line_color="#5EEAD4")
    fig.update_layout(**PLOT_TEMPLATE, height=320)
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No chat activity yet.")

# ------------------------------------------------------- quiz scores ----
st.subheader("Quiz score progress")
scores = data["quiz_scores_over_time"]
if scores:
    df = pd.DataFrame(scores)
    fig = px.line(df, x="date", y="score", markers=True, range_y=[0, 100])
    fig.update_traces(line_color="#FBBF24")
    fig.update_layout(**PLOT_TEMPLATE, height=320)
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No quiz attempts yet — take a quiz to see your progress here.")
