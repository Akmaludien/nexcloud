"""Provider + availability endpoints (Phase 6, PRD v1.1.0 §12).

Provider management itself (connect/disconnect, adding a Drive or
MEGA account) is Phase 2 — it is NOT stubbed here. What exists is
the availability surface Phase 6 needs:

- ``GET /providers`` / ``GET /providers/{id}`` — registered
  providers with LIVE health status + stored metadata (last
  health check, last seen online, last scan, quota).
- ``GET /providers/{id}/availability`` — one provider's status,
  freshness counts, and staleness, so the UI (Phase 7) can show an
  offline provider without guessing.
- ``POST /providers/{id}/health-check`` — on-demand health refresh;
  a reconnected provider is reconciled incrementally on the spot.
- ``POST /providers/{id}/reconcile`` — reconnect + incremental
  reconciliation explicitly; 503 while the provider is still
  offline (same rule as every other operation that needs it).

Statuses are never invented: a provider with no health check yet
reports ``unknown``; offline rows stay visible as cached metadata
(OFFLINE + STALE), never as live data.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ... import availability as avail
from ...db.models import Provider, Setting
from ...storage.base import ProviderStatus
from ...storage.gdrive import GoogleDriveAdapter
from ...storage.mega import MegaAdapter
from ...storage.registry import ProviderRegistry
from ...storage.telegram import TelegramAdapter
from ...storage.webdav import WebDAVAdapter
from ..dependencies import get_db_session, get_registry_dep

router = APIRouter(prefix="/providers", tags=["providers"])


class ConnectProviderRequest(BaseModel):
    type: str = Field(..., description="Provider type: mega, telegram, gdrive, webdav")
    name: str = Field(..., min_length=1, max_length=100)
    # MEGA
    email: str | None = None
    password: str | None = None
    # Telegram
    bot_token: str | None = None
    chat_id: str | None = None
    # Google Drive
    client_id: str | None = None
    client_secret: str | None = None
    refresh_token: str | None = None
    access_token: str | None = None
    # WebDAV
    url: str | None = None
    username: str | None = None


def _resolve_adapter(registry: ProviderRegistry, provider_id: str):
    try:
        return registry.get(provider_id)
    except KeyError:
        raise HTTPException(
            status_code=404, detail=f"unknown provider: {provider_id}"
        )


def _provider_view(
    session: Session, registry: ProviderRegistry, provider_id: str
) -> dict:
    """Live health + stored metadata, merged. The health check
    runs now (it is cheap for local disk); the stored row supplies
    last-seen / last-scan / quota history."""
    adapter = _resolve_adapter(registry, provider_id)
    health = adapter.health_check()
    row = session.get(Provider, provider_id)
    stored = row.to_dict() if row is not None else {
        "id": provider_id,
        "name": adapter.name,
        "type": adapter.provider_type,
        "remote_name": None,
        "status": ProviderStatus.UNKNOWN.value,
        "enabled": True,
        "last_health_check": None,
        "last_seen_online": None,
        "last_successful_scan": None,
        "total_bytes": None,
        "used_bytes": None,
        "free_bytes": None,
        "quota_status": None,
        "priority": 0,
        "created_at": None,
        "updated_at": None,
    }
    stored["status"] = health.status.value
    stored["message"] = health.message
    stored["last_checked_at"] = health.last_checked_at
    stored["capabilities"] = adapter.capabilities.to_dict()
    return stored


@router.get("")
def list_providers(
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """All registered providers with live status. Provider
    registration itself is Phase 2 — this lists what the registry
    already knows (today: local HDD only)."""
    return {
        "providers": [
            _provider_view(session, registry, adapter.provider_id)
            for adapter in registry.all()
        ]
    }


@router.get("/{provider_id}")
def get_provider(
    provider_id: str,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    return _provider_view(session, registry, provider_id)


@router.get("/{provider_id}/availability")
def get_availability(
    provider_id: str,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Availability + freshness for one provider. The status here
    is the STORED status (as of ``last_health_check``) — use
    ``POST /health-check`` for a live refresh. Stale metadata is
    labelled stale; it is never presented as fresh."""
    _resolve_adapter(registry, provider_id)
    summary = avail.provider_summary(session, provider_id)
    summary["as_of"] = summary["last_health_check"]
    return summary


