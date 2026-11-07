"""Phase 5 tests: distributed routing (automatic + manual override).

Engine tests run against a hand-built registry (real LocalAdapter +
fake adapters for offline / unknown-capacity / limited-capacity
providers) on a throwaway database. API tests run over HTTP with the
same throwaway-root fixtures as Phase 4. No cloud provider exists —
routing over a provider that is not registered is rejected, never
simulated. One file = one provider: no test ever expects a file to
land on two providers.
"""

import json

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.db.models import AuditLog, File
from app.routing import (
    decide_upload_target,
    get_routing_rules,
    set_routing_rules,
)
from app.storage import (
    Capability,
    DiskUsage,
    LocalAdapter,
    ProviderHealth,
    ProviderStatus,
    ProviderRegistry,
    StorageAdapter,
)
from app.storage.base import _now_iso
from app.storage.errors import ProviderError


class FakeAdapter(StorageAdapter):
    """Minimal adapter double: only health/capacity/capabilities are
    real; every file operation raises (routing never calls them)."""

    provider_type = "fake"

    def __init__(
        self,
        provider_id,
        *,
        status=ProviderStatus.ONLINE,
        free_bytes=900,
        total_bytes=1000,
        max_file_size_bytes=None,
        readonly=False,
        supports_upload=True,
        raise_disk_usage=False,
    ):
        self.provider_id = provider_id
        self.name = f"Fake {provider_id}"
        self._status = status
        self._free = free_bytes
        self._total = total_bytes
        self._max = max_file_size_bytes
        self._readonly = readonly
        self._supports_upload = supports_upload
        self._raise_disk_usage = raise_disk_usage

    @property
    def capabilities(self):
        return Capability(
            supports_upload=self._supports_upload,
            readonly=self._readonly,
            max_file_size_bytes=self._max,
        )

    def connect(self):
        return self.health_check()

    def disconnect(self):
        return None

    def health_check(self):
        return ProviderHealth(
            provider_id=self.provider_id,
            status=self._status,
            message=f"fake provider is {self._status.value}",
            last_checked_at=_now_iso(),
        )

    def disk_usage(self):
        if self._raise_disk_usage:
            raise ProviderError("capacity unknown for this provider")
        return DiskUsage(
            total_bytes=self._total,
            used_bytes=self._total - self._free,
            free_bytes=self._free,
        )

    def list_entries(self, rel_path=""):
        raise NotImplementedError

    def stat(self, rel_path):
        raise NotImplementedError

    def scan(self, rel_path="", since=None):
        raise NotImplementedError

    def upload(self, rel_path, stream, size=None):
        raise NotImplementedError

    def download(self, rel_path):
        raise NotImplementedError

    def create_folder(self, rel_path):
        raise NotImplementedError

    def rename(self, src_rel, dst_rel):
        raise NotImplementedError

    def move(self, src_rel, dst_rel):
        raise NotImplementedError

    def copy(self, src_rel, dst_rel):
        raise NotImplementedError

    def delete(self, rel_path):
        raise NotImplementedError


def _registry(*adapters):
    reg = ProviderRegistry()
    for adapter in adapters:
        reg.register(adapter)
    return reg


def _routing_decisions(db_session):
    db_session.expire_all()
    return (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "routing_decision")
        .all()
    )


# -- engine: automatic -----------------------------------------------------


def test_automatic_selects_online_local(db_session, local_adapter):
    reg = _registry(local_adapter)
    decision = decide_upload_target(db_session, reg, size_bytes=10)
    assert decision.mode == "automatic"
    assert decision.provider_id == "local-hdd"
    assert decision.adapter is local_adapter
    assert "automatic" in decision.reason
    rows = _routing_decisions(db_session)
    assert len(rows) == 1
    details = json.loads(rows[0].details)
    assert details["mode"] == "automatic"
    assert details["candidates"][0]["provider_id"] == "local-hdd"
    assert details["candidates"][0]["eligible"] is True


def test_automatic_offline_only_is_503_and_logged(db_session):
    reg = _registry(FakeAdapter("off-1", status=ProviderStatus.OFFLINE))
    with pytest.raises(HTTPException) as excinfo:
        decide_upload_target(db_session, reg, size_bytes=10)
    assert excinfo.value.status_code == 503
    assert "no eligible provider" in excinfo.value.detail
    assert "off-1" in excinfo.value.detail
    rows = _routing_decisions(db_session)
    assert len(rows) == 1
    assert rows[0].resource_id is None  # no provider was chosen
    details = json.loads(rows[0].details)
    assert details["candidates"][0]["eligible"] is False


