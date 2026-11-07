"""Routing endpoints (Phase 5, PRD v1.1.0 §5, §12).

- ``GET /routing/decision`` — preview the provider an upload would
  go to (automatic, or a manual override via ``provider_id``). The
  preview IS a routing decision, so it is written to audit_logs with
  ``preview: true`` — PRD §5 requires every routing decision logged.
- ``GET /routing/rules`` / ``POST /routing/rules`` — the configurable
  routing rules: default provider preference, minimum free-space
  reserve, and per-provider priorities (persisted in the settings
  table + ``providers.priority``).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...routing import (
    decide_upload_target,
    get_routing_rules,
    set_routing_rules,
)
from ...storage.registry import ProviderRegistry
from ..dependencies import get_db_session, get_registry_dep

router = APIRouter(prefix="/routing", tags=["routing"])


class RoutingRulesRequest(BaseModel):
    # Explicit null clears the default provider; an absent field
    # leaves it unchanged (distinguished via model_fields_set).
    default_provider_id: str | None = None
    min_free_bytes: int | None = Field(default=None, ge=0)
    provider_priorities: dict[str, int] | None = None


@router.get("/decision")
def preview_decision(
    size_bytes: int | None = None,
    provider_id: str | None = None,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Preview the routing decision for an upload of ``size_bytes``
    (optional — unknown size is checked against free space only).
    With ``provider_id`` the preview is a manual override."""
    decision = decide_upload_target(
        session,
        registry,
        size_bytes=size_bytes,
        preferred_provider_id=provider_id,
        preview=True,
    )
    return decision.to_dict()


@router.get("/rules")
def read_rules(
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    return get_routing_rules(session, registry)


@router.post("/rules")
def update_rules(
    body: RoutingRulesRequest,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Update routing rules. Unknown provider ids are 404s; a
    negative ``min_free_bytes`` is a 422 (pydantic ``ge=0``)."""
    return set_routing_rules(
        session,
        registry,
        default_provider_id=body.default_provider_id,
        default_provider_id_set="default_provider_id" in body.model_fields_set,
        min_free_bytes=body.min_free_bytes,
        provider_priorities=body.provider_priorities,
    )
