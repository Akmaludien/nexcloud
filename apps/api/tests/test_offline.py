"""Phase 6 tests: offline system — availability detection, offline
metadata cache, reconnection + incremental reconciliation,
interrupted-transfer recovery (retry/cancel, download finalisation),
and the availability surface in /files, /search and /system.

Everything runs against a throwaway database + a throwaway local
root ("offline" here means the root folder is gone, not a real
laptop shutdown). No cloud provider exists; RcloneAdapter stays a
skeleton.
"""

import io
import json
import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import availability as avail
from app import files_service as svc
from app.db.models import AuditLog, File, Transfer
from app.indexer import scan_provider
from app.storage import LocalAdapter, ProviderRegistry
from app.storage.base import ProviderStatus
from app.storage.errors import ProviderError


def _write(root, rel, data: bytes):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


@pytest.fixture()
def offline_client(tmp_db, tmp_root, monkeypatch):
    """TestClient whose registry points at a real throwaway root.
    The periodic monitor is disabled (interval 0) so no background
    pass can interfere with assertions."""
    from app.main import create_app

    monkeypatch.setenv("NEXCLOUD_HEALTH_CHECK_INTERVAL_SECONDS", "0")
    app = create_app()
    registry = ProviderRegistry()
    registry.register(LocalAdapter(root=tmp_root))
    with TestClient(app) as c:
        # Lifespan already ran with the default registry — swap in
        # the throwaway-root one (same pattern as test_search_api).
        app.state.provider_registry = registry
        from tests.conftest import authenticate_test_client

        yield authenticate_test_client(c)


def _index_via_api(client, provider_id="local-hdd"):
    r = client.post(
        "/api/v1/search/reindex", json={"provider_id": provider_id}
    )
    assert r.status_code == 200
    return r.json()


def _file_id_of(client, name):
    r = client.get("/api/v1/files")
    assert r.status_code == 200
    for item in r.json()["items"]:
        if item["name"] == name:
            return item["id"]
    raise AssertionError(f"no indexed file named {name!r}")


# -- availability detection ------------------------------------------------


def test_offline_detected_by_health_check(db_session, tmp_root):
    """Root deleted -> health refresh reports OFFLINE, keeps the
    old last_seen_online, marks rows OFFLINE+STALE, audits the
    transition exactly once (a second refresh adds no audit spam)."""
    adapter = LocalAdapter(root=tmp_root)
    _write(tmp_root, "a.txt", b"hello")
    scan_provider(adapter, db_session, full=False)
    row = db_session.query(File).one()
    assert row.availability_status == "available"
    assert row.metadata_freshness == "fresh"
    provider_before = avail.provider_summary(db_session, "local-hdd")
    assert provider_before["status"] == "online"
    assert provider_before["last_seen_online"] is not None

    shutil.rmtree(tmp_root)
    registry = ProviderRegistry()
    registry.register(LocalAdapter(root=tmp_root))
    summaries = avail.refresh_provider_status(db_session, registry)
    assert summaries[0]["status"] == "offline"
    # last_seen_online is history — it must NOT advance (or clear)
    # while the provider is offline.
    assert (
        summaries[0]["last_seen_online"]
        == provider_before["last_seen_online"]
    )
    row = db_session.query(File).one()
    assert row.availability_status == "offline"
    assert row.metadata_freshness == "stale"

    changes = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "provider_status_changed")
        .all()
    )
    assert len(changes) == 1
    details = json.loads(changes[0].details)
    assert details["from"] == "online"
    assert details["to"] == "offline"

    # A second refresh while still offline: same status, no new
    # audit row (transitions only, not polls).
    avail.refresh_provider_status(db_session, registry)
    assert (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "provider_status_changed")
        .count()
        == 1
    )