def test_automatic_skips_unknown_capacity(db_session, local_adapter):
    unknown = FakeAdapter("cloud-x", raise_disk_usage=True)
    reg = _registry(unknown, local_adapter)
    decision = decide_upload_target(db_session, reg, size_bytes=10)
    assert decision.provider_id == "local-hdd"
    by_id = {c.provider_id: c for c in decision.candidates}
    assert by_id["cloud-x"].eligible is False
    assert any(
        "unknown" in r for r in by_id["cloud-x"].reasons
    ), by_id["cloud-x"].reasons


def test_automatic_unknown_capacity_only_is_503(db_session):
    reg = _registry(FakeAdapter("cloud-x", raise_disk_usage=True))
    with pytest.raises(HTTPException) as excinfo:
        decide_upload_target(db_session, reg, size_bytes=10)
    assert excinfo.value.status_code == 503
    assert "unknown" in excinfo.value.detail


def test_automatic_prefers_higher_priority(db_session):
    low = FakeAdapter("low", free_bytes=900, total_bytes=1000)
    high = FakeAdapter("high", free_bytes=100, total_bytes=1000)
    reg = _registry(low, high)
    set_routing_rules(
        db_session, reg, default_provider_id=None,
        default_provider_id_set=False, min_free_bytes=None,
        provider_priorities={"high": 5, "low": 0},
    )
    decision = decide_upload_target(db_session, reg, size_bytes=10)
    assert decision.provider_id == "high"


def test_automatic_prefers_emptier_when_priority_ties(db_session):
    fuller = FakeAdapter("fuller", free_bytes=100, total_bytes=1000)
    emptier = FakeAdapter("emptier", free_bytes=900, total_bytes=1000)
    reg = _registry(fuller, emptier)
    decision = decide_upload_target(db_session, reg, size_bytes=10)
    assert decision.provider_id == "emptier"


def test_automatic_default_provider_wins_when_eligible(db_session):
    preferred = FakeAdapter("preferred", free_bytes=100, total_bytes=1000)
    roomy = FakeAdapter("roomy", free_bytes=900, total_bytes=1000)
    reg = _registry(preferred, roomy)
    set_routing_rules(
        db_session, reg, default_provider_id="preferred",
        default_provider_id_set=True, min_free_bytes=None,
        provider_priorities={"roomy": 9},
    )
    decision = decide_upload_target(db_session, reg, size_bytes=10)
    assert decision.provider_id == "preferred"
    assert "default provider" in decision.reason


def test_automatic_default_not_eligible_falls_back(db_session, local_adapter):
    offline = FakeAdapter("off-1", status=ProviderStatus.OFFLINE)
    reg = _registry(offline, local_adapter)
    set_routing_rules(
        db_session, reg, default_provider_id="off-1",
        default_provider_id_set=True, min_free_bytes=None,
        provider_priorities=None,
    )
    decision = decide_upload_target(db_session, reg, size_bytes=10)
    assert decision.provider_id == "local-hdd"
    assert "not eligible" in decision.reason


def test_automatic_insufficient_free_space_is_skipped(db_session):
    small = FakeAdapter("small", free_bytes=100, total_bytes=1000)
    reg = _registry(small)
    with pytest.raises(HTTPException) as excinfo:
        decide_upload_target(db_session, reg, size_bytes=200)
    assert excinfo.value.status_code == 503
    assert "insufficient free space" in excinfo.value.detail
    # A file that fits is fine.
    decision = decide_upload_target(db_session, reg, size_bytes=50)
    assert decision.provider_id == "small"


def test_automatic_min_free_reserve_is_enforced(db_session):
    small = FakeAdapter("small", free_bytes=100, total_bytes=1000)
    reg = _registry(small)
    set_routing_rules(
        db_session, reg, default_provider_id=None,
        default_provider_id_set=False, min_free_bytes=60,
        provider_priorities=None,
    )
    with pytest.raises(HTTPException):
        decide_upload_target(db_session, reg, size_bytes=50)
    decision = decide_upload_target(db_session, reg, size_bytes=40)
    assert decision.provider_id == "small"


