"""Versioned, non-destructive schema migrations (Phase 3).

Why NOT Alembic (documented decision, permitted by the Phase 3 brief):

- The Handover lists SQLAlchemy + Alembic, and SQLAlchemy IS adopted
  here (``models.py``). Alembic itself is not: this is a single-user
  SQLite database whose schema changes once per phase, each change
  reviewed by the owner. Alembic would add Mako templates, an env.py,
  autogenerate config, and SQLite batch-mode quirks — failure modes
  disproportionate to one small, explicit DDL step per phase.
- What matters is what Alembic would have given us, and this module
  provides it in ~70 auditable lines: every schema version is a
  numbered, recorded step; upgrades are idempotent; the ``meta`` table
  is the version ledger; nothing is ever dropped or altered
  destructively. If schema churn grows (e.g. Phase 4+ adds columns to
  existing tables), Alembic can be adopted then and take over from the
  version recorded here.

Version history:

- v1 (Phase 0): ``meta`` table only (``schema_version = 1``), created
  by ``app.database.init_db``.
- v2 (Phase 3): all eight metadata tables from ``models.py``
  (providers, folders, files, transfers, jobs, audit_logs, settings,
  sessions). Created with ``Base.metadata.create_all`` — SQLAlchemy
  checks for each table first, so re-running is a no-op. Existing
  rows (including the ``meta`` row) are never touched.
- v3 (Phase 6): ``transfers.retry_payload`` (nullable TEXT) — the
  JSON a retry needs to re-execute a failed transfer. Added with
  ``ALTER TABLE ... ADD COLUMN`` guarded by a ``PRAGMA table_info``
  check, so re-running is a no-op. Existing rows keep
  ``retry_payload = NULL`` (uploads/downloads and pre-Phase 6
  transfers simply cannot be retried server-side — see
  ``app.transfer_recovery``). Nothing is dropped or altered.

``migrate()`` is idempotent and safe to call on every startup.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from ..config import get_db_path
from .models import Base
from .session import get_engine

CURRENT_SCHEMA_VERSION = 3
BASELINE_SCHEMA_VERSION = 1

_META_DDL = (
    "CREATE TABLE IF NOT EXISTS meta ("
    " key TEXT PRIMARY KEY,"
    " value TEXT NOT NULL,"
    " updated_at TEXT NOT NULL DEFAULT (datetime('now'))"
    ")"
)


def _read_version(conn) -> int:
    """Schema version recorded in ``meta``; baseline 1 when the table
    exists but no version row is recorded yet."""
    conn.execute(text(_META_DDL))
    row = conn.execute(
        text("SELECT value FROM meta WHERE key = 'schema_version'")
    ).fetchone()
    if row is None:
        return BASELINE_SCHEMA_VERSION
    return int(row[0])


def _write_version(conn, version: int) -> None:
    conn.execute(
        text(
            "INSERT INTO meta (key, value) VALUES ('schema_version', :v) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, "
            "updated_at = datetime('now')"
        ),
        {"v": str(version)},
    )


def migrate(db_path: Path | None = None, engine: Engine | None = None) -> int:
    """Upgrade the database to :data:`CURRENT_SCHEMA_VERSION`.

    Returns the schema version after migration. Non-destructive:
    tables are only created, never dropped or altered. Safe to call
    repeatedly and on a database that already has the current version.
    """
    engine = engine or get_engine(db_path or get_db_path())
    with engine.begin() as conn:
        current = _read_version(conn)
        if current < 2:
            # v2: full metadata model (Phase 3). create_all skips
            # tables that already exist, so this is idempotent.
            Base.metadata.create_all(bind=conn)
            _write_version(conn, 2)
            current = 2
        if current < 3:
            # v3: transfers.retry_payload (Phase 6). ADD COLUMN is
            # non-destructive; the PRAGMA guard makes it idempotent
            # (a v3 database created by create_all already has it).
            cols = [
                row[1]
                for row in conn.execute(
                    text("PRAGMA table_info(transfers)")
                ).fetchall()
            ]
            if "retry_payload" not in cols:
                conn.execute(
                    text(
                        "ALTER TABLE transfers "
                        "ADD COLUMN retry_payload TEXT"
                    )
                )
            _write_version(conn, 3)
            current = 3
        if current > CURRENT_SCHEMA_VERSION:
            raise RuntimeError(
                f"database schema version {current} is newer than this "
                f"build supports ({CURRENT_SCHEMA_VERSION}) — refusing "
                "to downgrade"
            )
    return current