def test_metadata_readable_while_offline_with_stale_marker(
    offline_client, tmp_root
):
    """Cached metadata stays visible while the provider is offline
    — labelled stale/offline everywhere, never as fresh data."""
    _write(tmp_root, "laporan.txt", b"isi laporan")
    _index_via_api(offline_client)

    shutil.rmtree(tmp_root)
    r = offline_client.post("/api/v1/providers/local-hdd/health-check")
    assert r.status_code == 200
    assert r.json()["status"] == "offline"
    assert r.json()["reconnected"] is False

    r = offline_client.get("/api/v1/files")
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert item["availability_status"] == "offline"
    assert item["metadata_freshness"] == "stale"
    assert body["providers"][0]["status"] == "offline"
    assert body["providers"][0]["files_offline"] == 1
    assert body["providers"][0]["files_stale"] == 1

    r = offline_client.get("/api/v1/search", params={"q": "laporan"})
    assert r.status_code == 200
    assert r.json()["count"] == 1
    assert r.json()["results"][0]["availability_status"] == "offline"
    assert r.json()["providers"][0]["status"] == "offline"

    r = offline_client.get("/api/v1/providers/local-hdd/availability")
    assert r.status_code == 200
    assert r.json()["status"] == "offline"
    assert r.json()["files_offline"] == 1
    assert r.json()["files_stale"] == 1
    assert r.json()["last_seen_online"] is not None

    r = offline_client.get("/api/v1/files/" + _file_id_of(offline_client, "laporan.txt"))
    assert r.status_code == 200
    assert r.json()["provider_status"] == "offline"


def test_writes_to_offline_provider_rejected_503(
    offline_client, tmp_root
):
    """Every mutation against an offline provider is an explicit
    503 — upload (auto + manual), rename, delete, create folder,
    download. Nothing fails silently."""
    _write(tmp_root, "a.txt", b"data")
    _index_via_api(offline_client)
    file_id = _file_id_of(offline_client, "a.txt")

    shutil.rmtree(tmp_root)
    offline_client.post("/api/v1/providers/local-hdd/health-check")

    r = offline_client.post(
        "/api/v1/files/upload",
        data={"path": "baru.txt"},
        files={"file": ("baru.txt", io.BytesIO(b"x"))},
    )
    assert r.status_code == 503
    r = offline_client.post(
        "/api/v1/files/upload",
        data={"provider_id": "local-hdd", "path": "baru.txt"},
        files={"file": ("baru.txt", io.BytesIO(b"x"))},
    )
    assert r.status_code == 503
    r = offline_client.post(
        f"/api/v1/files/{file_id}/rename", json={"name": "b.txt"}
    )
    assert r.status_code == 503
    r = offline_client.request(
        "DELETE", f"/api/v1/files/{file_id}", json={"confirm": True}
    )
    assert r.status_code == 503
    r = offline_client.post(
        "/api/v1/files/folders",
        json={"provider_id": "local-hdd", "path": "baru"},
    )
    assert r.status_code == 503
    r = offline_client.get(f"/api/v1/files/{file_id}/download")
    assert r.status_code == 503
    # The file is still indexed (cached, offline) — not deleted by
    # the rejected writes.
    r = offline_client.get("/api/v1/files")
    assert r.json()["total"] == 1


# -- reconnection + reconciliation -----------------------------------------


def test_reconnect_reconciles_incrementally(offline_client, tmp_root):
    """Root back with changed/deleted/new files -> reconcile flips
    the provider online and the incremental scan fixes the index:
    changed file updated, deleted file MISSING, new file indexed."""
    _write(tmp_root, "a.txt", b"v1")
    _write(tmp_root, "b.txt", b"keep?")
    _index_via_api(offline_client)
    old_a = _file_id_of(offline_client, "a.txt")

    shutil.rmtree(tmp_root)
    offline_client.post("/api/v1/providers/local-hdd/health-check")

    tmp_root.mkdir()
    _write(tmp_root, "a.txt", b"v2-longer")
    _write(tmp_root, "c.txt", b"brand new")
    # b.txt is gone while offline.

    r = offline_client.post("/api/v1/providers/local-hdd/reconcile")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "online"
    assert body["reconnected"] is True
    report = body["scan_report"]
    assert report["status"] == "completed"
    assert report["files_updated"] == 1
    assert report["files_missing"] == 1
    assert report["files_new"] == 1

    r = offline_client.get("/api/v1/files")
    items = {item["name"]: item for item in r.json()["items"]}
    assert items["a.txt"]["id"] == old_a  # local identity is the path
    assert items["a.txt"]["availability_status"] == "available"
    assert items["a.txt"]["metadata_freshness"] == "fresh"
    assert items["a.txt"]["size_bytes"] == 9
    assert items["b.txt"]["availability_status"] == "missing"
    assert items["b.txt"]["metadata_freshness"] == "stale"
    assert items["c.txt"]["availability_status"] == "available"
    assert r.json()["providers"][0]["status"] == "online"


