"""Metadata indexing: full + incremental scan, freshness, search
(Phase 3, PRD v1.1.0 §7, Handover Part 6 + Part 14 Phase 3).

What this module does — and does NOT do:

- Walks a provider through the Phase 1 ``StorageAdapter`` contract
  (today: LocalAdapter only) and reconciles what it sees against the
  SQLite index. No cloud adapters exist yet (Phase 2); the Rclone
  skeleton is never scanned.
- File identity is the NexCloud UUID (``files.id``), stable per
  (provider, provider_object_id). For the local adapter the provider
  object id IS the relative path — so a local rename looks like
  delete + create (old row marked Missing, new row created). That is
  documented, not hidden: the local filesystem has no stable object
  id to map to.
- Checksums (SHA-256, streamed through ``adapter.download``) are
  computed for new files and for files whose size or mtime changed.
  Unchanged files keep their stored checksum — re-hashing a whole
  1 TB HDD on every scan would be wasteful. A full scan (``full=True``)
  re-hashes everything, so integrity can still be re-verified on
  demand.
- Freshness and availability are SEPARATE (PRD §7.2). A row is FRESH
  only when verified in the latest successful scan; a STALE row is
  never evidence that a file still exists. Rows for files absent
  from a completed scan are marked MISSING — never deleted silently.
- Search is filename-only (``LIKE`` on ``files.name``), across all
  indexed providers. No content or semantic search (out of MVP).

Deletion detection needs a full listing: the adapter's ``since``
filter cannot distinguish "unchanged" from "deleted", so the
reconcile walk always lists the whole tree. The walk itself is
cheap (names + stat); the expensive part (hashing) is skipped for
unchanged files. True delta-only scanning is a deferred
optimisation, not a correctness gap.
"""

from __future__ import annotations

import hashlib
import json
import mimetypes
import posixpath

# Cross-platform MIME mappings (Windows registry lacks .md by default).
mimetypes.add_type("text/markdown", ".md")
mimetypes.add_type("text/markdown", ".markdown")
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterator

from sqlalchemy.orm import Session

from .db.models import (
    AuditLog,
    AvailabilityStatus,
    File,
    Folder,
    MetadataFreshness,
    Provider,
    new_uuid,
)
from .storage.base import FileEntry, ProviderStatus, StorageAdapter
from .storage.errors import ProviderError


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_chunks(chunks: Iterator[bytes]) -> str:
    """SHA-256 over an adapter download stream (1 MiB chunks)."""
    digest = hashlib.sha256()
    for chunk in chunks:
        digest.update(chunk)
    return digest.hexdigest()


@dataclass
class ScanReport:
    provider_id: str
    status: str  # "completed" | "skipped_offline" | "failed"
    started_at: str
    ended_at: str
    files_seen: int = 0
    files_new: int = 0
    files_updated: int = 0
    files_unchanged: int = 0
    files_missing: int = 0
    folders_seen: int = 0
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "status": self.status,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "files_seen": self.files_seen,
            "files_new": self.files_new,
            "files_updated": self.files_updated,
            "files_unchanged": self.files_unchanged,
            "files_missing": self.files_missing,
            "folders_seen": self.folders_seen,
            "errors": self.errors,
        }


def _upsert_provider(
    session: Session, adapter: StorageAdapter, now: str
) -> Provider:
    """Create the provider row on first sight, refresh its live
    status on every scan. Never overwrites ``priority`` (owner-set)
    or ``remote_name`` once recorded."""
    provider = session.get(Provider, adapter.provider_id)
    if provider is None:
        provider = Provider(
            id=adapter.provider_id,
            name=adapter.name,
            type=adapter.provider_type,
            remote_name=None,
            status="unknown",
            enabled=True,
            priority=0,
            created_at=now,
            updated_at=now,
        )
        session.add(provider)
    provider.name = adapter.name
    provider.type = adapter.provider_type
    provider.updated_at = now
    return provider


def _audit(session: Session, now: str, report: ScanReport) -> None:
    session.add(
        AuditLog(
            id=new_uuid(),
            action="scan",
            resource_type="provider",
            resource_id=report.provider_id,
            details=json.dumps(
                {
                    "status": report.status,
                    "files_seen": report.files_seen,
                    "files_new": report.files_new,
                    "files_updated": report.files_updated,
                    "files_unchanged": report.files_unchanged,
                    "files_missing": report.files_missing,
                    "folders_seen": report.folders_seen,
                    "errors": len(report.errors),
                }
            ),
            created_at=now,
        )
    )


