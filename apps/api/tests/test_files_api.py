"""Phase 4 tests: file management over HTTP (LOCAL ONLY).

Every test runs against a throwaway root + throwaway SQLite file.
No cloud provider exists in this phase — cross-provider copy/move
must be REJECTED, not faked. No file here is ever encrypted (deferred
by owner decision); the tests assert behaviour, never encryption.
"""

import hashlib

import pytest
from fastapi.testclient import TestClient

from app.db.models import AuditLog, File, Folder, Transfer


@pytest.fixture()
def files_client(tmp_db, tmp_root, monkeypatch):
    """TestClient whose registry points at a throwaway root.

    The default ``client`` fixture uses the Windows default root
    (UNKNOWN on Linux) — file mutations would 503 there. This
    fixture sets NEXCLOUD_LOCAL_ROOT before the app is built, so
    the local adapter is ONLINE.
    """
    monkeypatch.setenv("NEXCLOUD_LOCAL_ROOT", str(tmp_root))
    from app.main import create_app

    with TestClient(create_app()) as c:
        from tests.conftest import authenticate_test_client

        yield authenticate_test_client(c)


@pytest.fixture()
def offline_client(tmp_db, tmp_path, monkeypatch):
    """TestClient whose local root does not exist — the provider
    reports OFFLINE. Reads from the index still work; mutations
    must fail with an explicit 503."""
    missing = tmp_path / "root-does-not-exist"
    monkeypatch.setenv("NEXCLOUD_LOCAL_ROOT", str(missing))
    from app.main import create_app

    with TestClient(create_app()) as c:
        from tests.conftest import authenticate_test_client

        yield authenticate_test_client(c)


def _upload(c, path, content, provider_id="local-hdd", **extra):
    data = {"provider_id": provider_id, "path": path}
    data.update(extra)
    return c.post(
        "/api/v1/files/upload",
        data=data,
        files={"file": (path.rsplit("/", 1)[-1], content)},
    )


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _transfers(db_session, transfer_type=None):
    db_session.expire_all()
    stmt = db_session.query(Transfer)
    if transfer_type:
        stmt = stmt.filter(Transfer.transfer_type == transfer_type)
    return stmt.all()


def _audit(db_session, action):
    db_session.expire_all()
    return (
        db_session.query(AuditLog)
        .filter(AuditLog.action == action)
        .all()
    )


def _row(db_session, file_id):
    db_session.expire_all()
    return db_session.get(File, file_id)


# -- upload ----------------------------------------------------------------


def test_upload_creates_file_on_disk_and_in_index(
    files_client, db_session, tmp_root
):
    content = b"hello nexcloud"
    r = _upload(files_client, "docs/laporan.txt", content)
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "laporan.txt"
    assert body["path"] == "docs/laporan.txt"
    assert body["provider_id"] == "local-hdd"
    assert body["size_bytes"] == len(content)
    assert body["checksum"] == _sha256(content)
    assert body["metadata_freshness"] == "fresh"
    assert body["availability_status"] == "available"
    assert body["deleted_at"] is None
    assert body["id"]  # a real UUID, not the filename

    assert (tmp_root / "docs" / "laporan.txt").read_bytes() == content

    row = _row(db_session, body["id"])
    assert row is not None
    assert row.provider_object_id == "docs/laporan.txt"
    assert row.parent_id is not None  # parent folder row exists

    transfers = _transfers(db_session, "upload")
    assert len(transfers) == 1
    t = transfers[0]
    assert t.status == "completed"
    assert t.verification_status == "verified"
    assert t.bytes_transferred == len(content)
    assert t.destination_file_id == body["id"]
    assert _audit(db_session, "upload")


def test_upload_duplicate_path_is_409_and_original_untouched(
    files_client, db_session, tmp_root
):
    assert _upload(files_client, "a.txt", b"one").status_code == 201
    r = _upload(files_client, "a.txt", b"two")
    assert r.status_code == 409
    assert (tmp_root / "a.txt").read_bytes() == b"one"
    assert _transfers(db_session, "upload")[0].status == "completed"
    # The failed duplicate is not recorded as a transfer: it never
    # started one.
    assert len(_transfers(db_session, "upload")) == 1


