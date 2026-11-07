"""File operations service (Phase 4, PRD v1.1.0 §6, §12, Handover Part 8).

One service function = one adapter operation + one index update + one
transfer row + one audit row. Rules enforced here, not left to routes:

- Upload target is chosen by the Phase 5 routing engine
  (``app.routing``): ``provider_id=None`` means AUTOMATIC routing
  (best eligible provider), an explicit ``provider_id`` is a MANUAL
  override (validated, never silently replaced). Every decision is
  written to ``audit_logs`` by the engine before the upload starts.
- Copy/move are SAME-PROVIDER only. A cross-provider request is
  rejected with an explicit 400 (Phase 2 adapters do not exist yet).
  It is never faked by a download+upload round-trip — that would hide
  the missing verification chain.
- Verification before source deletion (Handover §8.2, PRD §6): a
  move/copy destination is verified (size + SHA-256 checksum) before
  the source is touched (move) or the operation is marked complete
  (copy). A same-provider move is an atomic rename at the adapter
  level, so verification runs right after it — and a failed
  verification rolls the rename back. A failed copy verification
  deletes the destination copy; the source is never touched.
- Identity: a new file at a path always gets a fresh UUID. A tombstone
  row (a deleted file) at the same provider object id is removed
  first — its history stays in ``audit_logs`` + ``transfers``.
  Rename/move keep the source UUID stable: that is the point of the
  NexCloud id (the Phase 3 scanner, which only sees paths, cannot do
  this — the API can, because it knows which UUID it moved).
- Every attempted mutation gets a transfer row (``transfers``) and an
  audit row (``audit_logs``). Requests rejected before any work starts
  (unknown provider, duplicate name, bad path, offline provider) are
  NOT transfers — they never started one.
- Transfer statuses are lowercase, following the PRD §9.5 states:
  ``pending`` / ``in_progress`` / ``verifying`` / ``completed`` /
  ``failed`` / ``cancelled`` / ``interrupted`` / ``paused``. Sync
  operations go ``in_progress`` -> ``completed``/``failed``.
- No encryption anywhere (deferred by owner decision, 6 Nov 2026).
  Nothing here may claim a file is encrypted.
"""

from __future__ import annotations

import hashlib
import json
import mimetypes
import posixpath
from datetime import datetime, timezone
from typing import BinaryIO, Iterator

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .db.models import (
    AuditLog,
    AvailabilityStatus,
    File,
    Folder,
    MetadataFreshness,
    Transfer,
    new_uuid,
)
from .routing import decide_upload_target
from .storage.base import FileEntry, ProviderStatus, StorageAdapter
from .storage.errors import (
    EntryAlreadyExistsError,
    EntryNotFoundError,
    InvalidPathError,
    PathOutsideRootError,
    ProviderError,
    RootMissingError,
    RootNotConfiguredError,
    UnsupportedOperationError,
)
from .storage.paths import validate_rel_path
from .storage.registry import ProviderRegistry


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _escape_like(value: str) -> str:
    # Mirrors indexer._escape_like: % _ and \ match literally in LIKE.
    return (
        value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )


def _sha256_via_adapter(adapter: StorageAdapter, rel_path: str) -> str:
    """SHA-256 of a provider file, streamed through the adapter —
    the file is never loaded fully into RAM."""
    digest = hashlib.sha256()
    for chunk in adapter.download(rel_path):
        digest.update(chunk)
    return digest.hexdigest()


# -- shared helpers --------------------------------------------------------


def _provider_http(exc: ProviderError) -> HTTPException:
    """Storage-layer error -> HTTP status. Never a 200 for a failure,
    never a bare 500 for a client error."""
    if isinstance(exc, EntryNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, EntryAlreadyExistsError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, (RootMissingError, RootNotConfiguredError)):
        return HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, (InvalidPathError, PathOutsideRootError)):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, UnsupportedOperationError):
        return HTTPException(status_code=501, detail=str(exc))
    return HTTPException(status_code=502, detail=str(exc))


def resolve_adapter(
    registry: ProviderRegistry, provider_id: str
) -> StorageAdapter:
    """Registry lookup that answers 404 instead of leaking KeyError."""
    try:
        return registry.get(provider_id)
    except KeyError:
        raise HTTPException(
            status_code=404, detail=f"unknown provider: {provider_id}"
        )


