"""
Upload routes.

Handles the "File Upload System" + triggers the RAG agent's ingestion
pipeline (extract -> chunk -> embed -> store in Chroma) for every uploaded
document.
"""
import os
import shutil

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.database.models import User, Document, AnalyticsEvent
from backend.schemas.pydantic_schemas import DocumentOut
from backend.api.deps import get_current_user
from backend.agents.rag_agent import rag_agent
from backend.services.document_loader import SUPPORTED_EXTENSIONS
from backend.core.config import settings
from backend.core.logging_config import logger
from backend.core.rate_limit import limiter

router = APIRouter(prefix="/api/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentOut, status_code=201)
@limiter.limit("20/minute")
def upload_document(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}")

    user_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(user_dir, exist_ok=True)
    dest_path = os.path.join(user_dir, file.filename)

    try:
        with open(dest_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as exc:
        logger.exception("Failed to save uploaded file")
        raise HTTPException(status_code=500, detail=f"Could not save file: {exc}")

    # Create the Document row first so we have a stable document_id for the
    # Chroma collection name, then ingest.
    document = Document(
        user_id=current_user.id,
        filename=file.filename,
        filepath=dest_path,
        filetype=ext.lstrip("."),
        num_chunks=0,
        collection_name="",
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    try:
        ingest_result = rag_agent.ingest_document(dest_path, document.id, file.filename)
    except ValueError as exc:
        db.delete(document)
        db.commit()
        os.remove(dest_path)
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        logger.exception("Ingestion failed")
        raise HTTPException(status_code=500, detail=f"Failed to process document: {exc}")

    document.num_chunks = ingest_result["num_chunks"]
    document.collection_name = ingest_result["collection_name"]
    db.commit()
    db.refresh(document)

    db.add(AnalyticsEvent(
        user_id=current_user.id, event_type="upload", agent_name="rag",
        meta={"document_id": document.id, "filename": file.filename, "num_chunks": document.num_chunks},
    ))
    db.commit()

    logger.info(f"Document uploaded & ingested: {file.filename} ({document.num_chunks} chunks)")
    return document


@router.get("", response_model=list[DocumentOut])
def list_documents(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Document).filter(Document.user_id == current_user.id).order_by(Document.uploaded_at.desc()).all()


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    document = db.query(Document).filter(Document.id == document_id, Document.user_id == current_user.id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    from backend.vectorstore.chroma_store import VectorStore
    if document.collection_name:
        VectorStore(document.collection_name).delete_collection()

    if os.path.exists(document.filepath):
        os.remove(document.filepath)

    db.delete(document)
    db.commit()
    return None
