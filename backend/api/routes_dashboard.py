"""
Dashboard routes.

Powers the "Project Dashboard" requirement: a single summary endpoint
aggregating counts across documents, chats, quizzes, and reports for the
current user.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.database.models import User, Document, ChatSession, ChatMessage, Quiz, QuizAttempt, Report
from backend.schemas.pydantic_schemas import DashboardSummary
from backend.api.deps import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    uid = current_user.id

    total_documents = db.query(func.count(Document.id)).filter(Document.user_id == uid).scalar() or 0
    total_chat_sessions = db.query(func.count(ChatSession.id)).filter(ChatSession.user_id == uid).scalar() or 0
    total_messages = (
        db.query(func.count(ChatMessage.id))
        .join(ChatSession, ChatMessage.session_id == ChatSession.id)
        .filter(ChatSession.user_id == uid)
        .scalar() or 0
    )
    total_quizzes = db.query(func.count(Quiz.id)).filter(Quiz.user_id == uid).scalar() or 0
    total_reports = db.query(func.count(Report.id)).filter(Report.user_id == uid).scalar() or 0
    avg_score = db.query(func.avg(QuizAttempt.score)).filter(QuizAttempt.user_id == uid).scalar()

    return DashboardSummary(
        total_documents=total_documents,
        total_chat_sessions=total_chat_sessions,
        total_messages=total_messages,
        total_quizzes=total_quizzes,
        total_reports=total_reports,
        average_quiz_score=round(avg_score, 2) if avg_score else 0.0,
    )
