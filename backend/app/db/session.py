import os
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


def _get_database_url():
    """Get the current DATABASE_URL from environment, with a default fallback."""
    return os.getenv(
        "DATABASE_URL", "postgresql://telemed_user:b4e8991c53e21f145e64890c9605733b@localhost:5432/telemed_db"
    )


@lru_cache()
def _get_engine():
    """Create and cache the SQLAlchemy engine."""
    url = _get_database_url()
    return create_engine(url)


# Expose engine for backwards compatibility with main.py
engine = _get_engine()


def get_session_factory():
    """Get or create the session factory for the current DATABASE_URL."""
    eng = _get_engine()
    return sessionmaker(autocommit=False, autoflush=False, bind=eng)


SessionLocal = get_session_factory()


def get_db():
    """Yield a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
