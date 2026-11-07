"""Phase 3 tests: metadata model, migration, scan, freshness.

All filesystem work happens in throwaway tmp dirs with disposable
files. No test touches the real dev database or any user data.
"""

import hashlib
import shutil
import sqlite3
import uuid
from pathlib import Path

from app.db.models import AuditLog, File, Folder, Provider
from app.indexer import scan_provider
from app.storage import LocalAdapter

ALL_TABLES = {
    "providers",
    "files",
    "folders",
    "transfers",
    "jobs",
    "audit_logs",
    "settings",
    "sessions",
}


def _write(root: Path, rel: str, content: bytes) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


# -- migration ------------------------------------------------------------


def test_migration_v1_database_is_preserved_and_upgraded(tmp_db):
    """A Phase 0/1 database (meta table only, schema_version=1) with
    pre-existing data opens fine, upgrades to v3, and keeps its data."""
    from sqlalchemy import inspect

    from app.database import db_status, init_db
    from app.db.migrations import CURRENT_SCHEMA_VERSION, migrate
    from app.db.session import get_engine

    init_db()
    assert db_status()["schema_version"] == 1
    with sqlite3.connect(tmp_db) as conn:
        conn.execute(
            "INSERT INTO meta (key, value) VALUES ('owner_note', 'keep me')"
        )

    version = migrate()
    assert version == CURRENT_SCHEMA_VERSION == 3
    assert db_status()["schema_version"] == 3

    # Pre-existing data survived the migration.
    with sqlite3.connect(tmp_db) as conn:
        row = conn.execute(
            "SELECT value FROM meta WHERE key = 'owner_note'"
        ).fetchone()
    assert row is not None and row[0] == "keep me"

    # All eight metadata tables exist.
    tables = set(inspect(get_engine()).get_table_names())
    assert ALL_TABLES <= tables

    # Idempotent: running it again changes nothing.
    assert migrate() == 3
    assert db_status()["schema_version"] == 3


def test_migration_on_fresh_database(tmp_db):
    """migrate() works even without init_db() first: it creates the
    meta table itself and records the current version."""
    from sqlalchemy import inspect

    from app.database import db_status
    from app.db.migrations import migrate
    from app.db.session import get_engine

    assert not tmp_db.exists()
    assert migrate() == 3
    assert db_status()["schema_version"] == 3
    tables = set(inspect(get_engine()).get_table_names())
    assert ALL_TABLES <= tables


# -- file identity --------------------------------------------------------


def test_file_identity_same_name_different_objects(db_session, tmp_path):
    """A filename is NOT an identity: the same name on two providers
    and in two folders of one provider is three different objects,
    each with its own NexCloud UUID."""
    root_a = tmp_path / "a"
    root_b = tmp_path / "b"
    root_a.mkdir()
    root_b.mkdir()
    _write(root_a, "report.pdf", b"aaa")
    _write(root_a, "sub/report.pdf", b"ccc")
    _write(root_b, "report.pdf", b"bbb")

    scan_provider(LocalAdapter(root=root_a), db_session)
    scan_provider(
        LocalAdapter(root=root_b, provider_id="local-hdd-2", name="Second HDD"),
        db_session,
    )

    rows = db_session.query(File).order_by(File.path).all()
    assert len(rows) == 3
    assert len({row.id for row in rows}) == 3  # UUIDs unique
    for row in rows:
        uuid.UUID(row.id)  # well-formed UUID
        assert row.name == "report.pdf"
    assert {(row.provider_id, row.path) for row in rows} == {
        ("local-hdd", "report.pdf"),
        ("local-hdd", "sub/report.pdf"),
        ("local-hdd-2", "report.pdf"),
    }


# -- full scan ------------------------------------------------------------


def test_full_scan_indexes_tree(db_session, tmp_root, local_adapter):
    _write(tmp_root, "readme.txt", b"hello")
    _write(tmp_root, "docs/guide.md", b"# guide")
    _write(tmp_root, "docs/foto.jpg", b"\xff\xd8\xff\xe0fake-jpeg")
    (tmp_root / "empty").mkdir()

    report = scan_provider(local_adapter, db_session, full=True)

    assert report.status == "completed"
    assert report.files_seen == 3
    assert report.files_new == 3
    assert report.files_unchanged == 0
    assert report.folders_seen == 2

    rows = {row.path: row for row in db_session.query(File).all()}
    assert set(rows) == {"readme.txt", "docs/guide.md", "docs/foto.jpg"}
    assert rows["readme.txt"].checksum == _sha(b"hello")
    assert rows["readme.txt"].mime_type == "text/plain"
    assert rows["docs/guide.md"].mime_type == "text/markdown"
    assert rows["docs/foto.jpg"].mime_type == "image/jpeg"
    for row in rows.values():
        assert row.metadata_freshness == "fresh"
        assert row.availability_status == "available"
        assert row.indexed_at

    # Parent linkage: nested files point at their folder row.
    folders = {f.path: f for f in db_session.query(Folder).all()}
    assert set(folders) == {"docs", "empty"}
    assert rows["docs/guide.md"].parent_id == folders["docs"].id
    assert rows["readme.txt"].parent_id is None
    assert folders["docs"].parent_id is None

    provider = db_session.get(Provider, "local-hdd")
    assert provider is not None
    assert provider.name == "My Laptop HDD"
    assert provider.type == "local"
    assert provider.status == "online"
    assert provider.last_seen_online is not None
    assert provider.last_successful_scan is not None
    assert provider.quota_status == "ok"

    # The scan wrote an audit log row.
    logs = db_session.query(AuditLog).filter_by(action="scan").all()
    assert len(logs) == 1
    assert logs[0].resource_id == "local-hdd"


