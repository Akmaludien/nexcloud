"""Metadata database layer (Phase 3).

SQLAlchemy models + versioned migrations + session factory, all on the
same SQLite file the stdlib ``app.database`` module created in Phase 0
(``meta`` table, baseline schema version 1). See ``migrations.py`` for
how the schema is upgraded without destroying existing data.
"""

from __future__ import annotations

from .migrations import CURRENT_SCHEMA_VERSION, migrate
from .models import (
    AuditLog,
    AvailabilityStatus,
    File,
    Folder,
    Job,
    MetadataFreshness,
    Provider,
    Session,
    Setting,
    Transfer,
)
from .session import get_engine, get_session

__all__ = [
    "CURRENT_SCHEMA_VERSION",
    "AuditLog",
    "AvailabilityStatus",
    "File",
    "Folder",
    "Job",
    "MetadataFreshness",
    "Provider",
    "Session",
    "Setting",
    "Transfer",
    "get_engine",
    "get_session",
    "migrate",
]