def test_automatic_max_file_size_is_respected(db_session):
    capped = FakeAdapter("capped", max_file_size_bytes=100)
    reg = _registry(capped)
    with pytest.raises(HTTPException):
        decide_upload_target(db_session, reg, size_bytes=200)
    decision = decide_upload_target(db_session, reg, size_bytes=100)
    assert decision.provider_id == "capped"


# -- engine: manual override -----------------------------------------------


def test_manual_override_to_local_succeeds(db_session, local_adapter):
    reg = _registry(local_adapter)
    decision = decide_upload_target(
        db_session, reg, size_bytes=10, preferred_provider_id="local-hdd"
    )
    assert decision.mode == "manual"
    assert decision.provider_id == "local-hdd"
    assert "manual override" in decision.reason


def test_manual_override_unknown_provider_is_404(db_session, local_adapter):
    reg = _registry(local_adapter)
    with pytest.raises(HTTPException) as excinfo:
        decide_upload_target(
            db_session, reg, size_bytes=10, preferred_provider_id="nope"
        )
    assert excinfo.value.status_code == 404


def test_manual_override_offline_is_503_no_fallback(
    db_session, local_adapter
):
    offline = FakeAdapter("off-1", status=ProviderStatus.OFFLINE)
    reg = _registry(offline, local_adapter)
    with pytest.raises(HTTPException) as excinfo:
        decide_upload_target(
            db_session, reg, size_bytes=10, preferred_provider_id="off-1"
        )
    assert excinfo.value.status_code == 503
    assert "offline" in excinfo.value.detail
    # No silent fallback: the decision audit shows nothing chosen.
    rows = _routing_decisions(db_session)
    assert len(rows) == 1
    assert rows[0].resource_id is None
    assert json.loads(rows[0].details)["mode"] == "manual"


def test_manual_override_readonly_is_501(db_session):
    ro = FakeAdapter("ro-1", readonly=True)
    reg = _registry(ro)
    with pytest.raises(HTTPException) as excinfo:
        decide_upload_target(
            db_session, reg, size_bytes=10, preferred_provider_id="ro-1"
        )
    assert excinfo.value.status_code == 501


def test_manual_override_unknown_capacity_allowed_but_noted(db_session):
    unknown = FakeAdapter("cloud-x", raise_disk_usage=True)
    reg = _registry(unknown)
    decision = decide_upload_target(
        db_session, reg, size_bytes=10, preferred_provider_id="cloud-x"
    )
    assert decision.provider_id == "cloud-x"
    assert any("unknown" in r for r in decision.candidates[0].reasons)


def test_manual_override_exceeds_max_file_size_is_400(db_session):
    capped = FakeAdapter("capped", max_file_size_bytes=100)
    reg = _registry(capped)
    with pytest.raises(HTTPException) as excinfo:
        decide_upload_target(
            db_session, reg, size_bytes=200, preferred_provider_id="capped"
        )
    assert excinfo.value.status_code == 400
    assert "exceeds provider maximum" in excinfo.value.detail


# -- rules -----------------------------------------------------------------


def test_rules_roundtrip_and_validation(db_session, local_adapter):
    reg = _registry(local_adapter)
    rules = get_routing_rules(db_session, reg)
    assert rules["default_provider_id"] is None
    assert rules["min_free_bytes"] == 0
    assert rules["provider_priorities"] == {"local-hdd": 0}

    updated = set_routing_rules(
        db_session, reg, default_provider_id="local-hdd",
        default_provider_id_set=True, min_free_bytes=1024,
        provider_priorities={"local-hdd": 3},
    )
    assert updated["default_provider_id"] == "local-hdd"
    assert updated["min_free_bytes"] == 1024
    assert updated["provider_priorities"] == {"local-hdd": 3}
    assert get_routing_rules(db_session, reg) == updated

    # Explicit null clears the default.
    cleared = set_routing_rules(
        db_session, reg, default_provider_id=None,
        default_provider_id_set=True, min_free_bytes=None,
        provider_priorities=None,
    )
    assert cleared["default_provider_id"] is None
    assert cleared["min_free_bytes"] == 1024  # untouched

    with pytest.raises(HTTPException) as excinfo:
        set_routing_rules(
            db_session, reg, default_provider_id="nope",
            default_provider_id_set=True, min_free_bytes=None,
            provider_priorities=None,
        )
    assert excinfo.value.status_code == 404
    with pytest.raises(HTTPException) as excinfo:
        set_routing_rules(
            db_session, reg, default_provider_id=None,
            default_provider_id_set=False, min_free_bytes=None,
            provider_priorities={"nope": 1},
        )
    assert excinfo.value.status_code == 404