def test_upload_same_name_in_different_folders_is_two_files(
    files_client, db_session
):
    r1 = _upload(files_client, "a.txt", b"one")
    r2 = _upload(files_client, "sub/a.txt", b"two")
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] != r2.json()["id"]
    assert r1.json()["name"] == r2.json()["name"] == "a.txt"


def test_upload_unknown_provider_is_404(files_client):
    r = _upload(files_client, "a.txt", b"x", provider_id="nope")
    assert r.status_code == 404


def test_upload_requires_path_not_provider_id(files_client):
    # Phase 5: provider_id is optional — without it the routing engine
    # picks the provider automatically. Path is still required.
    r = files_client.post(
        "/api/v1/files/upload",
        files={"file": ("a.txt", b"x")},
    )
    assert r.status_code == 422  # path is required
    r = files_client.post(
        "/api/v1/files/upload",
        data={"provider_id": "local-hdd"},
        files={"file": ("a.txt", b"x")},
    )
    assert r.status_code == 422  # path is required
    r = files_client.post(
        "/api/v1/files/upload",
        data={"path": "routed.txt"},
        files={"file": ("routed.txt", b"x")},
    )
    assert r.status_code == 201  # routed automatically to local-hdd
    assert r.json()["provider_id"] == "local-hdd"


def test_upload_path_traversal_is_400(files_client):
    r = _upload(files_client, "../evil.txt", b"x")
    assert r.status_code == 400
    r = _upload(files_client, "/abs/path.txt", b"x")
    assert r.status_code == 400


def test_upload_checksum_mismatch_is_422_and_file_removed(
    files_client, db_session, tmp_root
):
    r = _upload(
        files_client,
        "a.txt",
        b"real content",
        checksum="0" * 64,
    )
    assert r.status_code == 422
    assert not (tmp_root / "a.txt").exists()
    # The file must not be indexed either.
    assert files_client.get("/api/v1/files").json()["total"] == 0
    transfers = _transfers(db_session, "upload")
    assert len(transfers) == 1
    assert transfers[0].status == "failed"
    assert "checksum mismatch" in (transfers[0].error_message or "")


def test_upload_matching_checksum_is_201(files_client):
    content = b"checked"
    r = _upload(files_client, "a.txt", content, checksum=_sha256(content))
    assert r.status_code == 201
    assert r.json()["checksum"] == _sha256(content)


def test_upload_to_offline_provider_is_503(offline_client):
    r = _upload(offline_client, "a.txt", b"x")
    assert r.status_code == 503
    assert "offline" in r.json()["detail"]


# -- list / get --------------------------------------------------------------


def test_list_files_filters_and_pagination(files_client):
    for name, content in [
        ("b.txt", b"b"),
        ("a.txt", b"a"),
        ("sub/c.txt", b"c"),
        ("sub/d.txt", b"d"),
    ]:
        assert _upload(files_client, name, content).status_code == 201

    body = files_client.get("/api/v1/files").json()
    assert body["total"] == 4
    assert [i["name"] for i in body["items"]] == [
        "a.txt",
        "b.txt",
        "c.txt",
        "d.txt",
    ]
    # Folders of the root listing are returned alongside.
    assert [f["path"] for f in body["folders"]] == ["sub"]

    body = files_client.get(
        "/api/v1/files", params={"search": "c.txt"}
    ).json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "c.txt"

    body = files_client.get(
        "/api/v1/files", params={"limit": 2, "offset": 2}
    ).json()
    assert body["total"] == 4
    assert len(body["items"]) == 2
    assert body["items"][0]["name"] == "c.txt"

    # Folder filter: only the children of that folder.
    folder_id = files_client.get("/api/v1/files").json()["folders"][0][
        "id"
    ]
    body = files_client.get(
        "/api/v1/files", params={"folder_id": folder_id}
    ).json()
    assert body["total"] == 2
    assert {i["name"] for i in body["items"]} == {"c.txt", "d.txt"}
    assert body["folders"] == []


