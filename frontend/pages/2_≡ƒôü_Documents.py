"""
Documents page — the "File Upload System" + RAG ingestion front-end.

Lets the user upload PDF/DOCX/TXT files (each is automatically chunked,
embedded, and stored in its own ChromaDB collection by the RAG agent),
view ingestion stats, and delete documents.
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from utils.api_client import get, post, delete, APIError
from utils.auth import load_css, require_login

st.set_page_config(page_title="Documents · AI Assistant", page_icon="📁", layout="wide")
load_css()
require_login()

st.title("📁 Document Intelligence")
st.caption("Upload PDF, DOCX, or TXT files. Each document is chunked and embedded for retrieval by the RAG and Research agents.")

with st.form("upload_form", clear_on_submit=True):
    uploaded_file = st.file_uploader("Choose a file", type=["pdf", "docx", "txt", "md"])
    submitted = st.form_submit_button("📤 Upload & process", type="primary")
    if submitted:
        if not uploaded_file:
            st.error("Please choose a file first.")
        else:
            with st.spinner("Extracting text, chunking, and creating embeddings..."):
                try:
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue())}
                    doc = post("/api/documents/upload", files=files)
                    st.success(f"'{doc['filename']}' processed into {doc['num_chunks']} chunks ✅")
                except APIError as e:
                    st.error(f"Upload failed: {e.detail}")

st.divider()
st.subheader("Your documents")

try:
    documents = get("/api/documents") or []
except APIError as e:
    st.error(f"Could not load documents: {e.detail}")
    documents = []

if not documents:
    st.info("No documents uploaded yet. Use the form above to get started — try the sample files in `sample_data/`.")
else:
    for doc in documents:
        col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
        with col1:
            st.markdown(f"**{doc['filename']}**")
            st.caption(f"Uploaded {doc['uploaded_at']}")
        with col2:
            st.markdown(f"`{doc['filetype'].upper()}`")
        with col3:
            st.markdown(f"{doc['num_chunks']} chunks")
        with col4:
            if st.button("🗑️ Delete", key=f"del_{doc['id']}"):
                try:
                    delete(f"/api/documents/{doc['id']}")
                    st.success("Deleted.")
                    st.rerun()
                except APIError as e:
                    st.error(f"Could not delete: {e.detail}")
        st.markdown("---")