# -- API: upload through routing + routing endpoints ------------------------


@pytest.fixture()
def routing_client(tmp_db, tmp_root, monkeypatch):
    """TestClient whose registry points at a throwaway root (online)."""
    monkeypatch.setenv("NEXCLOUD_LOCAL_ROOT", str(tmp_root))
    from app.main import create_app

    with TestClient(create_app()) as c:
        from tests.conftest import authenticate_test_client

        yield authenticate_test_client(c)


@pytest.fixture()
def routing_offline_client(tmp_db, tmp_path, monkeypatch):
    """TestClient whose local root does not exist (provider OFFLINE)."""
    missing = tmp_path / "root-does-not-exist"
    monkeypatch.setenv("NEXCLOUD_LOCAL_ROOT", str(missing))
    from app.main import create_app

    with TestClient(create_app()) as c:
        from tests.conftest import authenticate_test_client

        yield authenticate_test_client(c)


def test_upload_without_provider_is_routed_to_local(
    routing_client, db_session, tmp_root
):
    r = routing_client.post(
        "/api/v1/files/upload",
        data={"path": "routed.txt"},
        files={"file": ("routed.txt", b"routed content")},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["provider_id"] == "local-hdd"
    assert (tmp_root / "routed.txt").read_bytes() == b"routed content"
    # One file = one provider: exactly one index row, no replication.
    db_session.expire_all()
    rows = db_session.query(File).filter(File.deleted_at.is_(None)).all()
    assert len(rows) == 1
    assert rows[0].provider_id == "local-hdd"
    decisions = _routing_decisions(db_session)
    assert len(decisions) == 1
    details = json.loads(decisions[0].details)
    assert details["mode"] == "automatic"
    assert details["candidates"][0]["provider_id"] == "local-hdd"


def test_upload_without_provider_offline_is_503(routing_offline_client):
    r = routing_offline_client.post(
        "/api/v1/files/upload",
        data={"path": "a.txt"},
        files={"file": ("a.txt", b"x")},
    )
    assert r.status_code == 503
    assert "no eligible provider" in r.json()["detail"]
    assert "offline" in r.json()["detail"]


def test_preview_decision_endpoint(routing_client, db_session):
    r = routing_client.get(
        "/api/v1/routing/decision", params={"size_bytes": 10}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["provider_id"] == "local-hdd"
    assert body["mode"] == "automatic"
    assert body["preview"] is True
    assert body["size_bytes"] == 10
    assert body["candidates"][0]["provider_id"] == "local-hdd"
    # Previews are routing decisions too — they are logged.
    decisions = _routing_decisions(db_session)
    assert len(decisions) == 1
    assert json.loads(decisions[0].details)["preview"] is True


def test_preview_decision_manual_unknown_is_404(routing_client):
    r = routing_client.get(
        "/api/v1/routing/decision", params={"provider_id": "nope"}
    )
    assert r.status_code == 404


def test_preview_decision_offline_is_503(routing_offline_client):
    r = routing_offline_client.get("/api/v1/routing/decision")
    assert r.status_code == 503
    assert "no eligible provider" in r.json()["detail"]


def test_rules_endpoints(routing_client):
    r = routing_client.get("/api/v1/routing/rules")
    assert r.status_code == 200
    assert r.json() == {
        "default_provider_id": None,
        "min_free_bytes": 0,
        "provider_priorities": {"local-hdd": 0},
    }
    r = routing_client.post(
        "/api/v1/routing/rules",
        json={
            "default_provider_id": "local-hdd",
            "min_free_bytes": 2048,
            "provider_priorities": {"local-hdd": 7},
        },
    )
    assert r.status_code == 200
    assert r.json()["default_provider_id"] == "local-hdd"
    assert r.json()["min_free_bytes"] == 2048
    assert r.json()["provider_priorities"] == {"local-hdd": 7}
    # Validation: negative reserve is a 422, unknown provider a 404.
    r = routing_client.post(
        "/api/v1/routing/rules", json={"min_free_bytes": -1}
    )
    assert r.status_code == 422
    r = routing_client.post(
        "/api/v1/routing/rules",
        json={"default_provider_id": "nope"},
    )
    assert r.status_code == 404
