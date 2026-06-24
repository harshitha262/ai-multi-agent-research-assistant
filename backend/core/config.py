"""
Application configuration.

Centralizes all environment-driven settings using pydantic-settings so the
rest of the codebase imports a single, typed `settings` object instead of
calling os.environ everywhere. This is the standard "12-factor app" pattern
and keeps Docker/CI configuration trivial (just set env vars / a .env file).
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ---- Application ----
    APP_NAME: str = "AI Multi-Agent Research & Coding Assistant"
    ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "dev-secret-change-me"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    ALGORITHM: str = "HS256"

    # ---- Database ----
    DATABASE_URL: str = "sqlite:///./ai_assistant.db"

    # ---- LLM ----
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"
    EMBEDDING_MODEL: str = "text-embedding-3-small"

    # ---- Vector store ----
    CHROMA_PERSIST_DIR: str = "./vectorstore_data"

    # ---- Storage ----
    UPLOAD_DIR: str = "./uploads"
    REPORTS_DIR: str = "./reports"

    # ---- CORS ----
    CORS_ORIGINS: str = "*"

    # ---- Rate limiting ----
    RATE_LIMIT_ENABLED: bool = True

    # ---- Frontend ----
    BACKEND_URL: str = "http://localhost:8000"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def llm_configured(self) -> bool:
        """True when a real OpenAI-compatible API key is present.

        When False, the LLM client automatically falls back to a
        deterministic offline mode so the whole application remains
        fully runnable (auth, RAG plumbing, quiz flow, reports, etc.)
        even without any API credentials configured -- useful for demos,
        grading, and CI.
        """
        return bool(self.OPENAI_API_KEY.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
