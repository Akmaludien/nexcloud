"""Search + reindex endpoints (Phase 3, PRD v1.1.0 §12).

Read-only by design: ``GET /search`` reads the index, ``POST
/search/reindex`` triggers a scan. Neither moves, copies, renames,
uploads or deletes any file — file operations are Phase 4 and do not
exist anywhere in this codebase yet.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ... import availability as avail
from ...indexer import ScanReport, scan_provider, search_files
from ...storage.registry import ProviderRegistry
from ..dependencies import get_db_session, get_registry_dep

router = APIRouter(prefix="/search", tags=["search"])


def _resolve_adapter(
    registry: ProviderRegistry, provider_id: str
):
    """Registry lookup that answers 404 instead of leaking KeyError:
    an unknown provider is a client error, not a server crash."""
    try:
        return registry.get(provider_id)
    except KeyError:
        raise HTTPException(
            status_code=404, detail=f"unknown provider: {provider_id}"
        )


@router.get("")
def search(
    q: str,
    provider_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Filename search across the index. ``q`` is required and must
    not be blank. ``provider_id`` (when given) must be a provider
    the registry knows — an unknown provider is a 404, not an empty
    result, so a typo cannot masquerade as "nothing found"."""
    if not q or not q.strip():
        raise HTTPException(
            status_code=400, detail="query parameter 'q' must not be blank"
        )
    if provider_id is not None:
        _resolve_adapter(registry, provider_id)
    hits = search_files(
        session, q, provider_id=provider_id, limit=limit, offset=offset
    )
    return {
        "query": q,
        "provider_id": provider_id,
        "count": len(hits),
        "results": [hit.to_dict() for hit in hits],
        # Phase 6: a hit from an offline provider is cached
        # metadata, not a downloadable file — the caller can tell
        # from each hit's availability_status, and from here.
        "providers": avail.providers_summary(
            session,
            registry,
            provider_ids=(
                [provider_id] if provider_id is not None else None
            ),
        ),
    }


class ReindexRequest(BaseModel):
    provider_id: str | None = None
    full: bool = False


@router.post("/reindex")
def reindex(
    body: ReindexRequest | None = None,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Trigger a scan. ``provider_id`` limits it to one provider;
    without it, every registered provider is scanned. ``full`` runs
    a full scan (re-hash everything); the default is incremental.
    Synchronous: the scan runs before the response returns. For the
    local provider this is fast (names + stat + hashing changed
    files only); a background job queue is Phase 6."""
    req = body or ReindexRequest()
    if req.provider_id is not None:
        adapters = [_resolve_adapter(registry, req.provider_id)]
    else:
        adapters = registry.all()

    reports: list[ScanReport] = [
        scan_provider(adapter, session, full=req.full) for adapter in adapters
    ]
    return {
        "full": req.full,
        "providers": [report.to_dict() for report in reports],
    }
