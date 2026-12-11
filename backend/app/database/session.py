"""SQLAlchemy engine and session factory supporting PostgreSQL and SQLite fallback."""

from collections.abc import Generator
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

if settings.DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables if they do not exist and ensure additive columns exist."""
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    insp = inspect(engine)
    if "users" in insp.get_table_names():
        cols = {c["name"] for c in insp.get_columns("users")}
        with engine.begin() as conn:
            if "demo_onboarding_status" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN demo_onboarding_status VARCHAR(32) DEFAULT 'not_started'"))
            if "demo_onboarding_step" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN demo_onboarding_step INTEGER DEFAULT 0"))
