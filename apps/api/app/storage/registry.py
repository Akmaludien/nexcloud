"""Provider registry (Phase 1 and Phase 2).

Holds the adapters the backend knows about, by provider id.
Phase 1 registers the local HDD.
Phase 2 registers native cloud providers (MEGA, Telegram, etc.) directly
from credentials stored in SQLite settings without requiring Rclone.

Health monitoring: health_check_all never raises for one bad
provider: it reports that provider as UNKNOWN and keeps the rest.
"""

from __future__ import annotations

from ..config import (
    get_local_storage_auto_create,
    get_local_storage_name,
    get_local_storage_root,
)
from .base import ProviderHealth, ProviderStatus, StorageAdapter, _now_iso
from .local import LocalAdapter


class ProviderRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, StorageAdapter] = {}

    def register(self, adapter: StorageAdapter) -> None:
        if adapter.provider_id in self._adapters:
            raise ValueError(
                f"provider {adapter.provider_id!r} is already registered"
            )
        self._adapters[adapter.provider_id] = adapter

    def unregister(self, provider_id: str) -> None:
        if provider_id in self._adapters:
            adapter = self._adapters.pop(provider_id)
            try:
                adapter.disconnect()
            except Exception:
                pass

    def has(self, provider_id: str) -> bool:
        return provider_id in self._adapters

    def get(self, provider_id: str) -> StorageAdapter:
        return self._adapters[provider_id]

    def all(self) -> list[StorageAdapter]:
        return list(self._adapters.values())

    def health_check_all(self) -> list[ProviderHealth]:
        results: list[ProviderHealth] = []
        for adapter in self._adapters.values():
            try:
                results.append(adapter.health_check())
            except Exception as exc:  # noqa: BLE001
                results.append(
                    ProviderHealth(
                        provider_id=adapter.provider_id,
                        status=ProviderStatus.UNKNOWN,
                        message=f"health check raised: {exc}",
                        last_checked_at=_now_iso(),
                    )
                )
        return results

    def summaries(self) -> list[dict]:
        """Provider list for GET /system/capabilities."""
        by_id = {h.provider_id: h for h in self.health_check_all()}
        out: list[dict] = []
        for adapter in self._adapters.values():
            health = by_id.get(
                adapter.provider_id,
                ProviderHealth(
                    provider_id=adapter.provider_id,
                    status=ProviderStatus.UNKNOWN,
                    message="Pemeriksaan status belum dijalankan",
                    last_checked_at=_now_iso(),
                ),
            )
            out.append(
                {
                    "id": adapter.provider_id,
                    "type": adapter.provider_type,
                    "name": adapter.name,
                    "status": health.status.value,
                    "message": health.message,
                    "capabilities": adapter.capabilities.to_dict(),
                }
            )
        return out


def build_default_registry() -> ProviderRegistry:
    """Registry for the running app: local HDD adapter plus persisted cloud accounts."""
    registry = ProviderRegistry()
    registry.register(
        LocalAdapter(
            root=get_local_storage_root(),
            name=get_local_storage_name(),
            auto_create_root=get_local_storage_auto_create(),
        )
    )
    return registry


def load_persisted_providers(registry: ProviderRegistry) -> None:
    """Load and register all cloud providers configured by the user from SQLite."""
    import json
    from ..db.session import get_session
    from ..db.models import Setting
    from .gdrive import GoogleDriveAdapter
    from .mega import MegaAdapter
    from .telegram import TelegramAdapter
    from .webdav import WebDAVAdapter

    session = get_session()
    try:
        settings = (
            session.query(Setting)
            .filter(Setting.key.like("provider_config:%"))
            .all()
        )
        for s in settings:
            try:
                data = json.loads(s.value)
                pid = data.get("id")
                ptype = data.get("type")
                name = data.get("name", pid)
                if not pid or registry.has(pid):
                    continue
                if ptype == "mega":
                    adapter = MegaAdapter(
                        provider_id=pid,
                        name=name,
                        email=data.get("email", ""),
                        password=data.get("password", ""),
                    )
                    registry.register(adapter)
                elif ptype == "telegram":
                    adapter = TelegramAdapter(
                        provider_id=pid,
                        name=name,
                        bot_token=data.get("bot_token", ""),
                        chat_id=data.get("chat_id", ""),
                    )
                    registry.register(adapter)
                elif ptype == "gdrive":
                    adapter = GoogleDriveAdapter(
                        provider_id=pid,
                        name=name,
                        client_id=data.get("client_id", ""),
                        client_secret=data.get("client_secret", ""),
                        refresh_token=data.get("refresh_token", ""),
                        access_token=data.get("access_token", ""),
                    )
                    registry.register(adapter)
                elif ptype == "webdav":
                    adapter = WebDAVAdapter(
                        provider_id=pid,
                        name=name,
                        url=data.get("url", ""),
                        username=data.get("username", ""),
                        password=data.get("password", ""),
                    )
                    registry.register(adapter)
            except Exception as ex:
                print(f"[nexcloud] gagal memuat provider {s.key}: {ex}")
    except Exception as exc:
        print(f"[nexcloud] load_persisted_providers error: {exc}")
    finally:
        session.close()