def _require_online(adapter: StorageAdapter) -> None:
    """A mutation needs a live provider. A read from the index does
    not — cached metadata stays visible while a provider is offline
    (PRD §8), but no operation may pretend to touch its files."""
    health = adapter.health_check()
    if health.status != ProviderStatus.ONLINE:
        raise HTTPException(
            status_code=503,
            detail=(
                f"provider {adapter.provider_id} is "
                f"{health.status.value}: {health.message}"
            ),
        )


def _require_capability(adapter: StorageAdapter, flag: str) -> None:
    if not getattr(adapter.capabilities, flag, False):
        raise HTTPException(
            status_code=501,
            detail=(
                f"provider {adapter.provider_id} does not support "
                f"{flag.removeprefix('supports_')}"
            ),
        )


def _get_live_file(session: Session, file_id: str) -> File:
    """A file row by NexCloud UUID. Deleted (tombstoned) rows are
    gone as far as the API is concerned — 404, not a stale ghost."""
    row = session.get(File, file_id)
    if row is None or row.deleted_at is not None:
        raise HTTPException(status_code=404, detail=f"unknown file: {file_id}")
    return row


def _mark_missing(session: Session, row: File) -> None:
    """The index row exists but the bytes are gone from the provider.
    Mark it, never delete it silently (Phase 3 rule)."""
    row.availability_status = AvailabilityStatus.MISSING.value
    row.metadata_freshness = MetadataFreshness.STALE.value


def _ensure_folder_rows(
    session: Session, provider_id: str, dir_path: str
) -> str | None:
    """Create missing Folder rows for ``dir_path`` (deepest first
    order does not matter — parents are created top-down). Returns
    the leaf folder's UUID, or None for the root."""
    if not dir_path:
        return None
    parent_id: str | None = None
    current = ""
    for part in dir_path.split("/"):
        current = f"{current}/{part}" if current else part
        row = (
            session.query(Folder)
            .filter(Folder.provider_id == provider_id)
            .filter(Folder.path == current)
            .first()
        )
        if row is None:
            row = Folder(
                id=new_uuid(),
                provider_id=provider_id,
                provider_folder_id=current,
                name=part,
                parent_id=parent_id,
                path=current,
            )
            session.add(row)
            session.flush()
        parent_id = row.id
    return parent_id


def _remove_tombstone(
    session: Session, provider_id: str, object_id: str
) -> None:
    """Drop the tombstone row (deleted file) at a provider object id
    so a new file can take that path with a fresh UUID. The deletion
    history stays in audit_logs + transfers — the tombstone itself is
    not an audit trail."""
    row = (
        session.query(File)
        .filter(File.provider_id == provider_id)
        .filter(File.provider_object_id == object_id)
        .filter(File.deleted_at.is_not(None))
        .first()
    )
    if row is not None:
        session.delete(row)
        session.flush()


def _create_file_row(
    session: Session,
    adapter: StorageAdapter,
    entry: FileEntry,
    *,
    checksum: str | None,
    parent_id: str | None,
) -> File:
    now = _now_iso()
    mime_type, _ = mimetypes.guess_type(entry.name)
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
        availability_status=AvailabilityStatus.AVAILABLE.value,
        is_starred=False,
        deleted_at=None,
    )
    session.add(row)
    session.flush()
    return row


