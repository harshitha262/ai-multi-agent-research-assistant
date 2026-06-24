"""
Report routes.

Generates a detailed report from a chat session's history, a free-text
topic, or a document, via the Report agent, persists it, and exposes a
download endpoint for the generated PDF.
"""
import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.database.models import User, ChatSession, ChatMessage, Document, Report, AnalyticsEvent
from backend.schemas.pydantic_schemas import ReportGenerateRequest, ReportOut
from backend.api.deps import get_current_user
from backend.agents.report_agent import report_agent
from backend.services.document_loader import load_text_from_file
from backend.core.logging_config import logger

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _gather_source_material(db: Session, current_user: User, payload: ReportGenerateRequest) -> str:
    parts = []

    if payload.topic:
        parts.append(f"Topic requested by user: {payload.topic}")

    if payload.session_id:
        session = db.query(ChatSession).filter(
            ChatSession.id == payload.session_id, ChatSession.user_id == current_user.id
        ).first()
        if session:
            messages = db.query(ChatMessage).filter(ChatMessage.session_id == session.id).order_by(ChatMessage.created_at).all()
            transcript = "\n".join(f"{m.role.upper()} ({m.agent or 'user'}): {m.content}" for m in messages)
            parts.append(f"Chat session transcript:\n{transcript}")

    if payload.document_id:
        document = db.query(Document).filter(
            Document.id == payload.document_id, Document.user_id == current_user.id
        ).first()
        if document:
            try:
                text = load_text_from_file(document.filepath)
                parts.append(f"Document '{document.filename}' content:\n{text[:6000]}")
            except ValueError:
                pass

    if not parts:
        raise HTTPException(status_code=400, detail="Provide at least one of: topic, session_id, document_id")

    return "\n\n===\n\n".join(parts)


@router.post("/generate", response_model=ReportOut, status_code=201)
def generate_report(payload: ReportGenerateRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    source_material = _gather_source_material(db, current_user, payload)

    result = report_agent.run(title=payload.title, source_material=source_material)

    report = Report(
        user_id=current_user.id,
        title=payload.title,
        content=result["response"],
        filepath=result["filepath"],
    )
    db.add(report)
    db.add(AnalyticsEvent(user_id=current_user.id, event_type="report_generate", agent_name="report",
                           meta={"title": payload.title}))
    db.commit()
    db.refresh(report)

    logger.info(f"Report generated: '{report.title}' -> {report.filepath}")
    return report


@router.get("", response_model=list[ReportOut])
def list_reports(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Report).filter(Report.user_id == current_user.id).order_by(Report.created_at.desc()).all()


@router.get("/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if not report or not os.path.exists(report.filepath):
        raise HTTPException(status_code=404, detail="Report PDF not found")
    return FileResponse(report.filepath, media_type="application/pdf", filename=os.path.basename(report.filepath))
