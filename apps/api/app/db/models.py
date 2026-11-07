"""SQLAlchemy metadata models (Phase 3).

Tables and columns follow PRD v1.1.0 §7.1 and Handover Part 6.2 exactly
— no extra columns, no missing ones. Two deliberate conventions:

- Timestamps are ISO 8601 UTC strings (``TEXT``), matching the rest of
  the codebase (``meta.updated_at``, ``FileEntry.modified_at``). ISO
  strings sort lexicographically in chronological order, so ordering
  by a timestamp column stays correct.
- JSON payloads (``jobs.payload``, ``audit_logs.details``) are stored
  as JSON text; helpers in the indexer encode/decode them.
- ``providers.id`` is the registry slug (e.g. ``"local-hdd"``), NOT a
  UUID: one stable identity is used everywhere (registry, API,
  database). Only files/folders/transfers/jobs/audit-logs/sessions
  get generated UUIDs. ``providers.remote_name`` holds the Rclone
  remote name (``None`` for the local provider, which has no remote).

Freshness vs availability (PRD §7.2) are SEPARATE concepts, stored in
separate columns — a stale row is never evidence that a file exists:

- ``metadata_freshness``: ``fresh`` (verified in the latest successful
  scan), ``stale`` (provider offline since last scan / not verified in
  the latest full scan), ``unknown`` (never scanned).
- ``availability_status``: ``available`` (seen in latest scan, provider
  online), ``offline`` (provider offline — cached metadata only),
  ``unverified`` (exists but content could not be verified, e.g. a
  symlink whose target is unreadable), ``missing`` (absent from a
  completed scan — row kept, never deleted silently),
  ``pending`` (a transfer is in progress — Phase 4, unused in Phase 3).
"""

from __future__ import annotations

import enum
import uuid

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def new_uuid() -> str:
    return str(uuid.uuid4())


class MetadataFreshness(str, enum.Enum):
    FRESH = "fresh"
    STALE = "stale"
    UNKNOWN = "unknown"


class AvailabilityStatus(str, enum.Enum):
    AVAILABLE = "available"
    OFFLINE = "offline"
    UNVERIFIED = "unverified"
    MISSING = "missing"
    PENDING = "pending"