def _new_transfer(
    session: Session,
    *,
    source_provider_id: str,
    destination_provider_id: str | None,
    source_file_id: str | None,
    destination_file_id: str | None,
    transfer_type: str,
    total_bytes: int | None,
    retry_payload: dict | None = None,
) -> Transfer:
    """A transfer row, born ``in_progress``. ``retry_payload`` (Phase
    6) is the JSON a retry needs to re-execute this operation
    (destination path/name); uploads/downloads have none — their
    bytes were never stored server-side."""
    now = _now_iso()
    row = Transfer(
        id=new_uuid(),
        source_provider_id=source_provider_id,
        destination_provider_id=destination_provider_id,
        source_file_id=source_file_id,
        destination_file_id=destination_file_id,
        transfer_type=transfer_type,
        status="in_progress",
        bytes_transferred=0,
        total_bytes=total_bytes,
        verification_status=None,
        error_message=None,
        retry_payload=(
            json.dumps(retry_payload) if retry_payload is not None else None
        ),
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    session.flush()
    return row


def _fail_transfer(
    session: Session, transfer: Transfer, message: str
) -> None:
    transfer.status = "failed"
    transfer.error_message = message
    transfer.updated_at = _now_iso()
    session.commit()


def _audit(
    session: Session,
    action: str,
    resource_type: str,
    resource_id: str | None,
    details: dict,
) -> None:
    session.add(
        AuditLog(
            id=new_uuid(),
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=json.dumps(details),
            created_at=_now_iso(),
        )
    )


def _validate_rel_path(path: str, *, what: str = "path") -> str:
    """A caller-supplied relative path, or a 400. The root itself
    (``""`` / ``"."``) is never a valid file/folder target here."""
    try:
        rel = validate_rel_path(path)
    except ProviderError as exc:
        raise _provider_http(exc)
    if rel == "":
        raise HTTPException(
            status_code=400, detail=f"{what} must name a file or folder, "
            "not the provider root"
        )
    return rel


# -- reads -----------------------------------------------------------------


def list_files(
    session: Session,
    *,
    provider_id: str | None = None,
    folder_id: str | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[File], list[Folder], int]:
    """Files in the index (deleted rows excluded), with the folders
    of the same listing alongside — a file browser needs both.
    ``folder_id`` selects one folder's direct children; without it
    the listing is flat across the (optionally filtered) provider(s).
    Returns (file rows, folder rows, total file count)."""
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    folder: Folder | None = None
    if folder_id is not None:
        folder = session.get(Folder, folder_id)
        if folder is None:
            raise HTTPException(
                status_code=404, detail=f"unknown folder: {folder_id}"
            )
        if provider_id is not None and folder.provider_id != provider_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"folder {folder_id} belongs to provider "
                    f"{folder.provider_id}, not {provider_id}"
                ),
            )

    stmt = session.query(File).filter(File.deleted_at.is_(None))
    if provider_id is not None:
        stmt = stmt.filter(File.provider_id == provider_id)
    if folder is not None:
        stmt = stmt.filter(File.parent_id == folder.id)
    if search and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        stmt = stmt.filter(File.name.like(pattern, escape="\\"))
    total = stmt.count()
    rows = list(
        stmt.order_by(File.name.asc(), File.path.asc())
        .limit(limit)
        .offset(offset)
        .all()
    )

    fstmt = session.query(Folder)
    if provider_id is not None:
        fstmt = fstmt.filter(Folder.provider_id == provider_id)
    if folder is not None:
        fstmt = fstmt.filter(Folder.parent_id == folder.id)
    else:
        fstmt = fstmt.filter(Folder.parent_id.is_(None))
    folders = list(fstmt.order_by(Folder.name.asc()).all())
    return rows, folders, total


