from __future__ import annotations

from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SQLITE_FALLBACK_URL = "sqlite:///./cardiopal.db"


class Base(DeclarativeBase):
    pass


def _build_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        return create_engine(
            url,
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10)


def create_configured_engine() -> tuple[Engine, str]:
    settings = get_settings()
    target_url = settings.DATABASE_URL

    if not target_url.startswith("sqlite"):
        try:
            candidate = _build_engine(target_url)
            with candidate.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Connected to primary database", extra={"extra_data": {"dialect": candidate.dialect.name}})
            return candidate, candidate.dialect.name
        except Exception as exc:
            if not settings.USE_SQLITE_FALLBACK:
                raise
            logger.warning(
                "Primary PostgreSQL unreachable; falling back to SQLite",
                extra={"extra_data": {"error": str(exc), "fallback": SQLITE_FALLBACK_URL}},
            )
            fallback_engine = _build_engine(SQLITE_FALLBACK_URL)
            return fallback_engine, "sqlite"

    engine = _build_engine(target_url)
    return engine, "sqlite"


engine, active_db_dialect = create_configured_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    import app.models.entities  # noqa: F401

    Base.metadata.create_all(bind=engine)
