"""
Analytics routes.

Powers the "Analytics Page" requirement, deriving simple aggregate charts
from the `analytics_events`, `chat_messages`, and `quiz_attempts` tables:
  * agent usage breakdown (which agents are used most)
  * messages per day (activity trend)
  * quiz scores over time (learning progress)
  * documents by file type
"""
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.database.models import User, AnalyticsEvent, ChatMessage, ChatSession, QuizAttempt, Document
from backend.schemas.pydantic_schemas import AnalyticsOut, AgentUsageStat
from backend.api.deps import get_current_user

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("", response_model=AnalyticsOut)
def get_analytics(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    uid = current_user.id

    # ---- agent usage breakdown ----
    usage_rows = (
        db.query(AnalyticsEvent.agent_name, func.count(AnalyticsEvent.id))
        .filter(AnalyticsEvent.user_id == uid, AnalyticsEvent.agent_name != "")
        .group_by(AnalyticsEvent.agent_name)
        .all()
    )
    agent_usage = [AgentUsageStat(agent_name=name, count=count) for name, count in usage_rows]

    # ---- messages per day ----
    msg_rows = (
        db.query(func.date(ChatMessage.created_at), func.count(ChatMessage.id))
        .join(ChatSession, ChatMessage.session_id == ChatSession.id)
        .filter(ChatSession.user_id == uid)
        .group_by(func.date(ChatMessage.created_at))
        .order_by(func.date(ChatMessage.created_at))
        .all()
    )
    messages_per_day = [{"date": str(d), "count": c} for d, c in msg_rows]

    # ---- quiz scores over time ----
    attempt_rows = (
        db.query(QuizAttempt.submitted_at, QuizAttempt.score)
        .filter(QuizAttempt.user_id == uid)
        .order_by(QuizAttempt.submitted_at)
        .all()
    )
    quiz_scores_over_time = [{"date": str(d), "score": s} for d, s in attempt_rows]

    # ---- documents per type ----
    doc_rows = (
        db.query(Document.filetype, func.count(Document.id))
        .filter(Document.user_id == uid)
        .group_by(Document.filetype)
        .all()
    )
    documents_per_type = [{"filetype": ft, "count": c} for ft, c in doc_rows]

    return AnalyticsOut(
        agent_usage=agent_usage,
        messages_per_day=messages_per_day,
        quiz_scores_over_time=quiz_scores_over_time,
        documents_per_type=documents_per_type,
    )
