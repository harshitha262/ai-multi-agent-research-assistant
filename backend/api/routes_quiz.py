"""
Quiz routes.

Generates MCQs from an uploaded document (via the Quiz agent), persists
them, accepts submitted answers, scores them, and stores the attempt for
the Analytics page.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.database.models import User, Document, Quiz, QuizQuestion, QuizAttempt, AnalyticsEvent
from backend.schemas.pydantic_schemas import (
    QuizGenerateRequest, QuizOut, QuizSubmitRequest, QuizResultOut, QuizQuestionOut,
)
from backend.api.deps import get_current_user
from backend.agents.quiz_agent import quiz_agent
from backend.services.document_loader import load_text_from_file
from backend.core.logging_config import logger

router = APIRouter(prefix="/api/quiz", tags=["Quiz"])


@router.post("/generate", response_model=QuizOut, status_code=201)
def generate_quiz(payload: QuizGenerateRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    document = db.query(Document).filter(
        Document.id == payload.document_id, Document.user_id == current_user.id
    ).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        context_text = load_text_from_file(document.filepath)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    result = quiz_agent.run(context_text=context_text, num_questions=payload.num_questions)
    questions_data = result["questions"]
    if not questions_data:
        raise HTTPException(status_code=422, detail="Could not generate questions from this document (too little text?).")

    quiz = Quiz(
        user_id=current_user.id,
        document_id=document.id,
        title=payload.title or f"Quiz: {document.filename}",
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)

    for q in questions_data:
        db.add(QuizQuestion(
            quiz_id=quiz.id,
            question_text=q["question_text"],
            options=q["options"],
            correct_option=q["correct_option"],
            explanation=q.get("explanation", ""),
        ))
    db.commit()
    db.refresh(quiz)

    db.add(AnalyticsEvent(user_id=current_user.id, event_type="quiz_generate", agent_name="quiz",
                           meta={"quiz_id": quiz.id, "document_id": document.id, "num_questions": len(questions_data)}))
    db.commit()

    logger.info(f"Quiz generated: '{quiz.title}' ({len(questions_data)} questions)")
    return quiz


@router.get("", response_model=list[QuizOut])
def list_quizzes(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Quiz).filter(Quiz.user_id == current_user.id).order_by(Quiz.created_at.desc()).all()


@router.get("/{quiz_id}", response_model=QuizOut)
def get_quiz(quiz_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.user_id == current_user.id).first()
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return quiz


@router.post("/submit", response_model=QuizResultOut)
def submit_quiz(payload: QuizSubmitRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    quiz = db.query(Quiz).filter(Quiz.id == payload.quiz_id, Quiz.user_id == current_user.id).first()
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")

    questions = [
        {"id": q.id, "question_text": q.question_text, "correct_option": q.correct_option}
        for q in quiz.questions
    ]
    result = quiz_agent.evaluate(questions, payload.answers)

    attempt = QuizAttempt(
        quiz_id=quiz.id,
        user_id=current_user.id,
        answers={str(k): v for k, v in payload.answers.items()},
        score=result["score"],
        total_questions=result["total_questions"],
        correct_count=result["correct_count"],
    )
    db.add(attempt)
    db.add(AnalyticsEvent(user_id=current_user.id, event_type="quiz_submit", agent_name="quiz",
                           meta={"quiz_id": quiz.id, "score": result["score"]}))
    db.commit()

    return QuizResultOut(
        quiz_id=quiz.id,
        score=result["score"],
        correct_count=result["correct_count"],
        total_questions=result["total_questions"],
        breakdown=result["breakdown"],
    )
