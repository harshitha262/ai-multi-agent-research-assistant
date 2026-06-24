"""
Database engine / session management (SQLAlchemy 2.0 style).

Works with SQLite out of the box (zero configuration) and transparently
supports PostgreSQL by changing DATABASE_URL in .env - no code changes
needed, which is the whole point of using an ORM here.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from backend.core.config import settings

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(settings.DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency that yields a DB session and guarantees cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables. Called once on application startup.

    For a production deployment you would typically replace this with
    Alembic migrations, but `create_all` is the standard lightweight
    approach for a self-contained project like this one.
    """
    from backend.database import models  # noqa: F401  (ensure models are registered)
    Base.metadata.create_all(bind=engine)