def test_reconcile_while_offline_is_503(offline_client, tmp_root):
    _write(tmp_root, "a.txt", b"data")
    _index_via_api(offline_client)
    shutil.rmtree(tmp_root)
    offline_client.post("/api/v1/providers/local-hdd/health-check")
    r = offline_client.post("/api/v1/providers/local-hdd/reconcile")
    assert r.status_code == 503
    assert "offline" in r.json()["detail"]


def test_health_check_reconciles_on_reconnect(offline_client, tmp_root):
    """POST /health-check is itself a reconnect path: coming back
    online reconciles incrementally before the response returns."""
    _write(tmp_root, "a.txt", b"v1")
    _index_via_api(offline_client)
    shutil.rmtree(tmp_root)
    offline_client.post("/api/v1/providers/local-hdd/health-check")
    tmp_root.mkdir()
    _write(tmp_root, "a.txt", b"v2-changed")
    r = offline_client.post("/api/v1/providers/local-hdd/health-check")
    assert r.status_code == 200
    assert r.json()["status"] == "online"
    assert r.json()["reconnected"] is True
    assert r.json()["scan_report"]["files_updated"] == 1


# -- interrupted transfers ---------------------------------------------------


def test_startup_recovers_interrupted_transfers(db_session):
    """Transfers stuck in pending/in_progress at startup become
    interrupted (never completed); finished rows are untouched."""
    from datetime import datetime, timezone

    from app.db.models import Transfer, new_uuid

    now = datetime.now(timezone.utc).isoformat()
    stuck = []
    for status in ("in_progress", "pending"):
        row = Transfer(
            id=new_uuid(),
            source_provider_id="local-hdd",
            destination_provider_id="local-hdd",
            transfer_type="upload",
            status=status,
            bytes_transferred=3,
            total_bytes=10,
            created_at=now,
            updated_at=now,
        )
        db_session.add(row)
        stuck.append(row.id)
    done = Transfer(
        id=new_uuid(),
        source_provider_id="local-hdd",
        destination_provider_id="local-hdd",
        transfer_type="upload",
        status="completed",
        bytes_transferred=10,
        total_bytes=10,
        created_at=now,
        updated_at=now,
    )
    db_session.add(done)
    db_session.commit()

    recovered = avail.recover_interrupted_transfers(db_session)
    assert sorted(recovered) == sorted(stuck)
    for transfer_id in stuck:
        row = db_session.get(Transfer, transfer_id)
        assert row.status == "interrupted"
        assert "never verified" in (row.error_message or "")
    assert db_session.get(Transfer, done.id).status == "completed"
    assert (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "transfer_interrupted")
        .count()
        == 2
    )
    # Second call: nothing left to recover.
    assert avail.recover_interrupted_transfers(db_session) == []