def list_transfers(
    session: Session,
    *,
    status: str | None = None,
    transfer_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Transfer], int]:
    """Transfer history, newest first."""
    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    stmt = session.query(Transfer)
    if status is not None:
        stmt = stmt.filter(Transfer.status == status)
    if transfer_type is not None:
        stmt = stmt.filter(Transfer.transfer_type == transfer_type)
    total = stmt.count()
    rows = list(
        stmt.order_by(Transfer.created_at.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )
    return rows, total


# -- upload ----------------------------------------------------------------


def upload_file(
    session: Session,
    registry: ProviderRegistry,
    *,
    provider_id: str | None = None,
    rel_path: str,
    stream: BinaryIO,
    expected_checksum: str | None = None,
) -> File:
    """Store a stream at ``rel_path`` and index it. The destination
    provider comes from the Phase 5 routing engine: ``provider_id``
    None = automatic routing, an explicit id = manual override (the
    engine validates it — unknown/offline/disabled providers fail
    with an explicit error, never a silent fallback). The upload
    size is unknown for a stream, so the routing capacity check is
    free-space-only (see ``app.routing``). The destination must not
    already exist — a duplicate name is a 409, never a silent
    overwrite. The checksum is computed after the write (streaming,
    never fully in RAM); an expected checksum, when supplied, must
    match or the upload is removed again."""
    # Routing decides (and audits) the target first. The decision's
    # adapter is already verified online + upload-capable by the
    # engine, so no second health/capability check is needed here.
    decision = decide_upload_target(
        session,
        registry,
        size_bytes=None,
        preferred_provider_id=provider_id,
    )
    provider_id = decision.provider_id
    adapter = decision.adapter
    assert adapter is not None and provider_id is not None
    rel = _validate_rel_path(rel_path, what="upload path")

    # The disk is the source of truth for duplicates: a file may
    # exist on disk without an index row yet.
    try:
        adapter.stat(rel)
    except EntryNotFoundError:
        pass
    except ProviderError as exc:
        raise _provider_http(exc)
    else:
        raise HTTPException(
            status_code=409,
            detail=(
                f"an entry already exists at {rel!r} in provider "
                f"{provider_id} — refusing to overwrite"
            ),
        )

    transfer = _new_transfer(
        session,
        source_provider_id=provider_id,
        destination_provider_id=provider_id,
        source_file_id=None,
        destination_file_id=None,
        transfer_type="upload",
        total_bytes=None,
    )
    try:
        entry = adapter.upload(rel, stream)
        checksum = _sha256_via_adapter(adapter, rel)
        if (
            expected_checksum is not None
            and checksum != expected_checksum.strip().lower()
        ):
            try:
                adapter.delete(rel)
            except Exception:  # noqa: BLE001 — cleanup is best-effort
                pass
            raise HTTPException(
                status_code=422,
                detail=(
                    "checksum mismatch after upload: expected "
                    f"{expected_checksum}, got {checksum} — "
                    "uploaded file removed"
                ),
            )
        parent_id = _ensure_folder_rows(
            session, provider_id, posixpath.dirname(rel)
        )
        _remove_tombstone(session, provider_id, rel)
        row = _create_file_row(
            session, adapter, entry, checksum=checksum, parent_id=parent_id
        )
        transfer.destination_file_id = row.id
        transfer.bytes_transferred = entry.size_bytes
        transfer.total_bytes = entry.size_bytes
        transfer.status = "completed"
        transfer.verification_status = "verified"
        transfer.updated_at = _now_iso()
        _audit(
            session,
            "upload",
            "file",
            row.id,
            {
                "provider_id": provider_id,
                "path": rel,
                "size_bytes": entry.size_bytes,
                "checksum": checksum,
                "routing_mode": decision.mode,
                "routing_reason": decision.reason,
            },
        )
        session.commit()
        return row
    except HTTPException as exc:
        _fail_transfer(session, transfer, str(exc.detail))
        raise
    except ProviderError as exc:
        _fail_transfer(session, transfer, str(exc))
        raise _provider_http(exc)
    except OSError as exc:
        _fail_transfer(session, transfer, f"filesystem error: {exc}")
        raise HTTPException(
            status_code=502, detail=f"filesystem error: {exc}"
        )


# -- download --------------------------------------------------------------


def prepare_download(
    session: Session, registry: ProviderRegistry, file_id: str
) -> tuple[File, StorageAdapter, FileEntry]:
    """Validate a download: row exists, provider known + online,
    file still on disk. A row whose bytes are gone is marked MISSING
    and the download is a 404 — the index never claims a file it
    cannot serve."""
    row = _get_live_file(session, file_id)
    adapter = resolve_adapter(registry, row.provider_id)
    _require_online(adapter)
    _require_capability(adapter, "supports_download")
    try:
        entry = adapter.stat(row.path)
    except EntryNotFoundError:
        _mark_missing(session, row)
        session.commit()
        raise HTTPException(
            status_code=404,
            detail=(
                f"file {row.name!r} is indexed but no longer on "
                f"provider {row.provider_id} — marked missing"
            ),
        )
    except ProviderError as exc:
        raise _provider_http(exc)
    if entry.is_dir:
        raise HTTPException(
            status_code=400,
            detail=f"{row.name!r} is a folder, not a file",
        )
    return row, adapter, entry


def record_download(
    session: Session, row: File, *, bytes_served: int
) -> Transfer:
    """Transfer + audit row for a download about to be streamed.

    Phase 6: the row is born ``in_progress``, NOT completed — the
    bytes have not reached the client yet. The streaming wrapper in
    ``routes/files.py`` calls :func:`finalize_download` when the
    stream ends (completed) or is cut short (interrupted). A
    download recorded as completed here would lie about a client
    that disconnected mid-stream (the Phase 4 gap this fixes)."""
    transfer = _new_transfer(
        session,
        source_provider_id=row.provider_id,
        destination_provider_id=row.provider_id,
        source_file_id=row.id,
        destination_file_id=row.id,
        transfer_type="download",
        total_bytes=row.size_bytes,
    )
    transfer.bytes_transferred = 0
    transfer.total_bytes = bytes_served
    _audit(
        session,
        "download",
        "file",
        row.id,
        {
            "provider_id": row.provider_id,
            "path": row.path,
            "bytes_requested": bytes_served,
        },
    )
    session.commit()
    return transfer


def finalize_download(
    session: Session,
    transfer: Transfer,
    *,
    bytes_served: int,
    completed: bool,
    error: str | None = None,
) -> Transfer:
    """Close a download transfer after its stream ends. ``completed``
    is True only when every requested byte was yielded; anything
    less — client disconnect, read error — is ``interrupted`` with
    the bytes actually served, never ``completed``. Idempotent:
    calling it twice keeps the first outcome."""
    if transfer.status != "in_progress":
        return transfer
    transfer.bytes_transferred = bytes_served
    transfer.status = "completed" if completed else "interrupted"
    if not completed:
        transfer.error_message = error or (
            "download interrupted before all requested bytes were "
            "served — resume with an HTTP Range request"
        )
    else:
        transfer.verification_status = "verified"
    transfer.updated_at = _now_iso()
    _audit(
        session,
        "download_completed" if completed else "download_interrupted",
        "file",
        transfer.source_file_id,
        {
            "transfer_id": transfer.id,
            "bytes_served": bytes_served,
            "total_bytes": transfer.total_bytes,
            **({"error": transfer.error_message} if not completed else {}),
        },
    )
    session.commit()
    return transfer


def ranged_stream(
    adapter: StorageAdapter, rel_path: str, start: int, length: int
) -> Iterator[bytes]:
    """Yield ``length`` bytes starting at ``start`` from a provider
    stream. The adapter contract has no seek (Phase 1), so the prefix
    is consumed and dropped — cheap on local disk, and documented as
    a limitation for remote providers (Phase 6)."""
    remaining_skip = start
    remaining = length
    for chunk in adapter.download(rel_path):
        if remaining_skip > 0:
            if len(chunk) <= remaining_skip:
                remaining_skip -= len(chunk)
                continue
            chunk = chunk[remaining_skip:]
            remaining_skip = 0
        if len(chunk) > remaining:
            chunk = chunk[:remaining]
        remaining -= len(chunk)
        yield chunk
        if remaining <= 0:
            break


# -- rename / move / copy ---------------------------------------------------


def _verify_destination(
    adapter: StorageAdapter,
    dst: str,
    *,
    expected_size: int,
    expected_checksum: str | None,
) -> str:
    """Size + checksum of the destination must match the source.
    Returns the destination checksum. Raises HTTPException(502) on
    any mismatch — the caller rolls back / cleans up."""
    entry = adapter.stat(dst)
    if entry.size_bytes != expected_size:
        raise HTTPException(
            status_code=502,
            detail=(
                f"destination verification failed: {dst!r} is "
                f"{entry.size_bytes} bytes, expected {expected_size}"
            ),
        )
    checksum = _sha256_via_adapter(adapter, dst)
    if expected_checksum is not None and checksum != expected_checksum:
        raise HTTPException(
            status_code=502,
            detail=(
                f"destination verification failed: checksum of {dst!r} "
                "does not match the source"
            ),
        )
    return checksum


def rename_file(
    session: Session,
    registry: ProviderRegistry,
    *,
    file_id: str,
    new_name: str,
) -> File:
    """Rename within the same provider. The NexCloud UUID is stable —
    only the name/path/provider-object-id change. The destination is
    verified (size + checksum) right after the rename; a failed
    verification rolls the rename back."""
    row = _get_live_file(session, file_id)
    name = (new_name or "").strip()
    if (
        not name
        or "/" in name
        or "\\" in name
        or "\x00" in name
        or name in (".", "..")
    ):
        raise HTTPException(
            status_code=400,
            detail="new name must be a single file/folder name "
            "(no path separators)",
        )
    parent_dir = posixpath.dirname(row.path)
    dst = f"{parent_dir}/{name}" if parent_dir else name
    if dst == row.path:
        raise HTTPException(
            status_code=400,
            detail="new name is the same as the current name",
        )
    adapter = resolve_adapter(registry, row.provider_id)
    _require_online(adapter)
    _require_capability(adapter, "supports_rename")
    transfer = _new_transfer(
        session,
        source_provider_id=row.provider_id,
        destination_provider_id=row.provider_id,
        source_file_id=row.id,
        destination_file_id=row.id,
        transfer_type="rename",
        total_bytes=row.size_bytes,
        retry_payload={"new_name": name},
    )
    try:
        old_size, old_checksum, old_path = (
            row.size_bytes,
            row.checksum,
            row.path,
        )
        entry = adapter.rename(old_path, dst)
        try:
            new_checksum = _verify_destination(
                adapter,
                dst,
                expected_size=old_size,
                expected_checksum=old_checksum,
            )
        except HTTPException:
            try:
                adapter.rename(dst, old_path)  # roll back
            except Exception:  # noqa: BLE001 — rollback is best-effort
                pass
            raise
        _remove_tombstone(session, row.provider_id, dst)
        row.provider_object_id = dst
        row.path = dst
        row.name = name
        row.parent_id = _ensure_folder_rows(
            session, row.provider_id, parent_dir
        )
        row.size_bytes = entry.size_bytes
        row.checksum = new_checksum
        row.modified_at = entry.modified_at
        row.indexed_at = _now_iso()
        row.metadata_freshness = MetadataFreshness.FRESH.value
        row.availability_status = AvailabilityStatus.AVAILABLE.value
        row.deleted_at = None
        transfer.bytes_transferred = entry.size_bytes
        transfer.status = "completed"
        transfer.verification_status = "verified"
        transfer.updated_at = _now_iso()
        _audit(
            session,
            "rename",
            "file",
            row.id,
            {"provider_id": row.provider_id, "from": old_path, "to": dst},
        )
        session.commit()
        return row
    except HTTPException as exc:
        _fail_transfer(session, transfer, str(exc.detail))
        raise
    except ProviderError as exc:
        if isinstance(exc, EntryNotFoundError):
            _mark_missing(session, row)
        _fail_transfer(session, transfer, str(exc))
        raise _provider_http(exc)
    except OSError as exc:
        _fail_transfer(session, transfer, f"filesystem error: {exc}")
        raise HTTPException(
            status_code=502, detail=f"filesystem error: {exc}"
        )


def move_file(
    session: Session,
    registry: ProviderRegistry,
    *,
    file_id: str,
    destination_provider_id: str,
    destination_path: str,
) -> File:
    """Move within the same provider. Cross-provider is rejected
    (400) — Phase 2 adapters do not exist yet. Same verification +
    rollback rules as rename."""
    row = _get_live_file(session, file_id)
    if destination_provider_id != row.provider_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "cross-provider move is not available in Phase 4 — "
                f"move from {row.provider_id} to "
                f"{destination_provider_id} needs the cloud providers "
                "of Phase 2"
            ),
        )
    dst = _validate_rel_path(destination_path, what="destination path")
    if dst == row.path:
        raise HTTPException(
            status_code=400,
            detail="destination is the same as the current path",
        )
    adapter = resolve_adapter(registry, row.provider_id)
    _require_online(adapter)
    _require_capability(adapter, "supports_move")
    transfer = _new_transfer(
        session,
        source_provider_id=row.provider_id,
        destination_provider_id=row.provider_id,
        source_file_id=row.id,
        destination_file_id=row.id,
        transfer_type="move",
        total_bytes=row.size_bytes,
        retry_payload={
            "destination_provider_id": destination_provider_id,
            "destination_path": dst,
        },
    )
    try:
        old_size, old_checksum, old_path = (
            row.size_bytes,
            row.checksum,
            row.path,
        )
        entry = adapter.move(old_path, dst)
        try:
            new_checksum = _verify_destination(
                adapter,
                dst,
                expected_size=old_size,
                expected_checksum=old_checksum,
            )
        except HTTPException:
            try:
                adapter.move(dst, old_path)  # roll back
            except Exception:  # noqa: BLE001 — rollback is best-effort
                pass
            raise
        _remove_tombstone(session, row.provider_id, dst)
        row.provider_object_id = dst
        row.path = dst
        row.name = posixpath.basename(dst)
        row.parent_id = _ensure_folder_rows(
            session, row.provider_id, posixpath.dirname(dst)
        )
        row.size_bytes = entry.size_bytes
        row.checksum = new_checksum
        row.modified_at = entry.modified_at
        row.indexed_at = _now_iso()
        row.metadata_freshness = MetadataFreshness.FRESH.value
        row.availability_status = AvailabilityStatus.AVAILABLE.value
        row.deleted_at = None
        transfer.bytes_transferred = entry.size_bytes
        transfer.status = "completed"
        transfer.verification_status = "verified"
        transfer.updated_at = _now_iso()
        _audit(
            session,
            "move",
            "file",
            row.id,
            {"provider_id": row.provider_id, "from": old_path, "to": dst},
        )
        session.commit()
        return row
    except HTTPException as exc:
        _fail_transfer(session, transfer, str(exc.detail))
        raise
    except ProviderError as exc:
        if isinstance(exc, EntryNotFoundError):
            _mark_missing(session, row)
        _fail_transfer(session, transfer, str(exc))
        raise _provider_http(exc)
    except OSError as exc:
        _fail_transfer(session, transfer, f"filesystem error: {exc}")
        raise HTTPException(
            status_code=502, detail=f"filesystem error: {exc}"
        )


