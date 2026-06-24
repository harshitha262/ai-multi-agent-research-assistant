"""
Quiz page — the Quiz Agent front-end.

Generate MCQs from any uploaded document, answer them in an interactive
form, submit for scoring, and review per-question correctness.
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from utils.api_client import get, post, APIError
from utils.auth import load_css, require_login

st.set_page_config(page_title="Quiz · AI Assistant", page_icon="🧪", layout="wide")
load_css()
require_login()

st.title("🧪 Quiz Agent")
st.caption("Auto-generate multiple-choice questions from a document, take the quiz, and get scored instantly.")

# ------------------------------------------------------------ generate ----
st.subheader("Generate a new quiz")

try:
    documents = get("/api/documents") or []
except APIError:
    documents = []

if not documents:
    st.info("Upload a document on the Documents page first.")
else:
    doc_map = {d["filename"]: d["id"] for d in documents}
    col1, col2 = st.columns([3, 1])
    with col1:
        doc_label = st.selectbox("Source document", list(doc_map.keys()))
    with col2:
        num_questions = st.number_input("Number of questions", min_value=1, max_value=20, value=5)

    if st.button("🎯 Generate quiz", type="primary"):
        with st.spinner("Generating questions..."):
            try:
                quiz = post("/api/quiz/generate", json={
                    "document_id": doc_map[doc_label],
                    "num_questions": int(num_questions),
                })
                st.session_state.active_quiz = quiz
                st.session_state.quiz_submitted = False
                st.success(f"Quiz '{quiz['title']}' generated with {len(quiz['questions'])} questions!")
            except APIError as e:
                st.error(f"Could not generate quiz: {e.detail}")

st.divider()

# --------------------------------------------------------- take quiz ----
quiz = st.session_state.get("active_quiz")

if quiz:
    st.subheader(f"📝 {quiz['title']}")
    answers = {}
    with st.form("quiz_form"):
        for q in quiz["questions"]:
            st.markdown(f"**{q['question_text']}**")
            option_labels = [f"{k}. {v}" for k, v in q["options"].items()]
            choice = st.radio("Select an answer", option_labels, key=f"q_{q['id']}", label_visibility="collapsed")
            answers[q["id"]] = choice.split(".")[0].strip()
            st.markdown(" ")

        submit = st.form_submit_button("✅ Submit quiz", type="primary")

    if submit:
        with st.spinner("Scoring..."):
            try:
                result = post("/api/quiz/submit", json={"quiz_id": quiz["id"], "answers": answers})
                st.session_state.quiz_result = result
                st.session_state.quiz_submitted = True
            except APIError as e:
                st.error(f"Could not submit quiz: {e.detail}")

    if st.session_state.get("quiz_submitted"):
        result = st.session_state.quiz_result
        st.divider()
        st.subheader("📊 Results")
        score = result["score"]
        color = "🟢" if score >= 70 else ("🟡" if score >= 40 else "🔴")
        st.markdown(f"### {color} Score: {score}% ({result['correct_count']}/{result['total_questions']} correct)")
        st.progress(min(score / 100, 1.0))

        for item in result["breakdown"]:
            icon = "✅" if item["is_correct"] else "❌"
            st.markdown(
                f"{icon} **{item['question_text']}**  \n"
                f"Your answer: `{item['chosen']}` · Correct answer: `{item['correct_option']}`"
            )
else:
    st.info("Generate a quiz above to get started.")

# ------------------------------------------------------------- history ----
st.divider()
st.subheader("Past quizzes")
try:
    quizzes = get("/api/quiz") or []
    if quizzes:
        for q in quizzes:
            st.markdown(f"- **{q['title']}** — {len(q['questions'])} questions · created {q['created_at']}")
    else:
        st.caption("No quizzes generated yet.")
except APIError as e:
    st.error(f"Could not load quiz history: {e.detail}")