# -- incremental scan -----------------------------------------------------


def test_incremental_scan_add_modify_delete(
    db_session, tmp_root, local_adapter
):
    _write(tmp_root, "a.txt", b"one")
    _write(tmp_root, "b.txt", b"two")

    first = scan_provider(local_adapter, db_session)
    assert (first.files_new, first.files_unchanged) == (2, 0)

    _write(tmp_root, "b.txt", b"two-modified")  # changed (size + mtime)
    (tmp_root / "a.txt").unlink()  # deleted
    _write(tmp_root, "c.txt", b"three")  # new

    second = scan_provider(local_adapter, db_session)
    assert second.files_new == 1
    assert second.files_updated == 1
    assert second.files_unchanged == 0
    assert second.files_missing == 1

    rows = {row.path: row for row in db_session.query(File).all()}
    assert len(rows) == 3  # nothing is deleted silently from the index
    assert rows["a.txt"].availability_status == "missing"
    assert rows["a.txt"].metadata_freshness == "stale"
    assert rows["b.txt"].availability_status == "available"
    assert rows["b.txt"].checksum == _sha(b"two-modified")
    assert rows["c.txt"].availability_status == "available"

    # Third scan, nothing changed: unchanged files stay unchanged,
    # the missing file stays missing (and is not re-counted).
    third = scan_provider(local_adapter, db_session)
    assert third.files_new == 0
    assert third.files_updated == 0
    assert third.files_unchanged == 2
    assert third.files_missing == 0
    assert (
        db_session.query(File).filter_by(path="a.txt").one().availability_status
        == "missing"
    )


def test_full_scan_rehashes_and_confirms_missing(
    db_session, tmp_root, local_adapter
):
    _write(tmp_root, "a.txt", b"one")
    _write(tmp_root, "b.txt", b"two")
    scan_provider(local_adapter, db_session, full=True)

    # Corrupt the stored checksum: a full scan must recompute it.
    row = db_session.query(File).filter_by(path="a.txt").one()
    row.checksum = "deadbeef"
    db_session.commit()
    (tmp_root / "b.txt").unlink()

    report = scan_provider(local_adapter, db_session, full=True)
    assert report.files_seen == 1
    assert report.files_unchanged == 1  # re-verified, not "updated"
    assert report.files_missing == 1
    assert (
        db_session.query(File).filter_by(path="a.txt").one().checksum
        == _sha(b"one")
    )
    assert (
        db_session.query(File)
        .filter_by(path="b.txt")
        .one()
        .availability_status
        == "missing"
    )


# -- freshness / availability ---------------------------------------------


def test_offline_provider_keeps_cached_metadata_stale(
    db_session, tmp_root, local_adapter
):
    _write(tmp_root, "keep.txt", b"data")
    scan_provider(local_adapter, db_session)

    # The root disappears (laptop off / drive unplugged): the next
    # scan is skipped, the indexed row stays visible — marked
    # OFFLINE + STALE, never Available, never deleted.
    shutil.rmtree(tmp_root)
    report = scan_provider(local_adapter, db_session)

    assert report.status == "skipped_offline"
    assert report.files_seen == 0
    row = db_session.query(File).filter_by(path="keep.txt").one()
    assert row.availability_status == "offline"
    assert row.metadata_freshness == "stale"
    assert db_session.get(Provider, "local-hdd").status == "offline"
    assert db_session.query(File).count() == 1


def test_symlink_escaping_root_is_unverified(
    db_session, tmp_root, local_adapter, tmp_path
):
    """Content that cannot be read through the adapter (symlink whose
    target is outside the root) is indexed with metadata verified
    but availability UNVERIFIED — never silently Available."""
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"secret")
    (tmp_root / "escape.txt").symlink_to(outside)
    _write(tmp_root, "ok.txt", b"ok")

    report = scan_provider(local_adapter, db_session)
    assert report.status == "completed"

    escaped = db_session.query(File).filter_by(path="escape.txt").one()
    assert escaped.checksum is None
    assert escaped.availability_status == "unverified"
    assert escaped.metadata_freshness == "fresh"  # metadata was seen
    assert (
        db_session.query(File).filter_by(path="ok.txt").one().availability_status
        == "available"
    )
    assert any("escape.txt" in err for err in report.errors)
