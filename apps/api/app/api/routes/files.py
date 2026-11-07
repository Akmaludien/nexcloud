"""File endpoints (Phase 4, PRD v1.1.0 §12).

``GET /files`` reads the Phase 3 index (deleted rows excluded);
mutations go through ``app.files_service`` — adapter operation +
index update + transfer row + audit row, never one without the
others. Uploads go through the Phase 5 routing engine: no
``provider_id`` means automatic routing, an explicit one is a manual
override. Copy/move are same-provider only (Phase 2).

``PATCH /files/{id}`` is the PRD §12.2 rename alias for
``POST /files/{id}/rename`` — one operation, two spellings.
"""

from __future__ import annotations

import re

from fastapi import (
    APIRouter,
    Depends,
    File as FastAPIFile,
    Form,
    HTTPException,
    UploadFile,
)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from starlette.requests import Request

from ... import availability as avail
from ... import files_service as svc
from ...storage.registry import ProviderRegistry
from ..dependencies import get_db_session, get_registry_dep

router = APIRouter(prefix="/files", tags=["files"])

_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")


def _parse_range(range_header: str, size: int) -> tuple[int, int]:
    """``Range: bytes=start-end`` -> (start, end) inclusive. Suffix
    ranges (``bytes=-N``) and open ranges (``bytes=N-``) are
    supported. Anything invalid is a 416 with a ``Content-Range``
    header, per RFC 9110."""
    match = _RANGE_RE.fullmatch(range_header.strip())
    if match is None:
        raise HTTPException(
            status_code=416,
            detail=f"invalid Range header: {range_header!r}",
            headers={"Content-Range": f"bytes */{size}"},
        )
    start_s, end_s = match.groups()
    if start_s == "" and end_s == "":
        raise HTTPException(
            status_code=416,
            detail="invalid Range header: empty range",
            headers={"Content-Range": f"bytes */{size}"},
        )
    if start_s == "":
        # Suffix: last N bytes.
        start = max(0, size - int(end_s))
        end = size - 1
    else:
        start = int(start_s)
        end = int(end_s) if end_s else size - 1
        end = min(end, size - 1)
    if start > end or start >= size:
        raise HTTPException(
            status_code=416,
            detail=(
                f"requested range not satisfiable: bytes={start}-{end} "
                f"of {size}"
            ),
            headers={"Content-Range": f"bytes */{size}"},
        )
    return start, end


class RenameRequest(BaseModel):
    name: str


class CopyMoveRequest(BaseModel):
    destination_provider_id: str
    destination_path: str


class CreateFolderRequest(BaseModel):
    provider_id: str
    path: str


class DeleteRequest(BaseModel):
    confirm: bool = False