def mark_provider_offline(
    session: Session, provider_id: str, status: str, now: str | None = None
) -> int:
    """Offline metadata cache (PRD §2.3, §8): when a provider cannot
    be reached, its indexed rows stay visible but are marked OFFLINE
    (availability) + STALE (freshness) — cached metadata, not live
    data. Rows already MISSING are left alone (they were absent at
    the last successful scan). Returns how many file rows were
    marked."""
    now = now or _now_iso()
    provider = session.get(Provider, provider_id)
    if provider is not None:
        provider.status = status
        provider.updated_at = now
    rows = (
        session.query(File)
        .filter(File.provider_id == provider_id)
        .filter(
            File.availability_status
            != AvailabilityStatus.MISSING.value
        )
        .all()
    )
    for row in rows:
        row.availability_status = AvailabilityStatus.OFFLINE.value
        row.metadata_freshness = MetadataFreshness.STALE.value
    return len(rows)


def _checksum_via_adapter(adapter: StorageAdapter, entry: FileEntry) -> str | None:
    """Stream-hash a file through the adapter. Returns None (and
    lets the caller record UNVERIFIED) when the content cannot be
    read — e.g. a symlink whose target is outside the root."""
    return _hash_chunks(adapter.download(entry.rel_path))


def scan_provider(
    adapter: StorageAdapter, session: Session, *, full: bool = False
) -> ScanReport:
    """Reconcile one provider's index against the live tree.

    ``full=False`` (incremental): entries whose size+mtime match the
    index are left untouched apart from freshness/availability; only
    new or changed files are (re-)hashed. ``full=True``: every indexed
    row is first marked STALE/UNVERIFIED, then re-verified by the
    walk, and every file is re-hashed — so anything the walk cannot
    see (e.g. a permission error mid-walk) ends UNVERIFIED instead of
    silently staying FRESH.
    """
    started = _now_iso()
    report = ScanReport(
        provider_id=adapter.provider_id,
        status="completed",
        started_at=started,
        ended_at=started,
    )
    now = started

    try:
        health = adapter.health_check()
    except Exception as exc:  # noqa: BLE001 — health must not fail a scan
        health_status = ProviderStatus.UNKNOWN
        report.errors.append(f"health check raised: {exc}")
    else:
        health_status = health.status

    provider = _upsert_provider(session, adapter, now)
    provider.status = health_status.value
    provider.last_health_check = now
    if health_status == ProviderStatus.ONLINE:
        provider.last_seen_online = now
        try:
            usage = adapter.disk_usage()
            provider.total_bytes = usage.total_bytes
            provider.used_bytes = usage.used_bytes
            provider.free_bytes = usage.free_bytes
            provider.quota_status = (
                "full" if usage.free_bytes == 0 else "ok"
            )
        except ProviderError as exc:
            provider.quota_status = None
            report.errors.append(f"disk usage failed: {exc}")

    if health_status != ProviderStatus.ONLINE:
        # Offline metadata cache: keep rows visible, mark them
        # OFFLINE + STALE. Nothing is scanned, nothing is deleted.
        marked = mark_provider_offline(
            session, adapter.provider_id, health_status.value, now
        )
        report.status = "skipped_offline"
        report.errors.append(
            f"provider {adapter.provider_id} is {health_status.value} — "
            f"kept {marked} indexed rows as cached (offline/stale)"
        )
        session.add(
            AuditLog(
                id=new_uuid(),
                action="scan_skipped",
                resource_type="provider",
                resource_id=adapter.provider_id,
                details=json.dumps(
                    {"reason": health_status.value, "rows_kept": marked}
                ),
                created_at=now,
            )
        )
        session.commit()
        report.ended_at = _now_iso()
        return report

    if full:
        # Pre-mark everything: the walk must re-verify each row, or
        # it stays UNVERIFIED (never silently FRESH).
        for row in (
            session.query(File)
            .filter(File.provider_id == adapter.provider_id)
            .all()
        ):
            row.metadata_freshness = MetadataFreshness.STALE.value
            row.availability_status = AvailabilityStatus.UNVERIFIED.value

    try:
        entries = adapter.scan("")
    except ProviderError as exc:
        report.status = "failed"
        report.errors.append(f"scan failed: {exc}")
        session.commit()
        report.ended_at = _now_iso()
        return report

    folders = [e for e in entries if e.is_dir]
    files = [e for e in entries if not e.is_dir]
    report.folders_seen = len(folders)
    report.files_seen = len(files)

    # --- folders first, shallowest first, so parents exist --------
    folders.sort(key=lambda e: e.rel_path.count("/"))
    folder_ids: dict[str, str] = {}
    for entry in folders:
        existing = (
            session.query(Folder)
            .filter(Folder.provider_id == adapter.provider_id)
            .filter(Folder.path == entry.rel_path)
            .first()
        )
        parent_path = posixpath.dirname(entry.rel_path)
        parent_id = folder_ids.get(parent_path) if parent_path else None
        if existing is None:
            row = Folder(
                id=new_uuid(),
                provider_id=adapter.provider_id,
                provider_folder_id=entry.rel_path,
                name=entry.name,
                parent_id=parent_id,
                path=entry.rel_path,
            )
            session.add(row)
            folder_ids[entry.rel_path] = row.id
        else:
            existing.parent_id = parent_id
            existing.name = entry.name
            folder_ids[entry.rel_path] = existing.id

    # --- files -------------------------------------------------------
    seen_object_ids: set[str] = set()
    for entry in files:
        seen_object_ids.add(entry.rel_path)
        existing = (
            session.query(File)
            .filter(File.provider_id == adapter.provider_id)
            .filter(File.provider_object_id == entry.rel_path)
            .first()
        )
        parent_path = posixpath.dirname(entry.rel_path)
        parent_id = folder_ids.get(parent_path) if parent_path else None
        mime_type, _ = mimetypes.guess_type(entry.name)
        if existing is None:
            checksum: str | None = None
            availability = AvailabilityStatus.AVAILABLE.value
            try:
                checksum = _checksum_via_adapter(adapter, entry)
            except (ProviderError, OSError) as exc:
                # Content unreadable (e.g. symlink escaping the root):
                # metadata is verified, content is not.
                availability = AvailabilityStatus.UNVERIFIED.value
                report.errors.append(
                    f"could not hash {entry.rel_path}: {exc}"
                )
            row = File(
                id=new_uuid(),
                provider_id=adapter.provider_id,
                provider_object_id=entry.rel_path,
                parent_id=parent_id,
                name=entry.name,
                path=entry.rel_path,
                mime_type=mime_type,
                size_bytes=entry.size_bytes,
                checksum=checksum,
                modified_at=entry.modified_at,
                indexed_at=now,
                metadata_freshness=MetadataFreshness.FRESH.value,
                availability_status=availability,
                is_starred=False,
                deleted_at=None,
            )
            session.add(row)
            report.files_new += 1
            continue

        changed = (
            existing.size_bytes != entry.size_bytes
            or existing.modified_at != entry.modified_at
            or existing.path != entry.rel_path
            or existing.name != entry.name
        )
        needs_rehash = changed or full
        if needs_rehash:
            try:
                existing.checksum = _checksum_via_adapter(adapter, entry)
                existing.availability_status = (
                    AvailabilityStatus.AVAILABLE.value
                )
            except (ProviderError, OSError) as exc:
                existing.checksum = None
                existing.availability_status = (
                    AvailabilityStatus.UNVERIFIED.value
                )
                report.errors.append(
                    f"could not hash {entry.rel_path}: {exc}"
                )
        else:
            existing.availability_status = AvailabilityStatus.AVAILABLE.value
        existing.parent_id = parent_id
        existing.name = entry.name
        existing.path = entry.rel_path
        existing.mime_type = mime_type
        existing.size_bytes = entry.size_bytes
        existing.modified_at = entry.modified_at
        existing.indexed_at = now
        existing.metadata_freshness = MetadataFreshness.FRESH.value
        existing.deleted_at = None
        if changed:
            report.files_updated += 1
        else:
            # Unchanged — even in a full scan, where the file was
            # re-hashed for verification. Re-verified is not updated.
            report.files_unchanged += 1

    # --- files absent from the walk: MISSING, never deleted --------
    for row in (
        session.query(File)
        .filter(File.provider_id == adapter.provider_id)
        .all()
    ):
        if row.provider_object_id not in seen_object_ids:
            if row.availability_status != AvailabilityStatus.MISSING.value:
                row.availability_status = AvailabilityStatus.MISSING.value
                row.metadata_freshness = MetadataFreshness.STALE.value
                report.files_missing += 1

    provider.last_successful_scan = now
    provider.updated_at = now
    _audit(session, now, report)
    session.commit()
    report.ended_at = _now_iso()
    return report


def _escape_like(value: str) -> str:
    return (
        value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )


def search_files(
    session: Session,
    query: str,
    *,
    provider_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[File]:
    """Filename search across the index (case-insensitive for ASCII
    under SQLite LIKE). Never drops the provider identity of a hit:
    every result carries its ``provider_id`` and ``provider_object_id``.
    An empty/blank query returns no rows (callers must reject it
    before reaching here for the HTTP API — see routes/search.py)."""
    cleaned = query.strip()
    if not cleaned:
        return []
    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    pattern = f"%{_escape_like(cleaned)}%"
    stmt = (
        session.query(File)
        .filter(File.name.like(pattern, escape="\\"))
        .filter(File.deleted_at.is_(None))
    )
    if provider_id is not None:
        stmt = stmt.filter(File.provider_id == provider_id)
    return list(
        stmt.order_by(File.name.asc(), File.path.asc())
        .limit(limit)
        .offset(offset)
        .all()
    )
