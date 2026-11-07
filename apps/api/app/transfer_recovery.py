"""Interrupted-transfer recovery: retry + cancel (Phase 6, PRD §8
scenario D, §12 Transfers).

Honest scope — what retry can and cannot do:

- RETRYABLE (re-executed from stored state): rename, move, copy,
  delete, create_folder. The failed attempt's ``retry_payload``
  (schema v3, written by ``files_service`` at creation time) holds
  the destination the operation was aiming for. A retry runs the
  SAME service function again — same verification, same rollback
  rules — and creates a NEW transfer row. The failed row stays
  untouched as history; a retry never rewrites a failure into a
  success, and never marks a transfer completed whose bytes were
  not verified.
- NOT RETRYABLE server-side: upload and download. Their bytes were
  never stored by the backend, so there is nothing to resume from.
  Retry answers 409 and says so explicitly: the client must
  re-issue the upload (safe — uploads are atomic, a partial upload
  leaves no partial file) or resume the download with an HTTP
  Range request (Phase 4 supports ``Range: bytes=N-`` → 206).
- A transfer that already completed, or is still running, cannot
  be retried (409). ``paused`` transfers cannot be resumed yet —
  nothing in the codebase ever pauses a transfer; that is a
  documented limitation, not a stubbed endpoint.
- CANCEL only applies to ``pending`` / ``paused`` rows. Transfers
  in this codebase run synchronously inside one request, so no live
  transfer ever sits in ``in_progress`` across requests — cancelling
  one answers 409 and says so. A cancelled row is terminal.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from . import files_service as svc
from .db.models import AuditLog, Transfer, new_uuid
from .storage.registry import ProviderRegistry

_RETRYABLE = {"rename", "move", "copy", "delete", "create_folder"}
_NOT_RETRYABLE = {"upload", "download"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def _get_transfer(session: Session, transfer_id: str) -> Transfer:
    row = session.get(Transfer, transfer_id)
    if row is None:
        raise HTTPException(
            status_code=404, detail=f"unknown transfer: {transfer_id}"
        )
    return row


def cancel_transfer(session: Session, transfer_id: str) -> Transfer:
    """Cancel a transfer that has not started (pending) or is
    paused. Anything else is a 409 with the reason spelled out."""
    row = _get_transfer(session, transfer_id)
    if row.status in ("pending", "paused"):
        previous_status = row.status
        row.status = "cancelled"
        row.updated_at = _now_iso()
        _audit(
            session,
            "transfer_cancelled",
            "transfer",
            row.id,
            {
                "previous_status": previous_status,
                "transfer_type": row.transfer_type,
            },
        )
        session.commit()
        return row
    if row.status == "in_progress":
        raise HTTPException(
            status_code=409,
            detail=(
                f"transfer {transfer_id} is running synchronously "
                "inside a request and cannot be cancelled"
            ),
        )
    raise HTTPException(
        status_code=409,
        detail=(
            f"cannot cancel a transfer that is already {row.status}"
        ),
    )


def retry_transfer(
    session: Session, registry: ProviderRegistry, transfer_id: str
) -> dict:
    """Re-execute a failed / interrupted / cancelled transfer.

    Returns {"retried_transfer": <old row>, "result": <file/folder
    dict of the new attempt>, "transfer_id": <new transfer row id>}.
    The new attempt is a normal service call: it can fail again
    (its failure is recorded on its own transfer row and the
    HTTP error propagates), and it is never marked completed
    without the usual verification.
    """
    row = _get_transfer(session, transfer_id)
    if row.status == "completed":
        raise HTTPException(
            status_code=409,
            detail=f"transfer {transfer_id} already completed — "
            "nothing to retry",
        )
    if row.status in ("in_progress", "pending"):
        raise HTTPException(
            status_code=409,
            detail=(
                f"transfer {transfer_id} is {row.status} — it has not "
                "failed, so there is nothing to retry"
            ),
        )
    if row.status == "paused":
        raise HTTPException(
            status_code=409,
            detail=(
                f"transfer {transfer_id} is paused — pause/resume is "
                "not implemented yet, so a paused transfer cannot be "
                "retried"
            ),
        )
    if row.status not in ("failed", "interrupted", "cancelled"):
        raise HTTPException(
            status_code=409,
            detail=(
                f"transfer {transfer_id} is {row.status} — it cannot "
                "be retried"
            ),
        )
    if row.transfer_type in _NOT_RETRYABLE:
        raise HTTPException(
            status_code=409,
            detail=(
                f"transfer {transfer_id} ({row.transfer_type}) cannot "
                "be retried by the backend — its bytes were never "
                "stored server-side. Re-issue the "
                f"{row.transfer_type} from the client"
                + (
                    "; a download can resume with an HTTP Range "
                    "request (Range: bytes=N-)"
                    if row.transfer_type == "download"
                    else " (uploads are atomic, so a fresh upload is "
                    "safe)"
                )
            ),
        )
    if row.transfer_type not in _RETRYABLE:
        raise HTTPException(
            status_code=409,
            detail=(
                f"transfer {transfer_id} ({row.transfer_type}) cannot "
                "be retried — unknown transfer type"
            ),
        )
    try:
        payload = json.loads(row.retry_payload or "{}")
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=409,
            detail=(
                f"transfer {transfer_id} has no usable retry payload "
                "— it was recorded before Phase 6"
            ),
        )

    known_ids = {
        t.id for t in session.query(Transfer.id).all()
    }
    if row.transfer_type == "rename":
        result = svc.rename_file(
            session,
            registry,
            file_id=row.source_file_id,
            new_name=payload["new_name"],
        )
    elif row.transfer_type == "move":
        result = svc.move_file(
            session,
            registry,
            file_id=row.source_file_id,
            destination_provider_id=payload["destination_provider_id"],
            destination_path=payload["destination_path"],
        )
    elif row.transfer_type == "copy":
        result = svc.copy_file(
            session,
            registry,
            file_id=row.source_file_id,
            destination_provider_id=payload["destination_provider_id"],
            destination_path=payload["destination_path"],
        )
    elif row.transfer_type == "delete":
        result = svc.delete_file(
            session, registry, file_id=row.source_file_id
        )
    else:  # create_folder
        result = svc.create_folder(
            session,
            registry,
            provider_id=payload["provider_id"],
            rel_path=payload["path"],
        )

    # The service call created a new transfer row; find it (the
    # retried row itself is untouched history).
    new_transfer = (
        session.query(Transfer)
        .filter(Transfer.id.not_in(known_ids))
        .order_by(Transfer.created_at.desc())
        .first()
    )
    _audit(
        session,
        "transfer_retry",
        "transfer",
        row.id,
        {
            "transfer_type": row.transfer_type,
            "previous_status": row.status,
            "new_transfer_id": (
                new_transfer.id if new_transfer is not None else None
            ),
        },
    )
    session.commit()
    return {
        "retried_transfer": row.to_dict(),
        "result": result.to_dict(),
        "transfer_id": (
            new_transfer.id if new_transfer is not None else None
        ),
    }