class Provider(Base):
    __tablename__ = "providers"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    type: Mapped[str] = mapped_column(String, nullable=False)
    remote_name: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(
        # Provider health status (PRD §7.1): online / offline /
        # degraded / auth_required / unknown. "unknown" is the
        # pre-first-check default — AvailabilityStatus (file-level)
        # has no UNKNOWN member, so the literal is used here.
        String,
        nullable=False,
        default="unknown",
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_health_check: Mapped[str | None] = mapped_column(String, nullable=True)
    last_seen_online: Mapped[str | None] = mapped_column(String, nullable=True)
    last_successful_scan: Mapped[str | None] = mapped_column(String, nullable=True)
    total_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    used_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    free_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quota_status: Mapped[str | None] = mapped_column(String, nullable=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "remote_name": self.remote_name,
            "status": self.status,
            "enabled": self.enabled,
            "last_health_check": self.last_health_check,
            "last_seen_online": self.last_seen_online,
            "last_successful_scan": self.last_successful_scan,
            "total_bytes": self.total_bytes,
            "used_bytes": self.used_bytes,
            "free_bytes": self.free_bytes,
            "quota_status": self.quota_status,
            "priority": self.priority,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class Folder(Base):
    __tablename__ = "folders"
    __table_args__ = (
        UniqueConstraint(
            "provider_id", "path", name="uq_folders_provider_path"
        ),
        Index("ix_folders_provider", "provider_id"),
    )

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=new_uuid
    )
    provider_id: Mapped[str] = mapped_column(
        String, ForeignKey("providers.id"), nullable=False
    )
    provider_folder_id: Mapped[str | None] = mapped_column(String, nullable=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    parent_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("folders.id"), nullable=True
    )
    path: Mapped[str] = mapped_column(String, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "provider_id": self.provider_id,
            "provider_folder_id": self.provider_folder_id,
            "name": self.name,
            "parent_id": self.parent_id,
            "path": self.path,
        }


class File(Base):
    __tablename__ = "files"
    __table_args__ = (
        UniqueConstraint(
            "provider_id",
            "provider_object_id",
            name="uq_files_provider_object",
        ),
        Index("ix_files_provider", "provider_id"),
        Index("ix_files_name", "name"),
    )

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=new_uuid
    )
    provider_id: Mapped[str] = mapped_column(
        String, ForeignKey("providers.id"), nullable=False
    )
    provider_object_id: Mapped[str] = mapped_column(String, nullable=False)
    parent_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("folders.id"), nullable=True
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    path: Mapped[str] = mapped_column(String, nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String, nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checksum: Mapped[str | None] = mapped_column(String, nullable=True)
    modified_at: Mapped[str] = mapped_column(String, nullable=False)
    indexed_at: Mapped[str] = mapped_column(String, nullable=False)
    metadata_freshness: Mapped[str] = mapped_column(
        String, nullable=False, default=MetadataFreshness.UNKNOWN.value
    )
    availability_status: Mapped[str] = mapped_column(
        String, nullable=False, default=AvailabilityStatus.UNVERIFIED.value
    )
    is_starred: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[str | None] = mapped_column(String, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "provider_id": self.provider_id,
            "provider_object_id": self.provider_object_id,
            "parent_id": self.parent_id,
            "name": self.name,
            "path": self.path,
            "mime_type": self.mime_type,
            "size_bytes": self.size_bytes,
            "checksum": self.checksum,
            "modified_at": self.modified_at,
            "indexed_at": self.indexed_at,
            "metadata_freshness": self.metadata_freshness,
            "availability_status": self.availability_status,
            "is_starred": self.is_starred,
            "deleted_at": self.deleted_at,
        }


class Transfer(Base):
    __tablename__ = "transfers"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=new_uuid
    )
    source_provider_id: Mapped[str] = mapped_column(
        String, ForeignKey("providers.id"), nullable=False
    )
    destination_provider_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("providers.id"), nullable=True
    )
    source_file_id: Mapped[str | None] = mapped_column(String, nullable=True)
    destination_file_id: Mapped[str | None] = mapped_column(String, nullable=True)
    transfer_type: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    bytes_transferred: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    total_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    verification_status: Mapped[str | None] = mapped_column(String, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String, nullable=True)
    # Phase 6 (schema v3): JSON text with everything a retry needs
    # to re-execute this transfer safely — e.g. rename: {"new_name"},
    # move/copy: {"destination_provider_id", "destination_path"},
    # delete: {} (source_file_id suffices), create_folder:
    # {"provider_id", "path"}. Upload/download transfers have no
    # payload: their bytes were never stored server-side, so they
    # cannot be retried by the backend (the client must re-issue
    # them; downloads resume via HTTP Range — see files_service).
    retry_payload: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source_provider_id": self.source_provider_id,
            "destination_provider_id": self.destination_provider_id,
            "source_file_id": self.source_file_id,
            "destination_file_id": self.destination_file_id,
            "transfer_type": self.transfer_type,
            "status": self.status,
            "bytes_transferred": self.bytes_transferred,
            "total_bytes": self.total_bytes,
            "verification_status": self.verification_status,
            "error_message": self.error_message,
            "retry_payload": self.retry_payload,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=new_uuid
    )
    job_type: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    payload: Mapped[str | None] = mapped_column(String, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[str | None] = mapped_column(String, nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=new_uuid
    )
    action: Mapped[str] = mapped_column(String, nullable=False)
    resource_type: Mapped[str] = mapped_column(String, nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String, nullable=True)
    details: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)


class Session(Base):
    """Single-user session record (Phase 8; table created in Phase 3,
    unused until authentication exists)."""

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=new_uuid
    )
    session_hash: Mapped[str] = mapped_column(String, nullable=False)
    expires_at: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