def test_download_finalize_marks_interrupted_not_completed(
    db_session, tmp_root, local_adapter
):
    """A download whose stream ends early is interrupted with the
    bytes actually served — never completed. Finalise is idempotent."""
    _write(tmp_root, "a.txt", b"0123456789")
    scan_provider(local_adapter, db_session, full=False)
    row = db_session.query(File).one()

    transfer = svc.record_download(db_session, row, bytes_served=10)
    assert transfer.status == "in_progress"
    assert transfer.bytes_transferred == 0

    svc.finalize_download(
        db_session, transfer, bytes_served=4, completed=False
    )
    assert transfer.status == "interrupted"
    assert transfer.bytes_transferred == 4
    assert "interrupted" in (transfer.error_message or "")
    # Idempotent: a second finalise keeps the first outcome.
    svc.finalize_download(
        db_session, transfer, bytes_served=10, completed=True
    )
    assert transfer.status == "interrupted"
    assert transfer.bytes_transferred == 4

    transfer2 = svc.record_download(db_session, row, bytes_served=10)
    svc.finalize_download(
        db_session, transfer2, bytes_served=10, completed=True
    )
    assert transfer2.status == "completed"
    assert transfer2.verification_status == "verified"


def test_download_full_and_range_resume_via_api(offline_client, tmp_root):
    """Full download completes; a Range request resumes the tail
    (206) — the Phase 6 download-resume path."""
    _write(tmp_root, "a.txt", b"0123456789")
    _index_via_api(offline_client)
    file_id = _file_id_of(offline_client, "a.txt")

    r = offline_client.get(f"/api/v1/files/{file_id}/download")
    assert r.status_code == 200
    assert r.content == b"0123456789"
    r = offline_client.get(
        f"/api/v1/files/{file_id}/download",
        headers={"Range": "bytes=5-"},
    )
    assert r.status_code == 206
    assert r.content == b"56789"
    assert r.headers["Content-Range"] == "bytes 5-9/10"

    r = offline_client.get(
        "/api/v1/transfers",
        params={"transfer_type": "download"},
    )
    assert r.status_code == 200
    assert r.json()["total"] == 2
    assert all(
        item["status"] == "completed" for item in r.json()["items"]
    )
    assert all(
        item["bytes_transferred"] > 0 for item in r.json()["items"]
    )


def test_upload_failure_recorded_failed_no_partial_file(
    db_session, tmp_root
):
    """An upload whose adapter fails mid-write is a failed
    transfer, creates no index row, and leaves no partial file."""

    class FailingAdapter(LocalAdapter):
        def upload(self, rel_path, stream, size=None):
            raise ProviderError("disk went away mid-upload")

    registry = ProviderRegistry()
    registry.register(FailingAdapter(root=tmp_root))
    with pytest.raises(Exception) as excinfo:
        svc.upload_file(
            db_session, registry, provider_id="local-hdd",
            rel_path="x.txt", stream=io.BytesIO(b"data"),
        )
    assert excinfo.value.status_code == 502
    transfers = db_session.query(Transfer).all()
    assert len(transfers) == 1
    assert transfers[0].status == "failed"
    assert "disk went away" in (transfers[0].error_message or "")
    assert db_session.query(File).count() == 0
    assert not (tmp_root / "x.txt").exists()
    assert list(tmp_root.iterdir()) == []


# -- retry / cancel ----------------------------------------------------------


