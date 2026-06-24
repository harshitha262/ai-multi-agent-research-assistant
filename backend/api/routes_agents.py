"""
Direct agent routes.

While /api/chat routes everything through the multi-agent orchestrator,
these endpoints expose each specialist agent directly with a richer,
structured response (e.g. separate `code` / `explanation` fields for the
Coding agent) for UI pages that want more than a single chat bubble.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.database.models import User, Document, AnalyticsEvent
from backend.schemas.pydantic_schemas import CodeGenerateRequest, CodeDebugRequest
from backend.api.deps import get_current_user
from backend.agents.coding_agent import coding_agent
from backend.agents.debug_agent import debug_agent
from backend.agents.research_agent import research_agent
from backend.agents.general_agent import general_agent
from backend.agents.tool_agent import tool_agent
from backend.agents.planner_agent import planner_agent

router = APIRouter(prefix="/api/agents", tags=["Agents"])


def _log_event(db: Session, user_id: int, agent_name: str, meta: dict | None = None):
    db.add(AnalyticsEvent(user_id=user_id, event_type="agent_call", agent_name=agent_name, meta=meta or {}))
    db.commit()


@router.post("/code/generate")
def generate_code(payload: CodeGenerateRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    result = coding_agent.run(prompt=payload.prompt, language=payload.language)
    _log_event(db, current_user.id, "coding", {"language": payload.language})
    return result


@router.post("/code/debug")
def debug_code(payload: CodeDebugRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    result = debug_agent.run(code=payload.code, language=payload.language, error_message=payload.error_message or "")
    _log_event(db, current_user.id, "debug", {"language": payload.language})
    return result


@router.get("/general")
def general_chat(query: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Direct access to the General Agent (plain LLM answer, no document retrieval)."""
    result = general_agent.run(query=query)
    _log_event(db, current_user.id, "general", {"query": query[:120]})
    return result


@router.get("/research")
def research(query: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    docs = db.query(Document).filter(Document.user_id == current_user.id).all()
    collection_names = [d.collection_name for d in docs if d.collection_name]
    result = research_agent.run(query=query, collection_names=collection_names)
    _log_event(db, current_user.id, "research", {"query": query[:120]})
    return result


@router.get("/tool")
def use_tool(query: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Direct access to the Tool Agent (calculator / live web search function calling)."""
    result = tool_agent.run(query=query)
    _log_event(db, current_user.id, "tool", {"query": query[:120]})
    return result


@router.get("/plan")
def use_planner(query: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Direct access to the Planner Agent (task decomposition over the user's documents)."""
    docs = db.query(Document).filter(Document.user_id == current_user.id).all()
    collection_names = [d.collection_name for d in docs if d.collection_name]
    result = planner_agent.run(query=query, collection_names=collection_names)
    _log_event(db, current_user.id, "planner", {"query": query[:120]})
    return result
