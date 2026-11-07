"""SQLite foundation (Phase 0).

Deliberately stdlib ``sqlite3`` only — no SQLAlchemy/Alembic yet. Phase 0
needs exactly one thing from the database: proof that it opens, is
writable, and reports its schema version. The full metadata model
(providers / files / folders / transfers / jobs / audit_logs / settings /
sessions, PRD v1.1.0 §7) is a Phase 3 deliverable; it will be introduced
with SQLAlchemy + Alembic migrations then, not now.

The only table created here is ``meta`` (key/value), which records the
schema version so later phases can detect and migrate it.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .config import get_db_path, get_schema_version

SCHEMA_VERSION = get_schema_version()


def init_db(path: Path | None = None) -> Path:
    """Create the DB file and the ``meta`` table if missing. Idempotent."""
    db_path = path or get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS meta ("
            " key TEXT PRIMARY KEY,"
            " value TEXT NOT NULL,"
            " updated_at TEXT NOT NULL DEFAULT (datetime('now'))"
            ")"
        )
        conn.execute(
            "INSERT OR IGNORE INTO meta (key, value) VALUES (?, ?)",
            ("schema_version", str(SCHEMA_VERSION)),
        )
        conn.commit()
    return db_path


def db_status(path: Path | None = None) -> dict:
    """Honest connectivity check: never report ok when the DB is unusable."""
    db_path = path or get_db_path()
    try:
        with sqlite3.connect(db_path, timeout=5) as conn:
            row = conn.execute(
                "SELECT value FROM meta WHERE key = 'schema_version'"
            ).fetchone()
            if row is None:
                return {
                    "connected": False,
                    "error": "meta table present but schema_version missing",
                }
            return {
                "connected": True,
                "schema_version": int(row[0]),
                "path": str(db_path),
            }
    except (sqlite3.Error, OSError, ValueError) as exc:
        return {"connected": False, "error": str(exc)}