def test_list_unknown_provider_or_folder_is_404(files_client):
    assert (
        files_client.get(
            "/api/v1/files", params={"provider_id": "nope"}
        ).status_code
        == 404
    )
    assert (
        files_client.get(
            "/api/v1/files", params={"folder_id": "no-such-folder"}
        ).status_code
        == 404
    )


def test_get_one_file(files_client):
    file_id = _upload(files_client, "a.txt", b"hello").json()["id"]
    r = files_client.get(f"/api/v1/files/{file_id}")
    assert r.status_code == 200
    assert r.json()["id"] == file_id
    assert r.json()["size_bytes"] == 5
    assert files_client.get("/api/v1/files/nope").status_code == 404


# -- download --------------------------------------------------------------


def test_download_full_and_range(files_client):
    content = b"0123456789abcdef"
    file_id = _upload(files_client, "a.bin", content).json()["id"]

    r = files_client.get(f"/api/v1/files/{file_id}/download")
    assert r.status_code == 200
    assert r.content == content
    assert r.headers["accept-ranges"] == "bytes"
    assert r.headers["content-length"] == str(len(content))
    assert "a.bin" in r.headers["content-disposition"]

    r = files_client.get(
        f"/api/v1/files/{file_id}/download",
        headers={"Range": "bytes=2-5"},
    )
    assert r.status_code == 206
    assert r.content == b"2345"
    assert r.headers["content-range"] == f"bytes 2-5/{len(content)}"
    assert r.headers["content-length"] == "4"

    r = files_client.get(
        f"/api/v1/files/{file_id}/download",
        headers={"Range": "bytes=14-"},
    )
    assert r.status_code == 206
    assert r.content == b"ef"

    r = files_client.get(
        f"/api/v1/files/{file_id}/download",
        headers={"Range": "bytes=-3"},
    )
    assert r.status_code == 206
    assert r.content == b"def"


def test_download_bad_range_is_416(files_client):
    file_id = _upload(files_client, "a.txt", b"12345").json()["id"]
    r = files_client.get(
        f"/api/v1/files/{file_id}/download",
        headers={"Range": "bytes=99-100"},
    )
    assert r.status_code == 416
    assert r.headers["content-range"] == "bytes */5"
    r = files_client.get(
        f"/api/v1/files/{file_id}/download",
        headers={"Range": "nonsense"},
    )
    assert r.status_code == 416


def test_download_missing_on_disk_marks_row_missing(
    files_client, db_session, tmp_root
):
    file_id = _upload(files_client, "a.txt", b"gone").json()["id"]
    (tmp_root / "a.txt").unlink()  # deleted outside NexCloud
    r = files_client.get(f"/api/v1/files/{file_id}/download")
    assert r.status_code == 404
    row = _row(db_session, file_id)
    assert row.availability_status == "missing"
    assert row.metadata_freshness == "stale"


def test_download_unknown_file_is_404(files_client):
    assert (
        files_client.get("/api/v1/files/nope/download").status_code == 404
    )


def test_download_from_offline_provider_is_503(
    files_client, offline_client, db_session
):
    file_id = _upload(files_client, "a.txt", b"data").json()["id"]
    # Same DB, different root: the file is indexed, the provider is
    # offline in this client.
    r = offline_client.get(f"/api/v1/files/{file_id}/download")
    assert r.status_code == 503
    # But listing the index still works (cached metadata).
    r = offline_client.get("/api/v1/files")
    assert r.status_code == 200
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["id"] == file_id


# -- rename ------------------------------------------------------------------