@router.post("/{provider_id}/health-check")
def health_check(
    provider_id: str,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """On-demand health refresh. A provider that just came back
    online is reconciled incrementally before the response returns,
    so the index matches the disk again."""
    _resolve_adapter(registry, provider_id)
    refreshed = avail.refresh_provider_status(
        session,
        registry,
        provider_id=provider_id,
        reconcile_on_reconnect=True,
    )[0]
    return refreshed


@router.post("/{provider_id}/reconcile")
def reconcile(
    provider_id: str,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Reconnect and incremental reconciliation. While the provider
    is still offline this is a 503: reconciliation needs a live
    provider, and a 200 would pretend otherwise."""
    _resolve_adapter(registry, provider_id)
    summary = avail.reconcile_provider(session, registry, provider_id)
    if summary["status"] != ProviderStatus.ONLINE.value:
        raise HTTPException(
            status_code=503,
            detail=(
                f"provider {provider_id} is {summary['status']}: "
                "reconciliation needs it online"
            ),
        )
    return summary


@router.post("/connect")
def connect_provider(
    req: ConnectProviderRequest,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Connect a new cloud provider (MEGA, Telegram) directly from web UI."""
    ptype = req.type.lower().strip()
    if ptype not in ("mega", "telegram", "gdrive", "webdav"):
        raise HTTPException(
            status_code=400,
            detail="Tipe provider tidak didukung. Pilihan: mega, telegram, gdrive, webdav.",
        )

    short_id = str(uuid.uuid4())[:8]
    provider_id = f"{ptype}-{short_id}"

    if ptype == "mega":
        if not req.email or not req.password:
            raise HTTPException(
                status_code=400,
                detail="Email dan password akun MEGA wajib diisi.",
            )
        adapter = MegaAdapter(
            provider_id=provider_id,
            name=req.name,
            email=req.email.strip(),
            password=req.password,
        )
        cred_dict = {
            "id": provider_id,
            "type": "mega",
            "name": req.name,
            "email": req.email.strip(),
            "password": req.password,
        }
    elif ptype == "telegram":
        if not req.bot_token or not req.chat_id:
            raise HTTPException(
                status_code=400,
                detail="Bot Token dan Chat ID Telegram wajib diisi.",
            )
        adapter = TelegramAdapter(
            provider_id=provider_id,
            name=req.name,
            bot_token=req.bot_token.strip(),
            chat_id=req.chat_id.strip(),
        )
        cred_dict = {
            "id": provider_id,
            "type": "telegram",
            "name": req.name,
            "bot_token": req.bot_token.strip(),
            "chat_id": req.chat_id.strip(),
        }
    elif ptype == "gdrive":
        if not req.refresh_token and not req.access_token:
            raise HTTPException(
                status_code=400,
                detail="Kredensial Google Drive (refresh_token atau access_token) wajib diisi.",
            )
        adapter = GoogleDriveAdapter(
            provider_id=provider_id,
            name=req.name,
            client_id=req.client_id or "",
            client_secret=req.client_secret or "",
            refresh_token=req.refresh_token or "",
            access_token=req.access_token or "",
        )
        cred_dict = {
            "id": provider_id,
            "type": "gdrive",
            "name": req.name,
            "client_id": req.client_id or "",
            "client_secret": req.client_secret or "",
            "refresh_token": req.refresh_token or "",
            "access_token": req.access_token or "",
        }
    elif ptype == "webdav":
        if not req.url:
            raise HTTPException(
                status_code=400,
                detail="URL server WebDAV wajib diisi.",
            )
        adapter = WebDAVAdapter(
            provider_id=provider_id,
            name=req.name,
            url=req.url.strip(),
            username=req.username or "",
            password=req.password or "",
        )
        cred_dict = {
            "id": provider_id,
            "type": "webdav",
            "name": req.name,
            "url": req.url.strip(),
            "username": req.username or "",
            "password": req.password or "",
        }

    # Verify live connection
    health = adapter.connect()
    if health.status in (ProviderStatus.OFFLINE, ProviderStatus.AUTH_REQUIRED):
        raise HTTPException(
            status_code=400,
            detail=f"Gagal verifikasi kredensial: {health.message}",
        )

    now = datetime.now(timezone.utc).isoformat()
    usage = adapter.disk_usage()

    # Save provider row in DB
    row = Provider(
        id=provider_id,
        name=req.name,
        type=ptype,
        remote_name=None,
        status=health.status.value,
        enabled=True,
        last_health_check=now,
        last_seen_online=now,
        last_successful_scan=None,
        total_bytes=usage.total_bytes,
        used_bytes=usage.used_bytes,
        free_bytes=usage.free_bytes,
        quota_status="ok",
        priority=0,
        created_at=now,
        updated_at=now,
    )
    session.add(row)

    # Save credentials into settings table
    session.merge(
        Setting(
            key=f"provider_config:{provider_id}",
            value=json.dumps(cred_dict),
            updated_at=now,
        )
    )
    session.commit()

    # Register into live registry
    registry.register(adapter)

    # Initial reconcile in background / on the fly
    try:
        avail.reconcile_provider(session, registry, provider_id)
    except Exception:
        pass

    return _provider_view(session, registry, provider_id)


@router.delete("/{provider_id}")
def disconnect_provider(
    provider_id: str,
    session: Session = Depends(get_db_session),
    registry: ProviderRegistry = Depends(get_registry_dep),
) -> dict:
    """Disconnect and remove a user-added cloud provider."""
    if provider_id == "local-hdd":
        raise HTTPException(
            status_code=400,
            detail="Penyimpanan lokal Laptop HDD tidak dapat dihapus.",
        )

    if not registry.has(provider_id):
        raise HTTPException(
            status_code=404,
            detail=f"Provider {provider_id} tidak ditemukan.",
        )

    registry.unregister(provider_id)

    # Clean up DB rows
    session.query(Setting).filter(
        Setting.key == f"provider_config:{provider_id}"
    ).delete()
    session.query(Provider).filter(Provider.id == provider_id).delete()
    session.commit()

    return {"deleted": True, "provider_id": provider_id}
