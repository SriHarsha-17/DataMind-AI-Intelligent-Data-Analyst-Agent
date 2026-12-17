from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from app.config import get_settings

Base = declarative_base()

_app_engine: Engine | None = None
_readonly_engine: Engine | None = None
_SessionLocal: sessionmaker | None = None


def get_app_engine() -> Engine:
    """Return SQLAlchemy engine for trusted application & ingestion operations."""
    global _app_engine, _SessionLocal
    if _app_engine is None:
        settings = get_settings()
        _app_engine = create_engine(
            settings.app_database_url,
            pool_pre_ping=True,
            pool_recycle=1800,
            connect_args={"connect_timeout": 10},
        )
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_app_engine)
    return _app_engine


def get_readonly_engine() -> Engine:
    """Return SQLAlchemy engine using dedicated read-only analytical credentials."""
    global _readonly_engine
    if _readonly_engine is None:
        settings = get_settings()
        _readonly_engine = create_engine(
            settings.readonly_database_url,
            pool_pre_ping=True,
            pool_recycle=1800,
            connect_args={
                "connect_timeout": 10,
                "read_timeout": settings.SQL_QUERY_TIMEOUT_SECONDS,
            },
        )
    return _readonly_engine


def get_session_factory() -> sessionmaker:
    global _SessionLocal
    if _SessionLocal is None:
        get_app_engine()
    assert _SessionLocal is not None
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides a transactional MySQL session."""
    factory = get_session_factory()
    db = factory()
    try:
        yield db
    finally:
        db.close()


def init_db_tables() -> None:
    """Ensure metadata tables exist (safe idempotent check)."""
    engine = get_app_engine()
    Base.metadata.create_all(bind=engine)


def check_mysql_connection() -> dict:
    """Check connectivity for both app and read-only MySQL accounts without exposing secrets."""
    settings = get_settings()
    app_ok = False
    readonly_ok = False
    version = None
    app_error = None
    readonly_error = None

    try:
        engine = get_app_engine()
        with engine.connect() as conn:
            row = conn.execute(text("SELECT VERSION()")).fetchone()
            version = row[0] if row else None
            app_ok = True
    except Exception as exc:
        app_error = str(exc)

    try:
        ro_engine = get_readonly_engine()
        with ro_engine.connect() as conn:
            conn.execute(text("SELECT 1")).fetchone()
            readonly_ok = True
    except Exception as exc:
        readonly_error = str(exc)

    return {
        "connected": app_ok,
        "readonly_connected": readonly_ok,
        "host": settings.MYSQL_HOST,
        "port": settings.MYSQL_PORT,
        "database": settings.MYSQL_DATABASE,
        "app_user": settings.MYSQL_USER,
        "readonly_user": settings.MYSQL_READONLY_USER,
        "version": version,
        "error": app_error,
        "readonly_error": readonly_error,
    }