def test_rename_keeps_uuid_and_updates_index_and_disk(
    files_client, db_session, tmp_root
):
    file_id = _upload(files_client, "docs/old.txt", b"data").json()["id"]
    r = files_client.post(
        f"/api/v1/files/{file_id}/rename", json={"name": "new.txt"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == file_id  # UUID stable across rename
    assert body["name"] == "new.txt"
    assert body["path"] == "docs/new.txt"
    assert body["checksum"] == _sha256(b"data")
    assert (tmp_root / "docs" / "new.txt").read_bytes() == b"data"
    assert not (tmp_root / "docs" / "old.txt").exists()

    transfers = _transfers(db_session, "rename")
    assert len(transfers) == 1
    assert transfers[0].status == "completed"
    assert transfers[0].verification_status == "verified"
    assert _audit(db_session, "rename")


def test_rename_to_existing_name_is_409(files_client):
    _upload(files_client, "a.txt", b"a")
    file_id = _upload(files_client, "b.txt", b"b").json()["id"]
    r = files_client.post(
        f"/api/v1/files/{file_id}/rename", json={"name": "a.txt"}
    )
    assert r.status_code == 409


def test_rename_with_separator_or_same_name_is_400(files_client):
    file_id = _upload(files_client, "a.txt", b"a").json()["id"]
    assert (
        files_client.post(
            f"/api/v1/files/{file_id}/rename", json={"name": "x/y.txt"}
        ).status_code
        == 400
    )
    assert (
        files_client.post(
            f"/api/v1/files/{file_id}/rename", json={"name": "a.txt"}
        ).status_code
        == 400
    )
    assert (
        files_client.post(
            f"/api/v1/files/{file_id}/rename", json={"name": "  "}
        ).status_code
        == 400
    )


def test_patch_rename_alias(files_client):
    file_id = _upload(files_client, "a.txt", b"a").json()["id"]
    r = files_client.patch(f"/api/v1/files/{file_id}", json={"name": "b.txt"})
    assert r.status_code == 200
    assert r.json()["id"] == file_id
    assert r.json()["name"] == "b.txt"


# -- move / copy -------------------------------------------------------------


def test_move_within_provider_verifies_and_keeps_uuid(
    files_client, db_session, tmp_root
):
    file_id = _upload(files_client, "a.txt", b"move me").json()["id"]
    r = files_client.post(
        f"/api/v1/files/{file_id}/move",
        json={
            "destination_provider_id": "local-hdd",
            "destination_path": "sub/moved.txt",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == file_id
    assert body["path"] == "sub/moved.txt"
    assert body["checksum"] == _sha256(b"move me")
    assert (tmp_root / "sub" / "moved.txt").read_bytes() == b"move me"
    assert not (tmp_root / "a.txt").exists()

    transfers = _transfers(db_session, "move")
    assert len(transfers) == 1
    assert transfers[0].status == "completed"
    assert transfers[0].verification_status == "verified"


def test_move_cross_provider_is_400_and_source_untouched(
    files_client, tmp_root
):
    file_id = _upload(files_client, "a.txt", b"stay").json()["id"]
    r = files_client.post(
        f"/api/v1/files/{file_id}/move",
        json={
            "destination_provider_id": "gdrive_personal",
            "destination_path": "a.txt",
        },
    )
    assert r.status_code == 400
    assert "cross-provider" in r.json()["detail"]
    assert (tmp_root / "a.txt").read_bytes() == b"stay"


def test_move_to_existing_destination_is_409(files_client):
    _upload(files_client, "a.txt", b"a")
    file_id = _upload(files_client, "b.txt", b"b").json()["id"]
    r = files_client.post(
        f"/api/v1/files/{file_id}/move",
        json={
            "destination_provider_id": "local-hdd",
            "destination_path": "a.txt",
        },
    )
    assert r.status_code == 409


def test_copy_within_provider_creates_new_uuid(
    files_client, db_session, tmp_root
):
    src_id = _upload(files_client, "a.txt", b"copy me").json()["id"]
    r = files_client.post(
        f"/api/v1/files/{src_id}/copy",
        json={
            "destination_provider_id": "local-hdd",
            "destination_path": "b.txt",
        },
    )
    assert r.status_code == 201
    body = r.json()
    assert body["id"] != src_id  # a copy is a NEW file identity
    assert body["path"] == "b.txt"
    assert body["checksum"] == _sha256(b"copy me")
    assert (tmp_root / "a.txt").read_bytes() == b"copy me"
    assert (tmp_root / "b.txt").read_bytes() == b"copy me"

    transfers = _transfers(db_session, "copy")
    assert len(transfers) == 1
    assert transfers[0].status == "completed"
    assert transfers[0].verification_status == "verified"
    assert transfers[0].source_file_id == src_id
    assert transfers[0].destination_file_id == body["id"]


def test_copy_cross_provider_is_400_and_source_untouched(
    files_client, tmp_root
):
    src_id = _upload(files_client, "a.txt", b"stay").json()["id"]
    r = files_client.post(
        f"/api/v1/files/{src_id}/copy",
        json={
            "destination_provider_id": "mega_primary",
            "destination_path": "a.txt",
        },
    )
    assert r.status_code == 400
    assert "cross-provider" in r.json()["detail"]
    assert files_client.get("/api/v1/files").json()["total"] == 1


# -- delete / folders --------------------------------------------------------


def test_delete_needs_confirmation(files_client, tmp_root):
    file_id = _upload(files_client, "a.txt", b"keep").json()["id"]
    assert (
        files_client.delete(f"/api/v1/files/{file_id}").status_code == 400
    )
    assert (tmp_root / "a.txt").exists()


def test_delete_removes_file_and_tombstones_row(
    files_client, db_session, tmp_root
):
    file_id = _upload(files_client, "a.txt", b"bye").json()["id"]
    r = files_client.delete(f"/api/v1/files/{file_id}?confirm=true")
    assert r.status_code == 200
    body = r.json()
    assert body["deleted"] is True
    assert body["id"] == file_id
    assert body["deleted_at"]
    assert not (tmp_root / "a.txt").exists()

    # Tombstone: row kept, marked deleted + missing; invisible to API.
    row = _row(db_session, file_id)
    assert row.deleted_at is not None
    assert row.availability_status == "missing"
    assert files_client.get(f"/api/v1/files/{file_id}").status_code == 404
    assert files_client.get("/api/v1/files").json()["total"] == 0

    transfers = _transfers(db_session, "delete")
    assert len(transfers) == 1
    assert transfers[0].status == "completed"
    assert _audit(db_session, "delete")


def test_delete_via_json_body_confirmation(files_client, tmp_root):
    file_id = _upload(files_client, "a.txt", b"bye").json()["id"]
    # httpx 0.28 Client.delete() takes no json kwarg — use request().
    r = files_client.request(
        "DELETE", f"/api/v1/files/{file_id}", json={"confirm": True}
    )
    assert r.status_code == 200
    assert not (tmp_root / "a.txt").exists()


def test_delete_unknown_file_is_404(files_client):
    assert (
        files_client.delete("/api/v1/files/nope?confirm=true").status_code
        == 404
    )


def test_create_folder_and_duplicate_is_409(
    files_client, db_session, tmp_root
):
    r = files_client.post(
        "/api/v1/files/folders",
        json={"provider_id": "local-hdd", "path": "photos/2026"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["path"] == "photos/2026"
    assert body["name"] == "2026"
    assert body["provider_id"] == "local-hdd"
    assert (tmp_root / "photos" / "2026").is_dir()

    db_session.expire_all()
    assert (
        db_session.query(Folder)
        .filter(Folder.path == "photos/2026")
        .first()
        is not None
    )
    # Parent folder row exists too.
    assert (
        db_session.query(Folder)
        .filter(Folder.path == "photos")
        .first()
        is not None
    )

    r = files_client.post(
        "/api/v1/files/folders",
        json={"provider_id": "local-hdd", "path": "photos/2026"},
    )
    assert r.status_code == 409


# -- transfers ---------------------------------------------------------------


def test_transfer_history_lists_operations(files_client):
    file_id = _upload(files_client, "a.txt", b"x").json()["id"]
    files_client.get(f"/api/v1/files/{file_id}/download")
    files_client.post(
        f"/api/v1/files/{file_id}/rename", json={"name": "b.txt"}
    )

    body = files_client.get("/api/v1/transfers").json()
    assert body["total"] == 3
    types = {item["transfer_type"] for item in body["items"]}
    assert types == {"upload", "download", "rename"}
    assert all(
        item["status"] == "completed" for item in body["items"]
    )

    body = files_client.get(
        "/api/v1/transfers", params={"transfer_type": "upload"}
    ).json()
    assert body["total"] == 1
    transfer_id = body["items"][0]["id"]
    r = files_client.get(f"/api/v1/transfers/{transfer_id}")
    assert r.status_code == 200
    assert r.json()["transfer_type"] == "upload"
    assert files_client.get("/api/v1/transfers/nope").status_code == 404