def copy_file(
    session: Session,
    registry: ProviderRegistry,
    *,
    file_id: str,
    destination_provider_id: str,
    destination_path: str,
) -> File:
    """Copy within the same provider — a NEW file with a NEW UUID.
    Cross-provider is rejected (400). The destination is verified
    (size + checksum) before the copy is marked complete; a failed
    verification removes the destination copy. The source is never
    touched."""
    row = _get_live_file(session, file_id)
    if destination_provider_id != row.provider_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "cross-provider copy is not available in Phase 4 — "
                f"copy from {row.provider_id} to "
                f"{destination_provider_id} needs the cloud providers "
                "of Phase 2"
            ),
        )
    dst = _validate_rel_path(destination_path, what="destination path")
    if dst == row.path:
        raise HTTPException(
            status_code=400,
            detail="destination is the same as the current path",
        )
    adapter = resolve_adapter(registry, row.provider_id)
    _require_online(adapter)
    _require_capability(adapter, "supports_copy")
    source_checksum = row.checksum
    if source_checksum is None:
        try:
            source_checksum = _sha256_via_adapter(adapter, row.path)
        except (ProviderError, OSError):
            source_checksum = None
    transfer = _new_transfer(
        session,
        source_provider_id=row.provider_id,
        destination_provider_id=row.provider_id,
        source_file_id=row.id,
        destination_file_id=None,
        transfer_type="copy",
        total_bytes=row.size_bytes,
        retry_payload={
            "destination_provider_id": destination_provider_id,
            "destination_path": dst,
        },
    )
    try:
        entry = adapter.copy(row.path, dst)
        try:
            new_checksum = _verify_destination(
                adapter,
                dst,
                expected_size=row.size_bytes,
                expected_checksum=source_checksum,
            )
        except HTTPException:
            try:
                adapter.delete(dst)  # remove the bad copy
            except Exception:  # noqa: BLE001 — cleanup is best-effort
                pass
            raise
        _remove_tombstone(session, row.provider_id, dst)
        parent_id = _ensure_folder_rows(
            session, row.provider_id, posixpath.dirname(dst)
        )
        new_row = _create_file_row(
            session, adapter, entry, checksum=new_checksum, parent_id=parent_id
        )
        transfer.destination_file_id = new_row.id
        transfer.bytes_transferred = entry.size_bytes
        transfer.status = "completed"
        transfer.verification_status = "verified"
        transfer.updated_at = _now_iso()
        _audit(
            session,
            "copy",
            "file",
            new_row.id,
            {
                "provider_id": row.provider_id,
                "from": row.path,
                "to": dst,
                "source_file_id": row.id,
            },
        )
        session.commit()
        return new_row
    except HTTPException as exc:
        _fail_transfer(session, transfer, str(exc.detail))
        raise
    except ProviderError as exc:
        if isinstance(exc, EntryNotFoundError):
            _mark_missing(session, row)
        _fail_transfer(session, transfer, str(exc))
        raise _provider_http(exc)
    except OSError as exc:
        _fail_transfer(session, transfer, f"filesystem error: {exc}")
        raise HTTPException(
            status_code=502, detail=f"filesystem error: {exc}"
        )