class FlakyAdapter(LocalAdapter):
    """Fails the first rename, then behaves like a normal local
    adapter — a deterministic stand-in for a transfer that fails
    once and can succeed on retry."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rename_failures_left = 1

    def rename(self, src_rel, dst_rel):
        if self.rename_failures_left > 0:
            self.rename_failures_left -= 1
            raise ProviderError("simulated rename failure")
        return super().rename(src_rel, dst_rel)


def test_retry_rename_succeeds_after_failure(offline_client, tmp_root):
    """A failed rename can be retried: the retry is a fresh attempt
    with its own transfer row; the failed row stays failed."""
    # Swap the flaky adapter in (same provider id, same root).
    flaky = FlakyAdapter(root=tmp_root)
    registry = ProviderRegistry()
    registry.register(flaky)
    offline_client.app.state.provider_registry = registry

    _write(tmp_root, "a.txt", b"data")
    _index_via_api(offline_client)
    file_id = _file_id_of(offline_client, "a.txt")

    r = offline_client.post(
        f"/api/v1/files/{file_id}/rename", json={"name": "b.txt"}
    )
    assert r.status_code == 502
    r = offline_client.get(
        "/api/v1/transfers",
        params={"status": "failed", "transfer_type": "rename"},
    )
    assert r.json()["total"] == 1
    failed = r.json()["items"][0]
    assert json.loads(failed["retry_payload"]) == {"new_name": "b.txt"}

    r = offline_client.post(f"/api/v1/transfers/{failed['id']}/retry")
    assert r.status_code == 200
    body = r.json()
    assert body["retried_transfer"]["id"] == failed["id"]
    assert body["result"]["name"] == "b.txt"
    assert body["result"]["id"] == file_id  # UUID stable across rename
    assert body["transfer_id"] is not None
    assert body["transfer_id"] != failed["id"]

    # The failed row is untouched history; the retry completed.
    r = offline_client.get(f"/api/v1/transfers/{failed['id']}")
    assert r.json()["status"] == "failed"
    r = offline_client.get(f"/api/v1/transfers/{body['transfer_id']}")
    assert r.json()["status"] == "completed"
    # A completed transfer cannot be retried again.
    r = offline_client.post(
        f"/api/v1/transfers/{body['transfer_id']}/retry"
    )
    assert r.status_code == 409


def test_retry_upload_is_409_explicit(offline_client, tmp_root):
    """A failed upload cannot be retried server-side — the bytes
    were never stored. The error must say so, not pretend."""
    r = offline_client.post(
        "/api/v1/files/upload",
        data={
            "path": "a.txt",
            "checksum": "0" * 64,  # wrong on purpose
        },
        files={"file": ("a.txt", io.BytesIO(b"data"))},
    )
    assert r.status_code == 422
    r = offline_client.get(
        "/api/v1/transfers",
        params={"status": "failed", "transfer_type": "upload"},
    )
    assert r.json()["total"] == 1
    failed_id = r.json()["items"][0]["id"]
    r = offline_client.post(f"/api/v1/transfers/{failed_id}/retry")
    assert r.status_code == 409
    assert "cannot be retried" in r.json()["detail"]


def test_retry_unknown_transfer_is_404(offline_client):
    r = offline_client.post("/api/v1/transfers/nope/retry")
    assert r.status_code == 404


def test_cancel_transfer_states(client, db_session):
    """Pending/paused rows cancel; anything else is a 409 with
    the reason spelled out."""
    from datetime import datetime, timezone

    from app.db.models import Transfer, new_uuid

    now = datetime.now(timezone.utc).isoformat()

    def _insert(status):
        row = Transfer(
            id=new_uuid(),
            source_provider_id="local-hdd",
            destination_provider_id="local-hdd",
            transfer_type="copy",
            status=status,
            bytes_transferred=0,
            total_bytes=1,
            created_at=now,
            updated_at=now,
        )
        db_session.add(row)
        db_session.commit()
        return row.id

    pending_id = _insert("pending")
    r = client.post(f"/api/v1/transfers/{pending_id}/cancel")
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"
    r = client.post(f"/api/v1/transfers/{pending_id}/cancel")
    assert r.status_code == 409

    done_id = _insert("completed")
    r = client.post(f"/api/v1/transfers/{done_id}/cancel")
    assert r.status_code == 409

    running_id = _insert("in_progress")
    r = client.post(f"/api/v1/transfers/{running_id}/cancel")
    assert r.status_code == 409
    assert "synchronously" in r.json()["detail"]

    r = client.post("/api/v1/transfers/nope/cancel")
    assert r.status_code == 404


# -- metadata status + provider endpoints ------------------------------------


def test_metadata_status_endpoint(offline_client, tmp_root):
    _write(tmp_root, "a.txt", b"1")
    _write(tmp_root, "b.txt", b"22")
    _index_via_api(offline_client)
    r = offline_client.get("/api/v1/system/metadata-status")
    assert r.status_code == 200
    body = r.json()
    assert body["totals"]["files_total"] == 2
    assert body["totals"]["files_fresh"] == 2
    assert body["totals"]["files_available"] == 2
    assert body["totals"]["files_stale"] == 0
    assert body["providers"][0]["provider_id"] == "local-hdd"
    assert body["providers"][0]["status"] == "online"

    shutil.rmtree(tmp_root)
    offline_client.post("/api/v1/providers/local-hdd/health-check")
    r = offline_client.get("/api/v1/system/metadata-status")
    body = r.json()
    assert body["totals"]["files_total"] == 2
    assert body["totals"]["files_fresh"] == 0
    assert body["totals"]["files_stale"] == 2
    assert body["totals"]["files_offline"] == 2
    assert body["totals"]["files_available"] == 0
    assert body["providers"][0]["status"] == "offline"


def test_providers_endpoints(offline_client, tmp_root):
    _write(tmp_root, "a.txt", b"1")
    _index_via_api(offline_client)
    r = offline_client.get("/api/v1/providers")
    assert r.status_code == 200
    providers = r.json()["providers"]
    assert len(providers) == 1
    provider = providers[0]
    assert provider["id"] == "local-hdd"
    assert provider["status"] == "online"
    assert provider["last_seen_online"] is not None
    assert provider["capabilities"]["supports_upload"] is True

    r = offline_client.get("/api/v1/providers/local-hdd")
    assert r.status_code == 200
    assert r.json()["id"] == "local-hdd"

    for path in (
        "/api/v1/providers/nope",
        "/api/v1/providers/nope/availability",
    ):
        assert offline_client.get(path).status_code == 404
    for path in (
        "/api/v1/providers/nope/health-check",
        "/api/v1/providers/nope/reconcile",
    ):
        assert offline_client.post(path).status_code == 404


def test_health_includes_live_provider_statuses(offline_client):
    r = offline_client.get("/api/v1/system/health")
    assert r.status_code == 200
    assert r.json()["providers"][0]["provider_id"] == "local-hdd"
    assert r.json()["providers"][0]["status"] in ("online", "offline", "unknown")


# -- migration v2 -> v3 -------------------------------------------------------


def test_migration_v2_to_v3_adds_retry_payload(tmp_db):
    """A genuine v2 database (transfers WITHOUT retry_payload,
    schema_version=2) upgrades to v3 non-destructively: the column
    appears, existing rows survive with NULL payload, and a second
    migrate() is a no-op."""
    from app.database import db_status, init_db
    from app.db.migrations import migrate

    init_db()
    with sqlite3.connect(tmp_db) as conn:
        conn.execute(
            "CREATE TABLE transfers ("
            " id TEXT PRIMARY KEY,"
            " source_provider_id TEXT NOT NULL,"
            " destination_provider_id TEXT,"
            " source_file_id TEXT,"
            " destination_file_id TEXT,"
            " transfer_type TEXT NOT NULL,"
            " status TEXT NOT NULL,"
            " bytes_transferred INTEGER NOT NULL,"
            " total_bytes INTEGER,"
            " verification_status TEXT,"
            " error_message TEXT,"
            " created_at TEXT NOT NULL,"
            " updated_at TEXT NOT NULL"
            ")"
        )
        conn.execute(
            "INSERT INTO transfers (id, source_provider_id,"
            " transfer_type, status, bytes_transferred, created_at,"
            " updated_at) VALUES ('t1', 'local-hdd', 'upload',"
            " 'failed', 3, '2026-11-06T00:00:00+00:00',"
            " '2026-11-06T00:00:00+00:00')"
        )
        conn.execute(
            "UPDATE meta SET value = '2' WHERE key = 'schema_version'"
        )
    assert db_status()["schema_version"] == 2

    assert migrate() == 3
    assert db_status()["schema_version"] == 3
    with sqlite3.connect(tmp_db) as conn:
        cols = [
            row[1]
            for row in conn.execute("PRAGMA table_info(transfers)")
        ]
        assert "retry_payload" in cols
        row = conn.execute(
            "SELECT status, retry_payload FROM transfers WHERE id = 't1'"
        ).fetchone()
    assert row == ("failed", None)
    assert migrate() == 3
