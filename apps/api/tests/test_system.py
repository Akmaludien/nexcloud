"""Phase 0 tests: system endpoints only.

These tests assert the real behaviour of the app against a throwaway
database — they do not mock the database layer.
"""


def test_health_ok_and_db_connected(client, tmp_db):
    r = client.get("/api/v1/system/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["service"] == "nexcloud-api"
    assert body["version"] == "0.8.0"
    assert body["phase"] == 8
    assert body["database"]["connected"] is True
    assert body["database"]["schema_version"] == 3
    assert tmp_db.exists()


def test_health_degraded_when_db_unusable(client, tmp_path):
    # A directory cannot be opened as a SQLite file.
    from app import database

    status = database.db_status(tmp_path)
    assert status["connected"] is False
    assert "error" in status


def test_version(client):
    r = client.get("/api/v1/system/version")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "nexcloud-api"
    assert body["version"] == "0.8.0"
    assert body["phase"] == 8
    assert body["prd"] == "1.1.0"
    assert body["python"].startswith("3.")


def test_capabilities_is_honest(client):
    r = client.get("/api/v1/system/capabilities")
    assert r.status_code == 200
    body = r.json()
    # Phase 6: metadata indexing + filename search + file management
    # (local) + transfer history + routing + offline system are live.
    assert len(body["providers"]) == 1
    provider = body["providers"][0]
    assert provider["id"] == "local-hdd"
    assert provider["type"] == "local"
    assert provider["name"] == "My Laptop HDD"
    assert provider["status"] in ("unknown", "offline", "online")
    assert provider["capabilities"]["supports_upload"] is True
    assert provider["capabilities"]["supports_streaming"] is True
    assert provider["capabilities"]["max_file_size_bytes"] is None
    assert body["features"] == {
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
    }
    assert body["not_implemented"] == []
    for name in ("search", "files", "transfers", "routing"):
        assert name not in body["not_implemented"]
    assert "providers" not in body["not_implemented"]


def test_auth_endpoints_exist_and_protected_endpoints_need_session(
    client, unauth_client
):
    # Phase 8: auth endpoints exist (login is a POST; GET on it is
    # 405, not 404 — the route is registered).
    assert unauth_client.get("/api/v1/auth/login").status_code == 405
    assert unauth_client.get("/api/v1/auth/session").status_code == 200
    # Public endpoints stay public without a session.
    assert unauth_client.get("/api/v1/system/health").status_code == 200
    assert unauth_client.get("/api/v1/system/version").status_code == 200
    assert unauth_client.get("/api/v1/system/capabilities").status_code == 200
    # Data endpoints need a session.
    for method, path in (
        ("GET", "/api/v1/providers"),
        ("GET", "/api/v1/files"),
        ("GET", "/api/v1/transfers"),
        ("GET", "/api/v1/search?q=x"),
        ("GET", "/api/v1/routing/decision"),
        ("GET", "/api/v1/routing/rules"),
        ("GET", "/api/v1/system/metadata-status"),
    ):
        r = unauth_client.request(method, path)
        assert r.status_code == 401, (method, path, r.status_code)
    # ...and work with one.
    assert client.get("/api/v1/providers").status_code == 200
    r = client.get("/api/v1/files")
    assert r.status_code == 200
    assert r.json()["items"] == []
    assert r.json()["total"] == 0
