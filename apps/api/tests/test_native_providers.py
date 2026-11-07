"""Tests for Native Cloud Storage Providers (Phase 2 - No Rclone).

Tests:
- MegaAdapter unit tests (mocked client)
- TelegramAdapter unit tests (mocked httpx)
- API endpoints: POST /api/v1/providers/connect and DELETE /api/v1/providers/{id}
"""

from __future__ import annotations

import io
from unittest.mock import MagicMock, patch

import pytest
from app.storage.base import FileEntry, ProviderStatus
from app.storage.gdrive import GoogleDriveAdapter
from app.storage.mega import MegaAdapter
from app.storage.telegram import TelegramAdapter
from app.storage.webdav import WebDAVAdapter


def test_mega_adapter_health_and_capabilities():
    adapter = MegaAdapter(
        provider_id="mega-test",
        name="Akun Mega 1",
        email="test@example.com",
        password="secretpassword",
    )
    assert adapter.provider_type == "mega"
    assert adapter.capabilities.supports_download is True
    assert adapter.capabilities.supports_upload is True

    # Mock client
    mock_client = MagicMock()
    mock_client.get_user.return_value = {"email": "test@example.com"}
    mock_client.get_storage_space.return_value = {
        "used": 1024 * 1024 * 500,
        "total": 1024 * 1024 * 1024 * 20,
    }

    with patch.object(adapter, "_ensure_connected", return_value=mock_client):
        health = adapter.health_check()
        assert health.status == ProviderStatus.ONLINE

        usage = adapter.disk_usage()
        assert usage.total_bytes == 1024 * 1024 * 1024 * 20
        assert usage.used_bytes == 1024 * 1024 * 500
        assert usage.free_bytes == (1024 * 1024 * 1024 * 20) - (1024 * 1024 * 500)


def test_telegram_adapter_health_and_mocked_upload():
    adapter = TelegramAdapter(
        provider_id="telegram-test",
        name="Telegram Cloud",
        bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
        chat_id="-1001234567890",
    )
    assert adapter.provider_type == "telegram"
    assert adapter.capabilities.supports_streaming is True

    # Test connect mocked
    with patch("httpx.Client") as mock_client_cls:
        mock_http = MagicMock()
        mock_client_cls.return_value.__enter__.return_value = mock_http
        mock_http.get.return_value.json.return_value = {
            "ok": True,
            "result": {"username": "nexcloud_test_bot"},
        }
        health = adapter.connect()
        assert health.status == ProviderStatus.ONLINE

        # Test upload
        mock_http.post.return_value.json.return_value = {
            "ok": True,
            "result": {
                "message_id": 999,
                "document": {"file_id": "tg_doc_file_id_xyz", "file_name": "foto.jpg"},
            },
        }

        entry = adapter.upload("folder/foto.jpg", io.BytesIO(b"data-foto-konten"))
        assert entry.name == "foto.jpg"
        assert entry.rel_path == "folder/foto.jpg"
        assert entry.size_bytes == len(b"data-foto-konten")

        # Test stat and list
        items = adapter.list_entries("folder")
        assert len(items) == 1
        assert items[0].name == "foto.jpg"


