"""Provider availability: health monitoring, offline cache marking,
reconnection + incremental reconciliation, interrupted-transfer
recovery, metadata status (Phase 6, PRD v1.1.0 §8, §12, Handover
Part 9 + Part 14 Phase 6).

Design decisions (documented, not hidden):

- Health checks are ON-DEMAND + PERIODIC, never a heavy scheduler.
  A single lightweight asyncio task in the app lifespan wakes every
  ``NEXCLOUD_HEALTH_CHECK_INTERVAL_SECONDS`` (default 300 s, 0 =
  disabled) and refreshes statuses in a thread. There is no cron,
  no external service, no extra process. The same refresh runs
  synchronously at startup and on demand via
  ``POST /providers/{id}/health-check``.
- The stored provider status is the source of truth for API
  responses (``GET /files`` / ``GET /search`` carry it, so the UI
  never has to guess). Every response also carries
  ``last_health_check`` so a reader can tell how old the status
  is — a status is never presented as "live" when it is only the
  last known value.
- A status CHANGE is an audit event (``provider_status_changed``);
  an unchanged status is not re-logged on every refresh — the audit
  log records transitions, not polls.
- Going offline marks indexed rows OFFLINE + STALE (reusing
  ``indexer.mark_provider_offline``): cached metadata stays
  visible, but it is never evidence the file is still there.
- Coming back online triggers INCREMENTAL reconciliation
  (``scan_provider(full=False)``) — the scan re-verifies every row
  it sees (FRESH/AVAILABLE again) and marks what vanished while
  offline MISSING. Reconciliation runs on the reconnect transition
  (background monitor, on-demand health-check, and startup), and
  explicitly via ``POST /providers/{id}/reconcile``.
- Interrupted transfers: a transfer stuck in ``pending`` /
  ``in_progress`` when the backend restarts never completed — at
  startup it is marked ``interrupted`` (never ``completed``) with
  an audit row. A download interrupted mid-stream is marked
  ``interrupted`` by the streaming wrapper in ``routes/files.py``
  (see ``files_service.finalize_download``); a download resume is
  an HTTP Range request, which Phase 4 already supports. Uploads
  are atomic (temp file + rename), so a failed upload leaves no
  partial file — restarting one is a fresh upload, verified by
  checksum. Byte-level upload resume does not exist yet (no
  chunked-upload protocol); see ``transfer_recovery`` and the
  Phase 6 limitations in implementation-status.md.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from .db.models import (
    AuditLog,
    AvailabilityStatus,
    File,
    Folder,
    MetadataFreshness,
    Provider,
    Transfer,
    new_uuid,
)
from .indexer import mark_provider_offline, scan_provider
from .storage.base import ProviderStatus, StorageAdapter
from .storage.registry import ProviderRegistry

# Statuses a provider can come back FROM — a transition from any of
# these to ONLINE is a reconnection, not a first sighting.
_OFFLINE_STATUSES = {
    ProviderStatus.OFFLINE.value,
    ProviderStatus.DEGRADED.value,
    ProviderStatus.AUTH_REQUIRED.value,
    ProviderStatus.UNKNOWN.value,
}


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


def _upsert_provider_row(
    session: Session, adapter: StorageAdapter, now: str
) -> Provider:
    """Provider row for a registry adapter. Created on first sight;
    never overwrites owner-set ``priority`` / ``remote_name``."""
    row = session.get(Provider, adapter.provider_id)
    if row is None:
        row = Provider(
            id=adapter.provider_id,
            name=adapter.name,
            type=adapter.provider_type,
            remote_name=None,
            status=ProviderStatus.UNKNOWN.value,
            enabled=True,
            priority=0,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
    row.name = adapter.name
    row.type = adapter.provider_type
    row.updated_at = now
    return row


def provider_summary(
    session: Session, provider_id: str, *, status: str | None = None
) -> dict:
    """One provider's availability + freshness, as the API reports
    it. ``status`` overrides the stored status when the caller just
    ran a live health check."""
    row = session.get(Provider, provider_id)
    if row is None:
        return {
            "provider_id": provider_id,
            "status": status or ProviderStatus.UNKNOWN.value,
            "last_health_check": None,
            "last_seen_online": None,
            "last_successful_scan": None,
            "files_total": 0,
            "files_fresh": 0,
            "files_stale": 0,
            "files_available": 0,
            "files_offline": 0,
            "files_missing": 0,
        }
    base = session.query(File).filter(
        File.provider_id == provider_id,
        File.deleted_at.is_(None),
    )
    total = base.count()
    return {
        "provider_id": provider_id,
        "status": status or row.status,
        "last_health_check": row.last_health_check,
        "last_seen_online": row.last_seen_online,
        "last_successful_scan": row.last_successful_scan,
        "files_total": total,
        "files_fresh": base.filter(
            File.metadata_freshness == MetadataFreshness.FRESH.value
        ).count(),
        "files_stale": base.filter(
            File.metadata_freshness == MetadataFreshness.STALE.value
        ).count(),
        "files_available": base.filter(
            File.availability_status == AvailabilityStatus.AVAILABLE.value
        ).count(),
        "files_offline": base.filter(
            File.availability_status == AvailabilityStatus.OFFLINE.value
        ).count(),
        "files_missing": base.filter(
            File.availability_status == AvailabilityStatus.MISSING.value
        ).count(),
    }


def providers_summary(
    session: Session,
    registry: ProviderRegistry,
    *,
    provider_ids: list[str] | None = None,
) -> list[dict]:
    """Availability summaries for the registry's providers (or a
    subset). Stored statuses — the caller refreshes them first when
    it needs a live value (see ``refresh_provider_status``)."""
    ids = provider_ids if provider_ids is not None else [
        a.provider_id for a in registry.all()
    ]
    return [provider_summary(session, pid) for pid in ids]


def refresh_provider_status(
    session: Session,
    registry: ProviderRegistry,
    *,
    provider_id: str | None = None,
    reconcile_on_reconnect: bool = True,
) -> list[dict]:
    """Run a health check and persist the result.

    For each provider: live status + ``last_health_check`` are
    stored; ``last_seen_online`` advances only while ONLINE; quota
    is refreshed from ``disk_usage()`` while ONLINE. A transition
    to a non-online status marks indexed rows OFFLINE + STALE and
    writes one audit row. A transition back to ONLINE writes one
    audit row and — when ``reconcile_on_reconnect`` is set — runs an
    incremental scan so the index matches the disk again. Returns
    one summary per provider, each with ``reconnected`` and, when a
    reconciliation ran, its ``scan_report``.
    """
    now = _now_iso()
    if provider_id is not None:
        adapters = [registry.get(provider_id)]
    else:
        adapters = registry.all()
    results: list[dict] = []
    for adapter in adapters:
        try:
            health = adapter.health_check()
        except Exception as exc:  # noqa: BLE001 — health must not fail
            health_status = ProviderStatus.UNKNOWN
            health_message = f"health check raised: {exc}"
        else:
            health_status = health.status
            health_message = health.message
        row_existed = session.get(Provider, adapter.provider_id) is not None
        row = _upsert_provider_row(session, adapter, now)
        old_status = row.status
        new_status = health_status.value
        row.status = new_status
        row.last_health_check = now
        if health_status == ProviderStatus.ONLINE:
            row.last_seen_online = now
            try:
                usage = adapter.disk_usage()
                row.total_bytes = usage.total_bytes
                row.used_bytes = usage.used_bytes
                row.free_bytes = usage.free_bytes
                row.quota_status = (
                    "full" if usage.free_bytes == 0 else "ok"
                )
            except Exception:  # noqa: BLE001 — quota is best-effort
                row.total_bytes = None
                row.used_bytes = None
                row.free_bytes = None
                row.quota_status = None
        row.updated_at = now

        # A row created just now has no previous state — its first
        # ONLINE is a first sighting, not a reconnection, so it does
        # not trigger a scan (indexing on first boot is an explicit
        # reindex, not a startup side effect).
        reconnected = (
            row_existed
            and health_status == ProviderStatus.ONLINE
            and old_status in _OFFLINE_STATUSES
        )
        scan_report = None
        if new_status != old_status:
            _audit(
                session,
                "provider_status_changed",
                "provider",
                adapter.provider_id,
                {
                    "from": old_status,
                    "to": new_status,
                    "message": health_message,
                    "reconnected": reconnected,
                },
            )
        if health_status != ProviderStatus.ONLINE and new_status != old_status:
            # Transition only: a provider that stays offline is not
            # re-logged on every refresh (audit records transitions,
            # not polls). Marking is idempotent, so running it on
            # the transition is enough — rows cannot become fresh
            # while the provider is offline (scans and writes both
            # require it online).
            marked = mark_provider_offline(
                session, adapter.provider_id, new_status, now
            )
            _audit(
                session,
                "provider_offline",
                "provider",
                adapter.provider_id,
                {
                    "status": new_status,
                    "message": health_message,
                    "rows_kept_offline": marked,
                },
            )
        elif reconnected and reconcile_on_reconnect:
            # Reconnection: the disk may have changed while we were
            # away — reconcile incrementally before claiming the
            # index is fresh again.
            report = scan_provider(adapter, session, full=False)
            scan_report = report.to_dict()
        session.commit()
        summary = provider_summary(session, adapter.provider_id)
        summary["message"] = health_message
        summary["reconnected"] = reconnected
        summary["scan_report"] = scan_report
        results.append(summary)
    return results


def reconcile_provider(
    session: Session, registry: ProviderRegistry, provider_id: str
) -> dict:
    """Reconnect + reconcile one provider: health-check, then an
    incremental scan when ONLINE. Raises LookupError for an unknown
    provider; returns the summary with ``scan_report`` (None when
    the provider is still offline — the caller maps that to 503)."""
    try:
        adapter = registry.get(provider_id)
    except KeyError:
        raise LookupError(f"unknown provider: {provider_id}")
    # Refresh reconciles on a reconnect transition already; only
    # scan explicitly when the provider was already online (no
    # transition, so no scan ran yet).
    refreshed = refresh_provider_status(
        session,
        registry,
        provider_id=provider_id,
        reconcile_on_reconnect=True,
    )[0]
    if refreshed["status"] != ProviderStatus.ONLINE.value:
        return refreshed
    if refreshed["scan_report"] is None:
        report = scan_provider(adapter, session, full=False)
        session.commit()
        summary = provider_summary(session, provider_id)
        summary["message"] = refreshed["message"]
        summary["reconnected"] = refreshed["reconnected"]
        summary["scan_report"] = report.to_dict()
        return summary
    return refreshed


def recover_interrupted_transfers(session: Session) -> list[str]:
    """Startup recovery (PRD §8 scenario D): transfers stuck in
    ``pending`` / ``in_progress`` never finished — the backend died
    (or was killed) mid-operation. Mark them ``interrupted``, never
    ``completed``: their bytes were never verified. One audit row
    per transfer, so the interruption stays visible. Returns the
    interrupted transfer ids. Completed/failed/cancelled/paused
    rows are untouched."""
    now = _now_iso()
    stuck = (
        session.query(Transfer)
        .filter(Transfer.status.in_(("pending", "in_progress")))
        .all()
    )
    recovered: list[str] = []
    for row in stuck:
        previous_status = row.status
        row.status = "interrupted"
        row.error_message = (
            "interrupted by backend shutdown/restart before "
            "completion — bytes were never verified"
        )
        row.updated_at = now
        _audit(
            session,
            "transfer_interrupted",
            "transfer",
            row.id,
            {
                "previous_status": previous_status,
                "transfer_type": row.transfer_type,
                "bytes_transferred": row.bytes_transferred,
                "total_bytes": row.total_bytes,
            },
        )
        recovered.append(row.id)
    session.commit()
    return recovered


def metadata_status(session: Session) -> dict:
    """Aggregate metadata freshness + availability for
    ``GET /system/metadata-status`` — totals plus one entry per
    indexed provider. Unknown quota is never presented as capacity
    here; this endpoint reports counts and freshness only."""
    providers = session.query(Provider).order_by(Provider.id.asc()).all()
    entries: list[dict] = []
    totals = {
        "files_total": 0,
        "files_fresh": 0,
        "files_stale": 0,
        "files_unknown_freshness": 0,
        "files_available": 0,
        "files_offline": 0,
        "files_missing": 0,
        "files_unverified": 0,
    }
    for provider in providers:
        summary = provider_summary(session, provider.id)
        base = session.query(File).filter(
            File.provider_id == provider.id,
            File.deleted_at.is_(None),
        )
        unknown_fresh = base.filter(
            File.metadata_freshness == MetadataFreshness.UNKNOWN.value
        ).count()
        unverified = base.filter(
            File.availability_status
            == AvailabilityStatus.UNVERIFIED.value
        ).count()
        summary["files_unknown_freshness"] = unknown_fresh
        summary["files_unverified"] = unverified
        summary["folders_total"] = (
            session.query(Folder)
            .filter(Folder.provider_id == provider.id)
            .count()
        )
        entries.append(summary)
        totals["files_total"] += summary["files_total"]
        totals["files_fresh"] += summary["files_fresh"]
        totals["files_stale"] += summary["files_stale"]
        totals["files_unknown_freshness"] += unknown_fresh
        totals["files_available"] += summary["files_available"]
        totals["files_offline"] += summary["files_offline"]
        totals["files_missing"] += summary["files_missing"]
        totals["files_unverified"] += unverified
    return {
        "providers": entries,
        "totals": totals,
        "generated_at": _now_iso(),
    }


def startup_availability(registry: ProviderRegistry) -> dict:
    """Startup pass (called from the lifespan, after migrate):
    recover interrupted transfers, refresh every provider's status,
    and reconcile providers that reconnected while the backend was
    down. Never raises — a failed availability pass must not fail
    startup; the on-demand endpoints remain available to retry it.
    Returns what it did, for logging/tests."""
    from .db.session import get_session

    outcome: dict = {
        "recovered_transfers": [],
        "providers": [],
        "error": None,
    }
    try:
        session = get_session()
        try:
            outcome["recovered_transfers"] = (
                recover_interrupted_transfers(session)
            )
            outcome["providers"] = refresh_provider_status(
                session, registry, reconcile_on_reconnect=True
            )
        finally:
            session.close()
    except Exception as exc:  # noqa: BLE001 — startup must not fail
        outcome["error"] = str(exc)
    return outcome
