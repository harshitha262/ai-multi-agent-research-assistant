"""
Chat routes.

This is the main entry point for the "Multi-Agent Workflow" + "Chat
Interface" requirements. A single POST /api/chat endpoint accepts a
message plus an `agent` field ("auto" or an explicit agent name) and
delegates routing/execution to the LangGraph orchestrator.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.database.models import User, ChatSession, ChatMessage, Document, AnalyticsEvent
from backend.schemas.pydantic_schemas import (
    ChatRequest, ChatResponse, ChatMessageOut, ChatSessionOut,
)
from backend.api.deps import get_current_user
from backend.agents.orchestrator import run_orchestrator
from backend.core.logging_config import logger
from backend.core.rate_limit import limiter

router = APIRouter(prefix="/api/chat", tags=["Chat"])


@router.post("", response_model=ChatResponse)
@limiter.limit("30/minute")
def chat(payload: ChatRequest, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # ---- resolve / create chat session ----
    if payload.session_id:
        session = db.query(ChatSession).filter(
            ChatSession.id == payload.session_id, ChatSession.user_id == current_user.id
        ).first()
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")
    else:
        title = payload.message[:50] + ("..." if len(payload.message) > 50 else "")
        session = ChatSession(user_id=current_user.id, title=title or "New Chat")
        db.add(session)
        db.commit()
        db.refresh(session)

    # ---- store the user's message ----
    user_msg = ChatMessage(session_id=session.id, role="user", agent="", content=payload.message)
    db.add(user_msg)
    db.commit()

    # ---- resolve document context for RAG / Research agents ----
    collection_name = None
    collection_names = []
    if payload.document_id:
        doc = db.query(Document).filter(
            Document.id == payload.document_id, Document.user_id == current_user.id
        ).first()
        if doc:
            collection_name = doc.collection_name
    all_docs = db.query(Document).filter(Document.user_id == current_user.id).all()
    collection_names = [d.collection_name for d in all_docs if d.collection_name]

    # ---- run the multi-agent orchestrator ----
    try:
        result = run_orchestrator(
            message=payload.message,
            requested_agent=payload.agent,
            collection_names=collection_names,
            collection_name=collection_name,
            language=payload.language or "python",
        )
    except Exception as exc:
        logger.exception("Orchestrator failed")
        raise HTTPException(status_code=500, detail=f"Agent execution failed: {exc}")

    agent_used = result.get("agent_used", "general")
    response_text = result.get("response", "")
    sources = result.get("sources", [])

    # ---- persist assistant message ----
    assistant_msg = ChatMessage(session_id=session.id, role="assistant", agent=agent_used, content=response_text)
    db.add(assistant_msg)

    db.add(AnalyticsEvent(user_id=current_user.id, event_type="agent_call", agent_name=agent_used,
                           meta={"session_id": session.id}))
    db.commit()
    db.refresh(assistant_msg)

    return ChatResponse(
        session_id=session.id,
        agent_used=agent_used,
        message=ChatMessageOut.model_validate(assistant_msg),
        sources=sources,
    )


@router.get("/sessions", response_model=list[ChatSessionOut])
def list_sessions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(ChatSession).filter(ChatSession.user_id == current_user.id).order_by(ChatSession.created_at.desc()).all()


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageOut])
def get_session_messages(session_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    session = db.query(ChatSession).filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return db.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at.asc()).all()


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    session = db.query(ChatSession).filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    db.delete(session)
    db.commit()
    return None
