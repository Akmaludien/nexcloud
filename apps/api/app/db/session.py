"""SQLAlchemy engine + session factory (Phase 3).

One cached engine per database path. SQLite file database, same file
the stdlib ``app.database`` module uses (``NEXCLOUD_DB_PATH`` or the
default ``apps/api/data/nexcloud.db``).

``check_same_thread=False`` is required because FastAPI runs sync
endpoints in a threadpool while the TestClient drives requests from
the main thread — without it, sessions created in one thread cannot
be used in another. The app is single-user and local-only, so this
does not weaken any real concurrency guarantee.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..config import get_db_path

_engines: dict[str, Engine] = {}


def get_engine(db_path: Path | None = None) -> Engine:
    path = db_path or get_db_path()
    key = str(path)
    engine = _engines.get(key)
    if engine is None:
        engine = create_engine(
            f"sqlite:///{path}",
            connect_args={"check_same_thread": False},
        )
        _engines[key] = engine
    return engine


def get_session(db_path: Path | None = None) -> Session:
    """A new ORM session bound to the app database. Caller closes it
    (or use :func:`session_scope`)."""
    return sessionmaker(bind=get_engine(db_path))()


@contextmanager
def session_scope(db_path: Path | None = None) -> Iterator[Session]:
    """Session that commits on success and rolls back on error."""
    session = get_session(db_path)
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()
