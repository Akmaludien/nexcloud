"""Distributed routing engine (Phase 5, PRD v1.1.0 §5, Handover Part 7).

Hybrid routing: automatic (default) + manual override. One file = one
provider — there is NO automatic replication (PRD §5, Handover §7.4);
the engine returns exactly one target provider per decision.

The engine works only on what the registry reports — capability flags,
live health and capacity from ``disk_usage()`` — never on a hardcoded
provider id. When Google Drive / MEGA adapters arrive (Phase 2) they
are assessed by the same code, with no engine changes.

Hard rules (PRD §5):

- An offline provider can never receive an upload.
- A read-only provider, or one without upload support, can never be
  a destination.
- Unknown capacity is UNKNOWN, never unlimited and never zero: in
  AUTOMATIC mode a provider whose capacity cannot be determined is
  skipped (it "must not be considered safe for automatic upload").
  In MANUAL mode the user explicitly chose the provider, so an
  unknown capacity is allowed — but the decision record says so.
- A provider near its capacity limit gets a score penalty.
- A manual override to an unknown / offline / disabled provider is
  an explicit error, never a silent fallback to another provider.
- Every decision — selection, manual override AND failure — is
  written to ``audit_logs`` (action ``routing_decision``) with the
  per-provider reasons. The audit row is committed immediately: the
  decision is a fact even if the upload that follows it then fails.
- If no provider is eligible, the caller gets an explicit, recoverable
  error (HTTP 503) that lists why each provider was skipped.

Scoring (automatic mode, deterministic):

- The configured default provider (rule ``routing.default_provider_id``)
  wins whenever it is eligible — it is a preference, not an override:
  if it is not eligible, scoring falls through to the other candidates.
- Otherwise: ``score = priority * 1000 + free_ratio * 100 - penalties``,
  where ``free_ratio = free / total`` (0 when the total is unknown),
  DEGRADED health costs 100, and free space below 10% of total costs
  50 ("near capacity"). Ties break on provider id, ascending.
- A candidate must also keep at least ``routing.min_free_bytes``
  (default 0) free AFTER the upload: ``free >= size + min_free``.
  When the file size is unknown (a streamed upload), only
  ``free >= min_free`` is checked, and the decision records that the
  size was unknown — the write itself can still fail on ENOSPC, which
  the upload path reports as a failed transfer, never as success.

No encryption anywhere (deferred by owner decision, 6 Nov 2026).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..db.models import AuditLog, Provider, Setting, new_uuid
from ..storage.base import ProviderStatus, StorageAdapter
from ..storage.registry import ProviderRegistry

SETTING_DEFAULT_PROVIDER = "routing.default_provider_id"
SETTING_MIN_FREE_BYTES = "routing.min_free_bytes"
DEFAULT_MIN_FREE_BYTES = 0
NEAR_FULL_RATIO = 0.10
NEAR_FULL_PENALTY = 50.0
DEGRADED_PENALTY = 100.0

# Health states that may still receive an upload. OFFLINE,
# AUTH_REQUIRED and UNKNOWN are never eligible — UNKNOWN means the
# engine could not verify the provider is usable at all.
ELIGIBLE_HEALTH = (ProviderStatus.ONLINE, ProviderStatus.DEGRADED)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# -- decision value objects -------------------------------------------------


@dataclass
class CandidateAssessment:
    provider_id: str
    eligible: bool
    reasons: list[str] = field(default_factory=list)
    status: str = "unknown"
    enabled: bool = True
    readonly: bool = False
    supports_upload: bool = False
    free_bytes: int | None = None
    total_bytes: int | None = None
    max_file_size_bytes: int | None = None
    priority: int = 0
    score: float | None = None
    # HTTP status to use when this candidate is rejected as a MANUAL
    # override target (automatic mode only uses `eligible`).
    reject_status: int = 503

    def to_dict(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "eligible": self.eligible,
            "reasons": self.reasons,
            "status": self.status,
            "enabled": self.enabled,
            "free_bytes": self.free_bytes,
            "total_bytes": self.total_bytes,
            "max_file_size_bytes": self.max_file_size_bytes,
            "priority": self.priority,
            "score": self.score,
        }


@dataclass
class RoutingDecision:
    provider_id: str | None
    adapter: StorageAdapter | None
    mode: Literal["automatic", "manual"]
    reason: str
    candidates: list[CandidateAssessment] = field(default_factory=list)
    size_bytes: int | None = None
    preview: bool = False

    def to_dict(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "mode": self.mode,
            "reason": self.reason,
            "size_bytes": self.size_bytes,
            "preview": self.preview,
            "candidates": [c.to_dict() for c in self.candidates],
        }


# -- routing rules (persisted in the settings table) ------------------------


def _get_setting(session: Session, key: str) -> str | None:
    row = session.get(Setting, key)
    return row.value if row is not None else None


def _set_setting(session: Session, key: str, value: str | None) -> None:
    now = _now_iso()
    row = session.get(Setting, key)
    if value is None:
        if row is not None:
            session.delete(row)
        return
    if row is None:
        row = Setting(key=key, value=value, updated_at=now)
        session.add(row)
    else:
        row.value = value
        row.updated_at = now


def _get_rules(session: Session) -> tuple[str | None, int]:
    """(default_provider_id, min_free_bytes) from settings."""
    default = _get_setting(session, SETTING_DEFAULT_PROVIDER)
    raw_min_free = _get_setting(session, SETTING_MIN_FREE_BYTES)
    try:
        min_free = int(raw_min_free) if raw_min_free is not None else DEFAULT_MIN_FREE_BYTES
    except ValueError:
        min_free = DEFAULT_MIN_FREE_BYTES
    return default, max(0, min_free)


def _get_or_create_provider_row(
    session: Session, adapter: StorageAdapter
) -> Provider:
    """Provider row for priority/enabled lookups. Created on first
    sight (mirrors indexer._upsert_provider) — never overwrites
    ``priority`` once recorded. Health/status fields are NOT updated
    here; the scanner (Phase 3) owns those."""
    row = session.get(Provider, adapter.provider_id)
    if row is None:
        now = _now_iso()
        row = Provider(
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
        session.add(row)
        session.flush()
    return row


def get_routing_rules(
    session: Session, registry: ProviderRegistry
) -> dict:
    """Current routing rules, for GET /routing/rules."""
    default, min_free = _get_rules(session)
    priorities: dict[str, int] = {}
    for adapter in registry.all():
        row = session.get(Provider, adapter.provider_id)
        priorities[adapter.provider_id] = row.priority if row else 0
    return {
        "default_provider_id": default,
        "min_free_bytes": min_free,
        "provider_priorities": priorities,
    }


def set_routing_rules(
    session: Session,
    registry: ProviderRegistry,
    *,
    default_provider_id: str | None,
    default_provider_id_set: bool,
    min_free_bytes: int | None,
    provider_priorities: dict[str, int] | None,
) -> dict:
    """Validate + persist routing rules. Unknown provider ids are
    404s — a rule must never point at a provider that does not exist.
    Commits; returns the updated rules."""
    if default_provider_id_set and default_provider_id is not None:
        try:
            registry.get(default_provider_id)
        except KeyError:
            raise HTTPException(
                status_code=404,
                detail=f"unknown provider: {default_provider_id}",
            )
    if provider_priorities:
        for provider_id in provider_priorities:
            try:
                registry.get(provider_id)
            except KeyError:
                raise HTTPException(
                    status_code=404,
                    detail=f"unknown provider: {provider_id}",
                )
    if default_provider_id_set:
        _set_setting(session, SETTING_DEFAULT_PROVIDER, default_provider_id)
    if min_free_bytes is not None:
        _set_setting(
            session, SETTING_MIN_FREE_BYTES, str(max(0, min_free_bytes))
        )
    if provider_priorities:
        for provider_id, priority in provider_priorities.items():
            adapter = registry.get(provider_id)
            row = _get_or_create_provider_row(session, adapter)
            row.priority = int(priority)
            row.updated_at = _now_iso()
    session.commit()
    return get_routing_rules(session, registry)


# -- candidate assessment ---------------------------------------------------


def _assess(
    session: Session,
    adapter: StorageAdapter,
    *,
    size_bytes: int | None,
    min_free_bytes: int,
    mode: Literal["automatic", "manual"],
) -> CandidateAssessment:
    """One provider, judged against every hard rule. The assessment
    never raises for an unhealthy provider — it reports why the
    provider is (not) eligible."""
    row = _get_or_create_provider_row(session, adapter)
    caps = adapter.capabilities
    assessment = CandidateAssessment(
        provider_id=adapter.provider_id,
        eligible=True,
        enabled=bool(row.enabled),
        readonly=bool(caps.readonly),
        supports_upload=bool(caps.supports_upload),
        max_file_size_bytes=caps.max_file_size_bytes,
        priority=int(row.priority),
    )

    def reject(reason: str, status: int = 503) -> None:
        assessment.eligible = False
        assessment.reasons.append(reason)
        assessment.reject_status = status

    if not assessment.enabled:
        reject(f"provider {adapter.provider_id} is disabled", 400)
    try:
        health = adapter.health_check()
    except Exception as exc:  # noqa: BLE001 — health must not raise
        health = None
        reject(f"health check failed: {exc}", 503)
    if health is not None:
        assessment.status = health.status.value
        if health.status not in ELIGIBLE_HEALTH:
            reject(
                f"provider {adapter.provider_id} is {health.status.value}: "
                f"{health.message}",
                503,
            )
    if assessment.readonly:
        reject(f"provider {adapter.provider_id} is read-only", 501)
    if not assessment.supports_upload:
        reject(
            f"provider {adapter.provider_id} does not support upload",
            501,
        )
    if (
        size_bytes is not None
        and assessment.max_file_size_bytes is not None
        and size_bytes > assessment.max_file_size_bytes
    ):
        reject(
            f"file size {size_bytes} exceeds provider maximum "
            f"{assessment.max_file_size_bytes}",
            400,
        )

    # Capacity: disk_usage() failing means the capacity is UNKNOWN.
    free_bytes: int | None = None
    total_bytes: int | None = None
    try:
        usage = adapter.disk_usage()
        free_bytes = usage.free_bytes
        total_bytes = usage.total_bytes
    except Exception:  # noqa: BLE001 — unknown capacity, not a crash
        free_bytes = None
        total_bytes = None
    assessment.free_bytes = free_bytes
    assessment.total_bytes = total_bytes

    if free_bytes is None:
        if mode == "automatic":
            # PRD §5: unknown capacity must not be considered safe
            # for automatic upload — never treated as unlimited.
            reject(
                f"capacity of provider {adapter.provider_id} is unknown "
                "(not treated as unlimited)",
                503,
            )
        else:
            assessment.reasons.append(
                f"capacity of provider {adapter.provider_id} is unknown — "
                "manual override chosen explicitly by the user"
            )
    elif size_bytes is not None:
        needed = size_bytes + min_free_bytes
        if free_bytes < needed:
            reject(
                f"insufficient free space on provider "
                f"{adapter.provider_id}: {free_bytes} bytes free, "
                f"{needed} needed "
                f"({size_bytes} file + {min_free_bytes} reserve)",
                400,
            )
    elif free_bytes < min_free_bytes:
        reject(
            f"insufficient free space on provider {adapter.provider_id}: "
            f"{free_bytes} bytes free, {min_free_bytes} reserve required",
            400,
        )

    if assessment.eligible:
        free_ratio = (
            (free_bytes / total_bytes)
            if free_bytes is not None and total_bytes
            else 0.0
        )
        score = assessment.priority * 1000.0 + free_ratio * 100.0
        if assessment.status == ProviderStatus.DEGRADED.value:
            score -= DEGRADED_PENALTY
            assessment.reasons.append("provider is degraded (-100)")
        if (
            free_bytes is not None
            and total_bytes
            and free_bytes / total_bytes < NEAR_FULL_RATIO
        ):
            score -= NEAR_FULL_PENALTY
            assessment.reasons.append("provider is near capacity (-50)")
        assessment.score = score
        assessment.reasons.append(
            f"eligible (priority {assessment.priority}, "
            f"free {free_bytes} bytes, score {score:.1f})"
        )
    return assessment


# -- decision + audit -------------------------------------------------------


def _log_decision(
    session: Session, decision: RoutingDecision
) -> None:
    """Write the routing decision to audit_logs and commit it right
    away — the decision is a fact even if the upload that follows
    fails. A failed (no-provider) decision is logged the same way,
    with provider_id None."""
    session.add(
        AuditLog(
            id=new_uuid(),
            action="routing_decision",
            resource_type="provider",
            resource_id=decision.provider_id,
            details=json.dumps(
                {
                    "mode": decision.mode,
                    "reason": decision.reason,
                    "size_bytes": decision.size_bytes,
                    "preview": decision.preview,
                    "candidates": [c.to_dict() for c in decision.candidates],
                }
            ),
            created_at=_now_iso(),
        )
    )
    session.commit()


def decide_upload_target(
    session: Session,
    registry: ProviderRegistry,
    *,
    size_bytes: int | None = None,
    preferred_provider_id: str | None = None,
    preview: bool = False,
) -> RoutingDecision:
    """Choose the single provider for an upload.

    ``preferred_provider_id`` is a MANUAL override: the provider is
    validated and returned, or the call fails with an explicit error
    — it never silently falls back to another provider. Without it,
    AUTOMATIC mode scores the eligible providers and picks the best.
    Raises HTTPException (404 unknown manual provider, 400 disabled /
    too large / insufficient space, 501 read-only / no upload support,
    503 offline / no eligible provider)."""
    if size_bytes is not None and size_bytes < 0:
        raise HTTPException(
            status_code=422, detail="size_bytes must not be negative"
        )
    default_provider_id, min_free_bytes = _get_rules(session)

    if preferred_provider_id is not None:
        try:
            adapter = registry.get(preferred_provider_id)
        except KeyError:
            raise HTTPException(
                status_code=404,
                detail=f"unknown provider: {preferred_provider_id}",
            )
        assessment = _assess(
            session,
            adapter,
            size_bytes=size_bytes,
            min_free_bytes=min_free_bytes,
            mode="manual",
        )
        if not assessment.eligible:
            decision = RoutingDecision(
                provider_id=None,
                adapter=None,
                mode="manual",
                reason=(
                    "manual override rejected: "
                    + "; ".join(assessment.reasons)
                ),
                candidates=[assessment],
                size_bytes=size_bytes,
                preview=preview,
            )
            _log_decision(session, decision)
            raise HTTPException(
                status_code=assessment.reject_status,
                detail=decision.reason,
            )
        decision = RoutingDecision(
            provider_id=adapter.provider_id,
            adapter=adapter,
            mode="manual",
            reason=(
                f"manual override to {adapter.provider_id}: "
                + "; ".join(assessment.reasons)
            ),
            candidates=[assessment],
            size_bytes=size_bytes,
            preview=preview,
        )
        _log_decision(session, decision)
        return decision

    assessments = [
        _assess(
            session,
            adapter,
            size_bytes=size_bytes,
            min_free_bytes=min_free_bytes,
            mode="automatic",
        )
        for adapter in registry.all()
    ]
    eligible = [a for a in assessments if a.eligible]
    if not eligible:
        skipped = "; ".join(
            f"{a.provider_id}: {'; '.join(a.reasons)}" for a in assessments
        ) or "no providers are registered"
        decision = RoutingDecision(
            provider_id=None,
            adapter=None,
            mode="automatic",
            reason=f"no eligible provider for upload ({skipped})",
            candidates=assessments,
            size_bytes=size_bytes,
            preview=preview,
        )
        _log_decision(session, decision)
        raise HTTPException(status_code=503, detail=decision.reason)

    by_id = {a.provider_id: a for a in eligible}
    chosen: CandidateAssessment | None = None
    if (
        default_provider_id is not None
        and default_provider_id in by_id
    ):
        chosen = by_id[default_provider_id]
        reason = (
            f"automatic: default provider {chosen.provider_id} "
            f"selected ({'; '.join(chosen.reasons)})"
        )
    else:
        chosen = sorted(
            eligible, key=lambda a: (-(a.score or 0.0), a.provider_id)
        )[0]
        extra = ""
        if default_provider_id is not None:
            extra = (
                f" (configured default {default_provider_id} was not "
                "eligible, falling back to scoring)"
            )
        reason = (
            f"automatic: {chosen.provider_id} selected "
            f"({'; '.join(chosen.reasons)}){extra}"
        )
    adapter = registry.get(chosen.provider_id)
    decision = RoutingDecision(
        provider_id=chosen.provider_id,
        adapter=adapter,
        mode="automatic",
        reason=reason,
        candidates=assessments,
        size_bytes=size_bytes,
        preview=preview,
    )
    _log_decision(session, decision)
    return decision