# -- delete / folders ------------------------------------------------------


def delete_file(
    session: Session, registry: ProviderRegistry, *, file_id: str
) -> File:
    """Delete a file: remove it from the provider, keep the index row
    as a tombstone (``deleted_at`` set, availability MISSING). The
    tombstone is what makes the deletion auditable and keeps a later
    scan from resurrecting the file as if nothing happened. A file
    already absent from disk is still tombstoned (idempotent) and
    noted in the audit log. There is no restore in Phase 4 — that is
    a Trash UI concern (Phase 7); the bytes are gone."""
    row = _get_live_file(session, file_id)
    adapter = resolve_adapter(registry, row.provider_id)
    _require_online(adapter)
    _require_capability(adapter, "supports_delete")
    transfer = _new_transfer(
        session,
        source_provider_id=row.provider_id,
        destination_provider_id=row.provider_id,
        source_file_id=row.id,
        destination_file_id=None,
        transfer_type="delete",
        total_bytes=row.size_bytes,
        retry_payload={},
    )
    try:
        note: str | None = None
        try:
            adapter.delete(row.path)
        except EntryNotFoundError:
            # Already gone from disk — the delete intent is already
            # satisfied; tombstone it anyway.
            note = "already absent from disk"
        row.deleted_at = _now_iso()
        row.availability_status = AvailabilityStatus.MISSING.value
        row.metadata_freshness = MetadataFreshness.STALE.value
        transfer.bytes_transferred = row.size_bytes
        transfer.status = "completed"
        transfer.updated_at = _now_iso()
        _audit(
            session,
            "delete",
            "file",
            row.id,
            {
                "provider_id": row.provider_id,
                "path": row.path,
                "size_bytes": row.size_bytes,
                **({"note": note} if note else {}),
            },
        )
        session.commit()
        return row
    except HTTPException as exc:
        _fail_transfer(session, transfer, str(exc.detail))
        raise
    except ProviderError as exc:
        _fail_transfer(session, transfer, str(exc))
        raise _provider_http(exc)
    except OSError as exc:
        _fail_transfer(session, transfer, f"filesystem error: {exc}")
        raise HTTPException(
            status_code=502, detail=f"filesystem error: {exc}"
        )


