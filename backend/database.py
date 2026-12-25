"""SQLAlchemy 2.0 database engine and session management (PostgreSQL-ready)."""

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend.config import DATABASE_URL


def _normalize_db_url(url: str) -> str:
    """Normalize postgres:// or postgresql:// URLs to use psycopg (v3) driver."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


SQLALCHEMY_DATABASE_URL = _normalize_db_url(DATABASE_URL)
connect_args = {"check_same_thread": False} if SQLALCHEMY_DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    """Base declarative class for ORM models."""


def ensure_borrower_columns() -> None:
    """Idempotently add is_watched, source, and currency columns to existing borrowers table."""
    insp = inspect(engine)
    if "borrowers" not in insp.get_table_names():
        return
    existing = {col["name"] for col in insp.get_columns("borrowers")}
    dialect = engine.dialect.name
    with engine.begin() as conn:
        if "is_watched" not in existing:
            default_false = "FALSE" if dialect == "postgresql" else "0"
            conn.execute(text(f"ALTER TABLE borrowers ADD COLUMN is_watched BOOLEAN NOT NULL DEFAULT {default_false}"))
        if "source" not in existing:
            conn.execute(text("ALTER TABLE borrowers ADD COLUMN source VARCHAR(32) NOT NULL DEFAULT 'uci'"))
        if "currency" not in existing:
            conn.execute(text("ALTER TABLE borrowers ADD COLUMN currency VARCHAR(16) NOT NULL DEFAULT 'TWD'"))


def get_db():
    """FastAPI dependency yielding a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
