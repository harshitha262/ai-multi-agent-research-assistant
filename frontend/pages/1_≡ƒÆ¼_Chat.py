"""
Chat page — the main multi-agent chat interface.

Lets the user pick "Auto" (LangGraph orchestrator decides the agent) or
force a specific agent, optionally scope the conversation to one uploaded
document (for RAG), manage multiple chat sessions, and see which agent
answered each message via the color-coded agent badge.
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from utils.api_client import get, post, APIError
from utils.auth import load_css, require_login, agent_badge_html, chat_bubble_class

st.set_page_config(page_title="Chat · AI Assistant", page_icon="💬", layout="wide")
load_css()
require_login()

st.title("💬 Multi-Agent Chat")
st.caption("Ask anything — your message is automatically routed to the right specialist agent, or pick one manually.")

# ------------------------------------------------------------- sidebar ----
with st.sidebar:
    st.subheader("Chat settings")

    agent_choice = st.selectbox(
        "Agent",
        ["auto", "general", "research", "rag", "coding", "debug", "tool", "planner"],
        format_func=lambda a: {
            "auto": "🤖 Auto (let the orchestrator decide)",
            "general": "💬 General Agent (direct LLM answer)",
            "research": "🔎 Research Agent (search uploaded documents)",
            "rag": "📚 RAG Agent (single document)",
            "coding": "💻 Coding Agent",
            "debug": "🐞 Debug Agent",
            "tool": "🛠️ Tool Agent (calculator / web search)",
            "planner": "🧭 Planner Agent (multi-step decomposition)",
        }[a],
    )

    language = st.selectbox("Code language (Coding/Debug agents)", ["python", "java", "c++", "javascript"])

    try:
        documents = get("/api/documents") or []
    except APIError:
        documents = []

    doc_options = {"None": None}
    doc_options.update({d["filename"]: d["id"] for d in documents})
    doc_label = st.selectbox("Document context (for RAG)", list(doc_options.keys()))
    selected_document_id = doc_options[doc_label]

    st.divider()
    st.subheader("Sessions")

    try:
        sessions = get("/api/chat/sessions") or []
    except APIError:
        sessions = []

    session_options = {"+ New chat": None}
    session_options.update({f"{s['title']} (#{s['id']})": s["id"] for s in sessions})
    session_label = st.selectbox("Chat session", list(session_options.keys()))
    selected_session_id = session_options[session_label]

    if selected_session_id and st.button("🗑️ Delete this session", use_container_width=True):
        try:
            from utils.api_client import delete
            delete(f"/api/chat/sessions/{selected_session_id}")
            st.success("Session deleted.")
            st.rerun()
        except APIError as e:
            st.error(f"Could not delete session: {e.detail}")

# --------------------------------------------------------- chat history ----
if "current_session_id" not in st.session_state:
    st.session_state.current_session_id = selected_session_id
elif selected_session_id != st.session_state.get("_last_selected_session"):
    st.session_state.current_session_id = selected_session_id

st.session_state._last_selected_session = selected_session_id

if st.session_state.current_session_id:
    try:
        history = get(f"/api/chat/sessions/{st.session_state.current_session_id}/messages") or []
    except APIError:
        history = []
else:
    history = []

for msg in history:
    if msg["role"] == "user":
        st.markdown(f'<div class="chat-bubble-user">🧑 <b>You</b><br>{msg["content"]}</div>', unsafe_allow_html=True)
    else:
        badge = agent_badge_html(msg["agent"])
        bubble_cls = chat_bubble_class(msg["agent"])
        st.markdown(
            f'<div class="chat-bubble {bubble_cls}">{badge}<br>{msg["content"]}</div>',
            unsafe_allow_html=True,
        )

# ------------------------------------------------------------- input ----
user_input = st.chat_input("Ask a question, request code, paste a bug, or query your documents...")

if user_input:
    st.markdown(f'<div class="chat-bubble-user">🧑 <b>You</b><br>{user_input}</div>', unsafe_allow_html=True)
    with st.spinner("Routing to the right agent and generating a response..."):
        try:
            payload = {
                "message": user_input,
                "session_id": st.session_state.current_session_id,
                "agent": agent_choice,
                "document_id": selected_document_id,
                "language": language,
            }
            result = post("/api/chat", json=payload)
            st.session_state.current_session_id = result["session_id"]

            badge = agent_badge_html(result["agent_used"])
            bubble_cls = chat_bubble_class(result["agent_used"])
            st.markdown(
                f'<div class="chat-bubble {bubble_cls}">{badge}<br>{result["message"]["content"]}</div>',
                unsafe_allow_html=True,
            )
            if result.get("sources"):
                st.caption(f"Sources: {', '.join(result['sources'])}")
            st.rerun()
        except APIError as e:
            st.error(f"Agent call failed: {e.detail}")
