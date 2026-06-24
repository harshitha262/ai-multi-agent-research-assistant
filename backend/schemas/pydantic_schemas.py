"""
Pydantic schemas (API request/response contracts).

Kept separate from the SQLAlchemy models (backend/database/models.py) so
the wire format of the API can evolve independently of the storage layer.
"""
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field


# ---------------------------------------------------------------- Auth ----
class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = ""


class UserLogin(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ------------------------------------------------------------- Chat ----
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[int] = None
    agent: str = "auto"          # "auto" | "general" | "research" | "rag" | "coding" | "debug" | "tool" | "planner"
    document_id: Optional[int] = None
    language: Optional[str] = None   # used by coding/debug agents


class ChatMessageOut(BaseModel):
    id: int
    role: str
    agent: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


class ChatResponse(BaseModel):
    session_id: int
    agent_used: str
    message: ChatMessageOut
    sources: list[str] = []


class ChatSessionOut(BaseModel):
    id: int
    title: str
    created_at: datetime

    class Config:
        from_attributes = True


# --------------------------------------------------------- Documents ----
class DocumentOut(BaseModel):
    id: int
    filename: str
    filetype: str
    num_chunks: int
    uploaded_at: datetime

    class Config:
        from_attributes = True


# -------------------------------------------------------------- Quiz ----
class QuizGenerateRequest(BaseModel):
    document_id: int
    num_questions: int = Field(default=5, ge=1, le=20)
    title: Optional[str] = None


class QuizQuestionOut(BaseModel):
    id: int
    question_text: str
    options: dict[str, str]

    class Config:
        from_attributes = True


class QuizOut(BaseModel):
    id: int
    title: str
    created_at: datetime
    questions: list[QuizQuestionOut]

    class Config:
        from_attributes = True


class QuizSubmitRequest(BaseModel):
    quiz_id: int
    answers: dict[int, str]   # question_id -> chosen option letter


class QuizResultOut(BaseModel):
    quiz_id: int
    score: float
    correct_count: int
    total_questions: int
    breakdown: list[dict[str, Any]]


# ------------------------------------------------------------ Reports ----
class ReportGenerateRequest(BaseModel):
    title: str
    session_id: Optional[int] = None
    topic: Optional[str] = None
    document_id: Optional[int] = None


class ReportOut(BaseModel):
    id: int
    title: str
    created_at: datetime
    filepath: str

    class Config:
        from_attributes = True


# ----------------------------------------------------------- Coding ----
class CodeGenerateRequest(BaseModel):
    prompt: str
    language: str = "python"


class CodeDebugRequest(BaseModel):
    code: str
    language: str = "python"
    error_message: Optional[str] = None


# --------------------------------------------------------- Dashboard ----
class DashboardSummary(BaseModel):
    total_documents: int
    total_chat_sessions: int
    total_messages: int
    total_quizzes: int
    total_reports: int
    average_quiz_score: float


class AgentUsageStat(BaseModel):
    agent_name: str
    count: int


class AnalyticsOut(BaseModel):
    agent_usage: list[AgentUsageStat]
    messages_per_day: list[dict[str, Any]]
    quiz_scores_over_time: list[dict[str, Any]]
    documents_per_type: list[dict[str, Any]]


# --------------------------------------------------------- API Keys ----
class APIKeyCreateRequest(BaseModel):
    name: str = "default"
    rate_limit_per_minute: int = 60


class APIKeyCreatedOut(BaseModel):
    """Returned ONLY at creation time -- the plaintext key is never
    retrievable again afterwards."""
    id: int
    name: str
    prefix: str
    api_key: str
    rate_limit_per_minute: int
    created_at: datetime


class APIKeyOut(BaseModel):
    id: int
    name: str
    prefix: str
    is_active: bool
    rate_limit_per_minute: int
    created_at: datetime
    last_used_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