def test_api_connect_and_disconnect_provider(client):
    """Test connecting a new cloud provider via POST /api/v1/providers/connect."""
    with patch("app.storage.telegram.TelegramAdapter.connect") as mock_conn:
        mock_conn.return_value = MagicMock(
            status=ProviderStatus.ONLINE,
            message="Terhubung",
            last_checked_at="2026-11-07T00:00:00Z",
        )

        res = client.post(
            "/api/v1/providers/connect",
            json={
                "type": "telegram",
                "name": "Bot Telegram Pribadi",
                "bot_token": "mock-token",
                "chat_id": "mock-chat",
            },
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["type"] == "telegram"
        assert data["name"] == "Bot Telegram Pribadi"
        new_id = data["id"]
        assert new_id.startswith("telegram-")

        # Verify listed in GET /providers
        res_list = client.get("/api/v1/providers")
        assert res_list.status_code == 200
        p_ids = [p["id"] for p in res_list.json()["providers"]]
        assert new_id in p_ids

        # Disconnect provider
        res_del = client.delete(f"/api/v1/providers/{new_id}")
        assert res_del.status_code == 200
        assert res_del.json()["deleted"] is True

        # Verify gone from list
        res_list2 = client.get("/api/v1/providers")
        p_ids2 = [p["id"] for p in res_list2.json()["providers"]]
        assert new_id not in p_ids2


def test_gdrive_adapter_health_and_mocked_upload():
    adapter = GoogleDriveAdapter(
        provider_id="gdrive-test",
        name="Google Drive Pribadi",
        client_id="mock-client-id",
        client_secret="mock-client-secret",
        refresh_token="mock-refresh-token",
    )
    assert adapter.provider_type == "gdrive"
    assert adapter.capabilities.supports_streaming is True
    assert adapter.capabilities.supports_create_folder is True

    # Test connect mocked
    with patch.object(adapter, "_ensure_token", return_value="mock_access_token"), patch("httpx.Client") as mock_client_cls:
        mock_http = MagicMock()
        mock_client_cls.return_value.__enter__.return_value = mock_http
        mock_http.get.return_value.status_code = 200
        mock_http.get.return_value.json.return_value = {
            "storageQuota": {"limit": "16106127360", "usage": "1073741824"},
            "user": {"emailAddress": "user@gmail.com"},
        }

        health = adapter.connect()
        assert health.status == ProviderStatus.ONLINE

        usage = adapter.disk_usage()
        assert usage.total_bytes == 16106127360
        assert usage.used_bytes == 1073741824
        assert usage.free_bytes == 16106127360 - 1073741824

        # Test upload mocked
        with patch.object(adapter, "_find_file_id_by_path", return_value=(None, None)), \
             patch.object(adapter, "stat") as mock_stat:
            mock_stat.return_value = FileEntry(
                provider_id="gdrive-test",
                rel_path="dokumen.pdf",
                name="dokumen.pdf",
                is_dir=False,
                size_bytes=10,
                modified_at="2026-11-07T00:00:00Z",
            )
            mock_http.post.return_value.status_code = 200

            entry = adapter.upload("dokumen.pdf", io.BytesIO(b"konten-pdf"))
            assert entry.name == "dokumen.pdf"
            assert entry.rel_path == "dokumen.pdf"
            assert entry.size_bytes == 10


def test_webdav_adapter_health_and_mocked_upload():
    adapter = WebDAVAdapter(
        provider_id="webdav-test",
        name="Nextcloud Pribadi",
        url="https://cloud.example.com/remote.php/dav/files/user",
        username="user",
        password="secretpassword",
    )
    assert adapter.provider_type == "webdav"
    assert adapter.capabilities.supports_upload is True
    assert adapter.capabilities.supports_download is True

    # Test connect mocked
    with patch("httpx.Client") as mock_client_cls:
        mock_http = MagicMock()
        mock_client_cls.return_value.__enter__.return_value = mock_http
        mock_resp = MagicMock()
        mock_resp.status_code = 207
        mock_http.request.return_value = mock_resp

        health = adapter.connect()
        assert health.status == ProviderStatus.ONLINE

        # Test upload mocked
        mock_upload_resp = MagicMock()
        mock_upload_resp.status_code = 201
        mock_http.put.return_value = mock_upload_resp

        with patch.object(adapter, "create_folder"), patch.object(adapter, "stat") as mock_stat:
            mock_stat.return_value = FileEntry(
                provider_id="webdav-test",
                rel_path="catatan.txt",
                name="catatan.txt",
                is_dir=False,
                size_bytes=11,
                modified_at="2026-11-07T00:00:00Z",
            )
            entry = adapter.upload("catatan.txt", io.BytesIO(b"halo webdav"), size=11)
            assert entry.name == "catatan.txt"
            assert entry.rel_path == "catatan.txt"
            assert entry.size_bytes == 11


def test_api_connect_gdrive_and_webdav(client):
    """Test connecting Google Drive and WebDAV providers via POST /api/v1/providers/connect."""
    from app.storage.base import DiskUsage

    with patch("app.storage.gdrive.GoogleDriveAdapter.connect") as mock_gdrive_conn, \
         patch("app.storage.gdrive.GoogleDriveAdapter.disk_usage") as mock_gdrive_usage:
        mock_gdrive_conn.return_value = MagicMock(
            status=ProviderStatus.ONLINE,
            message="Terhubung ke Google Drive",
            last_checked_at="2026-11-07T00:00:00Z",
        )
        mock_gdrive_usage.return_value = DiskUsage(
            total_bytes=15 * 1024 * 1024 * 1024,
            used_bytes=1024 * 1024 * 1024,
            free_bytes=14 * 1024 * 1024 * 1024,
        )

        res_gd = client.post(
            "/api/v1/providers/connect",
            json={
                "type": "gdrive",
                "name": "Google Drive Kerja",
                "client_id": "test-cid",
                "client_secret": "test-sec",
                "refresh_token": "test-token",
            },
        )
        assert res_gd.status_code == 200, res_gd.text
        gd_id = res_gd.json()["id"]
        assert gd_id.startswith("gdrive-")

    with patch("app.storage.webdav.WebDAVAdapter.connect") as mock_wd_conn, \
         patch("app.storage.webdav.WebDAVAdapter.disk_usage") as mock_wd_usage:
        mock_wd_conn.return_value = MagicMock(
            status=ProviderStatus.ONLINE,
            message="Terhubung ke WebDAV",
            last_checked_at="2026-11-07T00:00:00Z",
        )
        mock_wd_usage.return_value = DiskUsage(
            total_bytes=None,
            used_bytes=None,
            free_bytes=None,
        )

        res_wd = client.post(
            "/api/v1/providers/connect",
            json={
                "type": "webdav",
                "name": "NAS Rumah",
                "url": "https://nas.local/webdav",
                "username": "admin",
                "password": "secretnaspassword",
            },
        )
        assert res_wd.status_code == 200, res_wd.text
        wd_id = res_wd.json()["id"]
        assert wd_id.startswith("webdav-")

    # Verify both exist
    res_list = client.get("/api/v1/providers")
    assert res_list.status_code == 200
    p_ids = [p["id"] for p in res_list.json()["providers"]]
    assert gd_id in p_ids
    assert wd_id in p_ids

    # Cleanup both
    client.delete(f"/api/v1/providers/{gd_id}")
    client.delete(f"/api/v1/providers/{wd_id}")


def test_mega_hashcash_solver_and_error_handling():
    """Test MEGA Hashcash computational challenge solving and localized errors."""
    from app.storage.errors import ProviderError
    from app.storage.mega import NexCloudMega, solve_mega_hashcash

    # Test solver with known challenge
    challenge = "1:192:1794020439:OS89r0jKIiAZzQWdq_uYJxsn4DMqqgpdoj8f7d8INzL6XZyUWNOSKsmblE-M51B6"
    solution = solve_mega_hashcash(challenge, max_workers=2)
    assert solution.startswith("1:OS89r0jKIiAZzQWdq_uYJxsn4DMqqgpdoj8f7d8INzL6XZyUWNOSKsmblE-M51B6:")

    # Test NexCloudMega 402 challenge auto-retry
    client = NexCloudMega()
    mock_resp_402 = MagicMock()
    mock_resp_402.status_code = 402
    mock_resp_402.headers = {"X-Hashcash": challenge}

    mock_resp_200 = MagicMock()
    mock_resp_200.status_code = 200
    mock_resp_200.text = "[-9]"

    with patch("requests.post", side_effect=[mock_resp_402, mock_resp_200]) as mock_post:
        with pytest.raises(ProviderError) as exc_info:
            client._api_request({"a": "us", "user": "test@example.com"})
        assert "ENOENT" in str(exc_info.value)
        assert mock_post.call_count == 2
        # Verify X-Hashcash header was attached to the second call
        retry_kwargs = mock_post.call_args_list[1][1]
        assert "X-Hashcash" in retry_kwargs.get("headers", {})