def create_folder(
    session: Session,
    registry: ProviderRegistry,
    *,
    provider_id: str,
    rel_path: str,
) -> Folder:
    """Create a folder (parents inside the root are created) and its
    index row. A folder row that already exists for the path (stale
    row, folder deleted outside NexCloud) is reused, not duplicated."""
    adapter = resolve_adapter(registry, provider_id)
    _require_online(adapter)
    _require_capability(adapter, "supports_create_folder")
    rel = _validate_rel_path(rel_path, what="folder path")
    transfer = _new_transfer(
        session,
        source_provider_id=provider_id,
        destination_provider_id=provider_id,
        source_file_id=None,
        destination_file_id=None,
        transfer_type="create_folder",
        total_bytes=0,
        retry_payload={"provider_id": provider_id, "path": rel},
    )
    try:
        entry = adapter.create_folder(rel)
        parent_id = _ensure_folder_rows(
            session, provider_id, posixpath.dirname(rel)
        )
        row = (
            session.query(Folder)
            .filter(Folder.provider_id == provider_id)
            .filter(Folder.path == rel)
            .first()
        )
        if row is None:
            row = Folder(
                id=new_uuid(),
                provider_id=provider_id,
                provider_folder_id=rel,
                name=entry.name,
                parent_id=parent_id,
                path=rel,
            )
            session.add(row)
            session.flush()
        else:
            row.parent_id = parent_id
            row.name = entry.name
        transfer.status = "completed"
        transfer.updated_at = _now_iso()
        _audit(
            session,
            "create_folder",
            "folder",
            row.id,
            {"provider_id": provider_id, "path": rel},
        )
        session.commit()
        return row
    except HTTPException as exc:
        _fail_transfer(session, transfer, str(exc.detail))
        raise
    except ProviderError as exc:
        _fail_transfer(session, transfer, str(exc))
        raise _provider_http(exc)
    except OSError as exc:
        _fail_transfer(session, transfer, f"filesystem error: {exc}")
        raise HTTPException(
            status_code=502, detail=f"filesystem error: {exc}"
        )
