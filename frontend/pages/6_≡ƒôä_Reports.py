"""
Reports page — the Report Agent front-end.

Generates a detailed report from a chat session, a free-text topic, and/or
a document, then offers a PDF download (export handled server-side by
backend/services/pdf_export.py).
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from utils.api_client import get, post, download, APIError
from utils.auth import load_css, require_login

st.set_page_config(page_title="Reports · AI Assistant", page_icon="📄", layout="wide")
load_css()
require_login()

st.title("📄 Report Agent")
st.caption("Compile a chat session, a topic, and/or a document into a polished, downloadable PDF report.")

try:
    sessions = get("/api/chat/sessions") or []
except APIError:
    sessions = []
try:
    documents = get("/api/documents") or []
except APIError:
    documents = []

with st.form("report_form"):
    title = st.text_input("Report title", placeholder="e.g. Quarterly Research Summary")
    topic = st.text_area("Additional topic / instructions (optional)", placeholder="What should this report focus on?")

    session_map = {"None": None}
    session_map.update({f"{s['title']} (#{s['id']})": s["id"] for s in sessions})
    session_label = st.selectbox("Base on chat session (optional)", list(session_map.keys()))

    doc_map = {"None": None}
    doc_map.update({d["filename"]: d["id"] for d in documents})
    doc_label = st.selectbox("Base on document (optional)", list(doc_map.keys()))

    submitted = st.form_submit_button("📝 Generate report", type="primary")

    if submitted:
        if not title:
            st.error("Please provide a report title.")
        else:
            with st.spinner("Composing report and rendering PDF..."):
                try:
                    report = post("/api/reports/generate", json={
                        "title": title,
                        "topic": topic or None,
                        "session_id": session_map[session_label],
                        "document_id": doc_map[doc_label],
                    })
                    st.success(f"Report '{report['title']}' generated!")
                    st.session_state.last_report_id = report["id"]
                except APIError as e:
                    st.error(f"Could not generate report: {e.detail}")

if st.session_state.get("last_report_id"):
    try:
        pdf_bytes = download(f"/api/reports/{st.session_state.last_report_id}/download")
        st.download_button("⬇️ Download PDF", data=pdf_bytes, file_name="report.pdf", mime="application/pdf")
    except APIError:
        pass

st.divider()
st.subheader("Past reports")
try:
    reports = get("/api/reports") or []
    if reports:
        for r in reports:
            col1, col2 = st.columns([4, 1])
            with col1:
                st.markdown(f"**{r['title']}** — created {r['created_at']}")
            with col2:
                try:
                    pdf_bytes = download(f"/api/reports/{r['id']}/download")
                    st.download_button("⬇️ PDF", data=pdf_bytes, file_name=f"{r['title']}.pdf",
                                        mime="application/pdf", key=f"dl_{r['id']}")
                except APIError:
                    st.caption("File unavailable")
    else:
        st.caption("No reports generated yet.")
except APIError as e:
    st.error(f"Could not load reports: {e.detail}")