@router.get("")
def list_files(
    provider_id: str | None = None,
    folder_id: str | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """List indexed files (deleted rows excluded) + the folders of
    the same listing. Reads the index only — it works even while a
    provider is offline; availability is reported per row, never
    assumed. ``providers`` carries each involved provider's stored
    status + freshness counts (as of its ``last_health_check``),
    so a reader can tell cached metadata from live data."""
    if provider_id is not None:
        svc.resolve_adapter(registry, provider_id)  # 404 when unknown
    rows, folders, total = svc.list_files(
        session,
        provider_id=provider_id,
        folder_id=folder_id,
        search=search,
        limit=limit,
        offset=offset,
    )
    return {
        "items": [row.to_dict() for row in rows],
        "folders": [folder.to_dict() for folder in folders],
        "total": total,
        "limit": max(1, min(limit, 100)),
        "offset": max(0, offset),
        "provider_id": provider_id,
        "folder_id": folder_id,
        "providers": avail.providers_summary(
            session,
            registry,
            provider_ids=(
                [provider_id] if provider_id is not None else None
            ),
        ),
    }


@router.get("/{file_id}")
def get_file(
    file_id: str,
    session: Session = Depends(get_db_session),
) -> dict:
    row = svc._get_live_file(session, file_id)
    out = row.to_dict()
    # The row alone cannot say whether its provider is reachable
    # right now — attach the stored provider status so a reader
    # never mistakes a stale row for a downloadable file.
    out["provider_status"] = avail.provider_summary(
        session, row.provider_id
    )["status"]
    return out


@router.post("/upload", status_code=201)
def upload(
    provider_id: str | None = Form(None),
    path: str = Form(...),
    checksum: str | None = Form(None),
    file: UploadFile = FastAPIFile(...),
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Multipart upload. Without ``provider_id`` the Phase 5 routing
    engine picks the provider automatically; with one it is a manual
    override. ``path`` is the destination relative path including
    the filename. An optional ``checksum`` (SHA-256) must match the
    stored bytes or the upload is removed again."""
    row = svc.upload_file(
        session,
        registry,
        provider_id=provider_id,
        rel_path=path,
        stream=file.file,
        expected_checksum=checksum,
    )
    return row.to_dict()


@router.get("/{file_id}/download")
def download(
    file_id: str,
    request: Request,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
):
    """Stream a file. ``Range: bytes=start-end`` is honoured with
    206 Partial Content; without it the whole file streams with
    200. The body is never loaded fully into RAM (1 MiB chunks from
    the adapter).

    Phase 6: the transfer is born ``in_progress`` and is only
    finalised when the stream actually ends — a client that
    disconnects mid-stream leaves an ``interrupted`` transfer
    (with the bytes it really got), never a ``completed`` one. A
    disconnected client can resume with ``Range: bytes=N-``."""
    row, adapter, entry = svc.prepare_download(session, registry, file_id)
    size = entry.size_bytes
    range_header = request.headers.get("range")
    start, end = 0, size - 1
    status_code = 200
    if range_header:
        start, end = _parse_range(range_header, size)
        status_code = 206
    length = end - start + 1
    transfer = svc.record_download(session, row, bytes_served=length)
    safe_name = row.name.replace('"', "'")
    headers = {
        "Content-Disposition": f'attachment; filename="{safe_name}"',
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
    }
    if status_code == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"

    def _stream_with_finalize():
        """Count what actually leaves the server; the generator's
        ``finally`` runs on normal exhaustion AND on client
        disconnect (GeneratorExit) — either way the transfer is
        closed honestly."""
        served = 0
        error: str | None = None
        try:
            for chunk in svc.ranged_stream(adapter, row.path, start, length):
                served += len(chunk)
                yield chunk
        except GeneratorExit:
            error = "client disconnected before the stream finished"
            raise
        except Exception as exc:  # noqa: BLE001 — stream errors count
            error = f"stream failed: {exc}"
            raise
        finally:
            svc.finalize_download(
                session,
                transfer,
                bytes_served=served,
                completed=served == length and error is None,
                error=error,
            )

    return StreamingResponse(
        _stream_with_finalize(),
        status_code=status_code,
        media_type=row.mime_type or "application/octet-stream",
        headers=headers,
    )


@router.post("/folders", status_code=201)
def create_folder(
    body: CreateFolderRequest,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    row = svc.create_folder(
        session,
        registry,
        provider_id=body.provider_id,
        rel_path=body.path,
    )
    return row.to_dict()


@router.post("/{file_id}/rename")
def rename(
    file_id: str,
    body: RenameRequest,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    row = svc.rename_file(
        session, registry, file_id=file_id, new_name=body.name
    )
    return row.to_dict()


@router.patch("/{file_id}")
def patch_file(
    file_id: str,
    body: RenameRequest,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """PRD §12.2 spelling of rename (``PATCH /files/{id}``) — same
    operation as ``POST /files/{id}/rename``."""
    row = svc.rename_file(
        session, registry, file_id=file_id, new_name=body.name
    )
    return row.to_dict()


@router.post("/{file_id}/copy", status_code=201)
def copy(
    file_id: str,
    body: CopyMoveRequest,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Copy within the same provider — a NEW file with a NEW UUID.
    Cross-provider is a 400 (Phase 2)."""
    row = svc.copy_file(
        session,
        registry,
        file_id=file_id,
        destination_provider_id=body.destination_provider_id,
        destination_path=body.destination_path,
    )
    return row.to_dict()


@router.post("/{file_id}/move")
def move(
    file_id: str,
    body: CopyMoveRequest,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Move within the same provider — UUID stable, destination
    verified before the move counts. Cross-provider is a 400
    (Phase 2)."""
    row = svc.move_file(
        session,
        registry,
        file_id=file_id,
        destination_provider_id=body.destination_provider_id,
        destination_path=body.destination_path,
    )
    return row.to_dict()


@router.delete("/{file_id}")
def delete(
    file_id: str,
    confirm: bool = False,
    body: DeleteRequest | None = None,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Delete a file. Requires explicit confirmation
    (``?confirm=true`` or ``{"confirm": true}``) — a delete is never
    a bare accident. The file is removed from the provider and its
    index row kept as a tombstone (``deleted_at`` set)."""
    confirmed = confirm or (body.confirm if body is not None else False)
    if not confirmed:
        raise HTTPException(
            status_code=400,
            detail=(
                "deletion requires confirmation: pass ?confirm=true "
                'or {"confirm": true}'
            ),
        )
    row = svc.delete_file(session, registry, file_id=file_id)
    return {
        "id": row.id,
        "deleted": True,
        "deleted_at": row.deleted_at,
        "path": row.path,
        "provider_id": row.provider_id,
    }
