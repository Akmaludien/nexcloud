"""System endpoints.

- GET /api/v1/system/health — liveness + real DB status + live
  provider statuses (Phase 6).
- GET /api/v1/system/version — build/phase identity.
- GET /api/v1/system/capabilities — what this build can actually do.
- GET /api/v1/system/metadata-status — aggregate metadata
  freshness + availability (Phase 6, PRD §12). Protected by auth
  (Phase 8): metadata is user data, not a liveness probe.
  Provider management is Phase 2/6; auth endpoints live in
  ``app.api.routes.auth`` (Phase 8) and must NOT be stubbed here
  as if they worked.
"""

from __future__ import annotations

import platform
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ... import __phase__, __prd_version__, __version__
from ... import availability as avail
from ...database import db_status
from ..dependencies import get_db_session, require_auth_csrf

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/health")
def health(request: Request) -> dict:
    db = db_status()
    registry = getattr(request.app.state, "provider_registry", None)
    providers = []
    if registry is not None:
        for item in registry.health_check_all():
            providers.append(
                {
                    "provider_id": item.provider_id,
                    "status": item.status.value,
                    "last_checked_at": item.last_checked_at,
                }
            )
    return {
        "status": "ok" if db.get("connected") else "degraded",
        "service": "nexcloud-api",
        "version": __version__,
        "phase": __phase__,
        "database": db,
        "providers": providers,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/metadata-status")
def metadata_status(
    session: Session = Depends(get_db_session),
    _auth=Depends(require_auth_csrf),
) -> dict:
    """Aggregate metadata freshness + availability across providers
    (PRD §12). Counts only — unknown quota is never presented as
    capacity here. Protected (Phase 8): metadata is user data, not
    a liveness probe."""
    return avail.metadata_status(session)


@router.get("/version")
def version() -> dict:
    return {
        "service": "nexcloud-api",
        "version": __version__,
        "phase": __phase__,
        "prd": __prd_version__,
        "python": platform.python_version(),
    }


@router.get("/capabilities")
def capabilities(request: Request) -> dict:
    registry = getattr(request.app.state, "provider_registry", None)
    providers = registry.summaries() if registry is not None else []
    return {
        "phase": __phase__,
        "providers": providers,
        "features": {
            "health": True,
            "version": True,
            "storage_abstraction": True,
            "metadata_indexing": True,
            "search": True,
            "file_management": True,
            "transfers": True,
            "routing": True,
            "offline_system": True,
            "transfer_recovery": True,
            "auth": True,
        },
        "not_implemented": [],
    }
