"""Transfer history + recovery endpoints (Phase 4 + 6, PRD §12).

Every file mutation records a row in ``transfers`` (upload /
download / rename / move / copy / delete / create_folder) with its
status and verification result. Phase 6 adds cancel (pending /
paused rows only) and retry (failed / interrupted / cancelled
rename / move / copy / delete / create_folder, re-executed from
the stored retry payload — see ``app.transfer_recovery``).
Upload/download cannot be retried server-side: their bytes were
never stored, so the client must re-issue them.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ... import files_service as svc
from ... import transfer_recovery as recovery
from ...db.models import Transfer
from ...storage.registry import ProviderRegistry
from ..dependencies import get_db_session, get_registry_dep

router = APIRouter(prefix="/transfers", tags=["transfers"])


@router.get("")
def list_transfers(
    status: str | None = None,
    transfer_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
    session: Session = Depends(get_db_session),
) -> dict:
    rows, total = svc.list_transfers(
        session,
        status=status,
        transfer_type=transfer_type,
        limit=limit,
        offset=offset,
    )
    return {
        "items": [row.to_dict() for row in rows],
        "total": total,
        "limit": max(1, min(limit, 100)),
        "offset": max(0, offset),
    }


@router.get("/{transfer_id}")
def get_transfer(
    transfer_id: str,
    session: Session = Depends(get_db_session),
) -> dict:
    row = session.get(Transfer, transfer_id)
    if row is None:
        raise HTTPException(
            status_code=404, detail=f"unknown transfer: {transfer_id}"
        )
    return row.to_dict()


@router.post("/{transfer_id}/cancel")
def cancel_transfer(
    transfer_id: str,
    session: Session = Depends(get_db_session),
) -> dict:
    """Cancel a transfer that has not started (pending) or is
    paused. A running transfer cannot be cancelled (it runs
    synchronously inside one request); a finished one is terminal."""
    row = recovery.cancel_transfer(session, transfer_id)
    return row.to_dict()


@router.post("/{transfer_id}/retry")
def retry_transfer(
    transfer_id: str,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Re-execute a failed / interrupted / cancelled transfer
    (rename / move / copy / delete / create_folder). The retry is
    a fresh attempt with its own transfer row — the failed row
    stays as history. Upload/download answer 409: their bytes were
    never stored server-side, so the client must re-issue them
    (downloads resume via HTTP Range)."""
    return recovery.retry_transfer(session, registry, transfer_id)
