"""
Shared SQLAlchemy database utilities for Flask, FastAPI, and the ingestion worker.
Reuses the single ORM metadata from `app.db` so there are no duplicate models.
"""
import logging
from contextlib import contextmanager
from typing import Iterable, Mapping, Any

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError

from config import get_database_uri, get_engine_options

logger = logging.getLogger(__name__)

_standalone_engine = None
_SessionFactory = None


def get_standalone_engine(database_uri: str | None = None):
    """Create or return a shared SQLAlchemy Engine for FastAPI/worker processes."""
    global _standalone_engine, _SessionFactory
    uri = database_uri or get_database_uri()
    if database_uri is not None:
        return create_engine(uri, future=True, **get_engine_options(uri))
    if _standalone_engine is None:
        _standalone_engine = create_engine(uri, future=True, **get_engine_options(uri))
        _SessionFactory = sessionmaker(bind=_standalone_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return _standalone_engine


@contextmanager
def get_db_session(database_uri: str | None = None) -> Iterable[Session]:
    """Transactional session context manager with explicit rollback and logging."""
    if database_uri is not None:
        engine = get_standalone_engine(database_uri)
        factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    else:
        get_standalone_engine()
        factory = _SessionFactory

    session: Session = factory()
    try:
        yield session
        session.commit()
    except SQLAlchemyError as exc:
        session.rollback()
        logger.error("Database transaction failed and was rolled back: %s", exc)
        raise
    finally:
        session.close()


def check_database_connection(session: Session) -> dict[str, Any]:
    """Run a lightweight SELECT 1 connectivity check."""
    try:
        session.execute(text('SELECT 1'))
        return {'connected': True, 'dialect': session.bind.dialect.name if session.bind else 'unknown'}
    except SQLAlchemyError as exc:
        logger.error("Database health check failed: %s", exc)
        return {'connected': False, 'error': str(exc)}


def upsert_rows(
    session: Session,
    model,
    rows: list[Mapping[str, Any]],
    conflict_columns: list[str],
    update_columns: list[str],
) -> int:
    """
    Idempotent upsert helper supporting both PostgreSQL and SQLite via ON CONFLICT DO UPDATE.
    Returns number of input rows processed.
    """
    if not rows:
        return 0

    dialect = session.bind.dialect.name if session.bind else 'sqlite'
    table = model.__table__

    if dialect == 'postgresql':
        from sqlalchemy.dialects.postgresql import insert as pg_insert
        stmt = pg_insert(table).values(list(rows))
        stmt = stmt.on_conflict_do_update(
            index_elements=conflict_columns,
            set_={col: getattr(stmt.excluded, col) for col in update_columns},
        )
    elif dialect == 'sqlite':
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert
        stmt = sqlite_insert(table).values(list(rows))
        stmt = stmt.on_conflict_do_update(
            index_elements=conflict_columns,
            set_={col: getattr(stmt.excluded, col) for col in update_columns},
        )
    else:
        raise NotImplementedError(f"Unsupported dialect for upsert_rows: {dialect}")

    session.execute(stmt)
    return len(rows)
