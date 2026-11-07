"""Phase 3 tests: filename search + reindex HTTP endpoints.

Search reads the SQLite index built by ``scan_provider``; the reindex
endpoint triggers a real scan. All filesystem work in throwaway tmp
dirs with disposable files.
"""

from pathlib import Path

from fastapi.testclient import TestClient

from app.indexer import scan_provider
from app.storage import LocalAdapter, ProviderRegistry


def _write(root: Path, rel: str, content: bytes) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _build_tree(root: Path) -> None:
    _write(root, "laporan-januari.pdf", b"a")
    _write(root, "arsip/laporan-2024.pdf", b"b")
    _write(root, "arsip/foto-laporan.png", b"c")
    _write(root, "catatan.txt", b"d")
    _write(root, "diskon-100%.txt", b"e")


def _index(db_session, tmp_root, local_adapter) -> None:
    _build_tree(tmp_root)
    scan_provider(local_adapter, db_session)


# -- GET /search -----------------------------------------------------------


def test_search_finds_across_folders_and_keeps_identity(
    client, db_session, tmp_root, local_adapter
):
    _index(db_session, tmp_root, local_adapter)

    r = client.get("/api/v1/search", params={"q": "laporan"})
    assert r.status_code == 200
    body = r.json()
    assert body["query"] == "laporan"
    assert body["count"] == 3
    paths = {hit["path"] for hit in body["results"]}
    assert paths == {
        "laporan-januari.pdf",
        "arsip/laporan-2024.pdf",
        "arsip/foto-laporan.png",
    }
    # Every hit keeps its source identity (provider + object id).
    for hit in body["results"]:
        assert hit["provider_id"] == "local-hdd"
        assert hit["provider_object_id"] == hit["path"]
        assert hit["availability_status"] == "available"


def test_search_is_case_insensitive(
    client, db_session, tmp_root, local_adapter
):
    _index(db_session, tmp_root, local_adapter)
    r = client.get("/api/v1/search", params={"q": "LAPORAN"})
    assert r.status_code == 200
    assert r.json()["count"] == 3


def test_search_like_wildcards_are_literal(
    client, db_session, tmp_root, local_adapter
):
    """``%`` and ``_`` in the query must match literally — an
    unescaped ``%`` would match every row in the index."""
    _index(db_session, tmp_root, local_adapter)

    r = client.get("/api/v1/search", params={"q": "%"})
    assert r.status_code == 200
    assert r.json()["count"] == 1
    assert r.json()["results"][0]["name"] == "diskon-100%.txt"

    r = client.get("/api/v1/search", params={"q": "_"})
    assert r.status_code == 200
    assert r.json()["count"] == 0  # no filename contains "_"


def test_search_provider_filter(db_session, tmp_root, local_adapter, tmp_path):
    from app.main import create_app

    _index(db_session, tmp_root, local_adapter)
    root_b = tmp_path / "second-root"
    root_b.mkdir()
    _write(root_b, "laporan-lain.pdf", b"z")
    scan_provider(
        LocalAdapter(root=root_b, provider_id="local-hdd-2", name="Second HDD"),
        db_session,
    )

    # The default client registry knows only "local-hdd", so the
    # filter for the second provider is exercised through a client
    # whose registry includes both adapters.
    app = create_app()
    registry = ProviderRegistry()
    registry.register(LocalAdapter(root=tmp_root))
    registry.register(
        LocalAdapter(root=root_b, provider_id="local-hdd-2", name="Second HDD")
    )
    with TestClient(app) as c:
        from tests.conftest import authenticate_test_client

        authenticate_test_client(c)
        app.state.provider_registry = registry
        r = c.get(
            "/api/v1/search",
            params={"q": "laporan", "provider_id": "local-hdd-2"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["count"] == 1
        assert body["results"][0]["provider_id"] == "local-hdd-2"
        assert body["results"][0]["path"] == "laporan-lain.pdf"

        r = c.get("/api/v1/search", params={"q": "laporan"})
        assert r.json()["count"] == 4  # unfiltered: both providers


def test_search_rejects_blank_query(client):
    r = client.get("/api/v1/search", params={"q": "   "})
    assert r.status_code == 400


def test_search_missing_query_is_422(client):
    r = client.get("/api/v1/search")
    assert r.status_code == 422


def test_search_unknown_provider_is_404(client):
    r = client.get(
        "/api/v1/search", params={"q": "laporan", "provider_id": "nope"}
    )
    assert r.status_code == 404


def test_search_no_match_returns_empty_list(
    client, db_session, tmp_root, local_adapter
):
    _index(db_session, tmp_root, local_adapter)
    r = client.get("/api/v1/search", params={"q": "zzz-tidak-ada"})
    assert r.status_code == 200
    body = r.json()
    assert body["query"] == "zzz-tidak-ada"
    assert body["provider_id"] is None
    assert body["count"] == 0
    assert body["results"] == []
    # Phase 6: the response also carries provider availability, so
    # a reader can tell a no-match from an offline provider.
    assert len(body["providers"]) == 1
    assert body["providers"][0]["provider_id"] == "local-hdd"


# -- POST /search/reindex --------------------------------------------------


def test_reindex_endpoint_scans_provider(tmp_db, tmp_root):
    """The endpoint triggers a real scan of the registered provider
    and the files become searchable afterwards."""
    from app.main import create_app

    _write(tmp_root, "a.txt", b"a")
    _write(tmp_root, "sub/b.txt", b"b")

    app = create_app()
    registry = ProviderRegistry()
    registry.register(LocalAdapter(root=tmp_root))
    with TestClient(app) as c:
        # Lifespan already ran at context entry and installed the
        # default registry — replace it with the tmp-root one.
        from tests.conftest import authenticate_test_client

        authenticate_test_client(c)
        app.state.provider_registry = registry

        r = c.post("/api/v1/search/reindex", json={"provider_id": "local-hdd"})
        assert r.status_code == 200
        body = r.json()
        assert body["full"] is False
        assert len(body["providers"]) == 1
        report = body["providers"][0]
        assert report["status"] == "completed"
        assert report["files_seen"] == 2
        assert report["files_new"] == 2

        r = c.get("/api/v1/search", params={"q": "b.txt"})
        assert r.status_code == 200
        assert r.json()["count"] == 1

        # A second (incremental) reindex sees nothing new.
        r = c.post("/api/v1/search/reindex", json={})
        assert r.status_code == 200
        assert r.json()["providers"][0]["files_unchanged"] == 2

        # Full reindex re-verifies everything.
        r = c.post("/api/v1/search/reindex", json={"full": True})
        assert r.status_code == 200
        report = r.json()["providers"][0]
        assert report["status"] == "completed"
        assert report["files_unchanged"] == 2


def test_reindex_unknown_provider_is_404(client):
    r = client.post(
        "/api/v1/search/reindex", json={"provider_id": "nope"}
    )
    assert r.status_code == 404
