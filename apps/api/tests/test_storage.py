"""Phase 1 tests: adapter contract, registry, LocalAdapter safety.

Every test uses a temporary directory (``tmp_root``) and disposable
files. No test touches a real user folder, the D: drive, or any
personal data. No test relies on encryption — Phase 1 stores files
as-is by owner decision, and no test claims otherwise.
"""

import hashlib
import io
import os
import time

import pytest

from app.storage import (
    EntryAlreadyExistsError,
    EntryNotFoundError,
    InvalidPathError,
    LocalAdapter,
    PathOutsideRootError,
    ProviderRegistry,
    ProviderStatus,
    RcloneAdapter,
    RootMissingError,
    RootNotConfiguredError,
    SymlinkEscapeError,
    build_default_registry,
)
from app.storage.base import FileEntry
from app.storage.paths import resolve_within_root


# ---------------------------------------------------------------- contract

def test_local_adapter_implements_contract(local_adapter):
    caps = local_adapter.capabilities
    assert caps.supports_list is True
    assert caps.supports_upload is True
    assert caps.supports_download is True
    assert caps.supports_create_folder is True
    assert caps.supports_rename is True
    assert caps.supports_move is True
    assert caps.supports_copy is True
    assert caps.supports_delete is True
    assert caps.supports_streaming is True
    assert caps.supports_health_check is True
    assert caps.readonly is False
    # Unknown limit — must NOT be read as "unlimited".
    assert caps.max_file_size_bytes is None


def test_registry_registers_and_rejects_duplicates(local_adapter):
    registry = ProviderRegistry()
    registry.register(local_adapter)
    assert registry.get("local-hdd") is local_adapter
    assert len(registry.all()) == 1
    with pytest.raises(ValueError, match="already registered"):
        registry.register(local_adapter)


def test_registry_health_check_never_raises(tmp_path):
    registry = ProviderRegistry()
    registry.register(LocalAdapter(root=tmp_path / "missing-root"))
    results = registry.health_check_all()
    assert len(results) == 1
    assert results[0].status in (
        ProviderStatus.OFFLINE,
        ProviderStatus.UNKNOWN,
    )


def test_default_registry_has_local_provider_only(monkeypatch, tmp_path):
    monkeypatch.setenv("NEXCLOUD_LOCAL_ROOT", str(tmp_path / "root"))
    registry = build_default_registry()
    adapters = registry.all()
    assert len(adapters) == 1
    assert adapters[0].provider_id == "local-hdd"
    assert adapters[0].provider_type == "local"


def test_rclone_adapter_is_an_honest_skeleton():
    adapter = RcloneAdapter(
        remote_name="gdrive_personal",
        provider_id="gdrive-personal",
        name="Google Drive Personal",
    )
    assert adapter.capabilities.supports_upload is False
    assert adapter.capabilities.supports_download is False
    health = adapter.health_check()
    assert health.status is ProviderStatus.UNKNOWN
    assert "Phase 2" in health.message
    with pytest.raises(NotImplementedError, match="Phase 2"):
        adapter.list_entries()
    with pytest.raises(NotImplementedError, match="Phase 2"):
        adapter.upload("x.txt", io.BytesIO(b"x"))


# ------------------------------------------------------------------- health

def test_health_online_when_root_exists(local_adapter, tmp_root):
    health = local_adapter.health_check()
    assert health.status is ProviderStatus.ONLINE
    assert health.details["root"] == str(tmp_root.resolve())
    assert health.details["total_bytes"] > 0
    assert health.details["free_bytes"] >= 0


def test_health_offline_when_root_missing(tmp_path):
    adapter = LocalAdapter(root=tmp_path / "not-created-yet")
    health = adapter.health_check()
    assert health.status is ProviderStatus.OFFLINE
    assert "does not exist" in health.message


def test_health_unknown_when_root_not_absolute():
    # A relative path, reported as "not configured" instead of resolving against CWD.
    adapter = LocalAdapter(root="relative/NexCloudStorage")
    health = adapter.health_check()
    assert health.status is ProviderStatus.UNKNOWN
    assert "not an absolute path" in health.message


def test_missing_root_is_never_created_silently(tmp_path):
    adapter = LocalAdapter(root=tmp_path / "root")
    assert not (tmp_path / "root").exists()
    with pytest.raises(RootMissingError, match="owner approval"):
        adapter.list_entries()
    assert not (tmp_path / "root").exists()
    # Explicit approval creates it.
    created = adapter.ensure_root(create=True)
    assert created.is_dir()


def test_relative_root_is_rejected(tmp_path):
    adapter = LocalAdapter(root="relative/NexCloudStorage")
    with pytest.raises(RootNotConfiguredError):
        adapter.list_entries()


def test_disk_usage_reports_real_numbers(local_adapter):
    usage = local_adapter.disk_usage()
    assert usage.total_bytes > 0
    assert 0 <= usage.used_bytes <= usage.total_bytes
    assert 0 <= usage.free_bytes <= usage.total_bytes


# ------------------------------------------------------- path safety (core)

@pytest.mark.parametrize(
    "bad_path",
    [
        "../secret.txt",
        "a/../../secret.txt",
        "a/../b",  # even an in-root '..' is rejected outright
        "/etc/passwd",
        "/tmp/evil",
        "C:/Windows/secret.txt",
        "D:\\NexCloudStorage\\evil.txt",
        "a\\b.txt",
        "a\x00b.txt",
    ],
)
def test_traversal_and_absolute_paths_rejected(local_adapter, bad_path):
    with pytest.raises(
        (PathOutsideRootError, InvalidPathError, RootMissingError)
    ):
        local_adapter.stat(bad_path)


def test_resolve_rejects_absolute_and_drive_paths(tmp_root):
    with pytest.raises(InvalidPathError):
        resolve_within_root(tmp_root, "/etc/passwd")
    with pytest.raises(InvalidPathError):
        resolve_within_root(tmp_root, "C:/Windows/x.txt")
    with pytest.raises(PathOutsideRootError):
        resolve_within_root(tmp_root, "../outside.txt")


def test_symlink_file_escape_rejected(local_adapter, tmp_root, tmp_path):
    outside = tmp_path / "outside-secret.txt"
    outside.write_text("rahasia")
    link = tmp_root / "leak.txt"
    os.symlink(outside, link)
    # Listed (as a symlink entry) but unreadable: the target is outside.
    entries = local_adapter.list_entries()
    assert any(e.name == "leak.txt" and e.is_symlink for e in entries)
    with pytest.raises(SymlinkEscapeError):
        local_adapter.stat("leak.txt")
    with pytest.raises(SymlinkEscapeError):
        b"".join(local_adapter.download("leak.txt"))


def test_symlink_dir_escape_rejected(local_adapter, tmp_root, tmp_path):
    outside_dir = tmp_path / "outside-dir"
    outside_dir.mkdir()
    (outside_dir / "x.txt").write_text("x")
    os.symlink(outside_dir, tmp_root / "escape-dir")
    with pytest.raises(SymlinkEscapeError):
        local_adapter.list_entries("escape-dir")
    with pytest.raises(SymlinkEscapeError):
        local_adapter.stat("escape-dir/x.txt")


def test_symlink_inside_root_is_allowed(local_adapter, tmp_root):
    target = tmp_root / "real.txt"
    target.write_text("inside")
    os.symlink(target, tmp_root / "alias.txt")
    entry = local_adapter.stat("alias.txt")
    assert entry.is_symlink is True
    assert entry.name == "alias.txt"
    assert b"".join(local_adapter.download("alias.txt")) == b"inside"


def test_rename_and_delete_of_symlink_touch_the_link_not_target(
    local_adapter, tmp_root
):
    target = tmp_root / "real.txt"
    target.write_text("inside")
    os.symlink(target, tmp_root / "alias.txt")
    renamed = local_adapter.rename("alias.txt", "alias2.txt")
    assert renamed.is_symlink is True
    assert renamed.name == "alias2.txt"
    # The target file is untouched; only the link moved.
    assert (tmp_root / "real.txt").read_text() == "inside"
    assert not os.path.lexists(tmp_root / "alias.txt")
    local_adapter.delete("alias2.txt")
    assert (tmp_root / "real.txt").read_text() == "inside"


def test_operations_outside_root_rejected(local_adapter, tmp_path):
    # A hand-built absolute path must never be smuggled in as rel_path.
    with pytest.raises((InvalidPathError, PathOutsideRootError)):
        local_adapter.upload(
            str(tmp_path / "evil.txt"), io.BytesIO(b"evil")
        )


# ------------------------------------------------------------ basic file ops

def test_crud_roundtrip(local_adapter):
    assert local_adapter.list_entries() == []
    folder = local_adapter.create_folder("docs")
    assert folder.is_dir is True
    assert folder.rel_path == "docs"

    entry = local_adapter.upload("docs/hello.txt", io.BytesIO(b"halo"))
    assert entry.name == "hello.txt"
    assert entry.size_bytes == 4
    assert entry.is_dir is False

    assert b"".join(local_adapter.download("docs/hello.txt")) == b"halo"
    assert local_adapter.stat("docs/hello.txt").size_bytes == 4

    names = [e.name for e in local_adapter.list_entries("docs")]
    assert names == ["hello.txt"]

    renamed = local_adapter.rename("docs/hello.txt", "docs/hi.txt")
    assert renamed.rel_path == "docs/hi.txt"
    with pytest.raises(EntryNotFoundError):
        local_adapter.stat("docs/hello.txt")

    copied = local_adapter.copy("docs/hi.txt", "docs/hi-copy.txt")
    assert copied.size_bytes == 4
    assert b"".join(local_adapter.download("docs/hi-copy.txt")) == b"halo"

    local_adapter.delete("docs/hi.txt")
    with pytest.raises(EntryNotFoundError):
        local_adapter.stat("docs/hi.txt")
    local_adapter.delete("docs/hi-copy.txt")
    local_adapter.delete("docs")  # empty folder now
    assert local_adapter.list_entries() == []


def test_upload_verifies_declared_size(local_adapter):
    with pytest.raises(Exception, match="expected 10"):
        local_adapter.upload("bad.bin", io.BytesIO(b"short"), size=10)
    # No partial file left behind.
    with pytest.raises(EntryNotFoundError):
        local_adapter.stat("bad.bin")
    assert local_adapter.list_entries() == []


def test_upload_overwrites_existing_file(local_adapter):
    local_adapter.upload("a.txt", io.BytesIO(b"v1"))
    entry = local_adapter.upload("a.txt", io.BytesIO(b"v2-longer"))
    assert entry.size_bytes == 9  # len("v2-longer")
    assert b"".join(local_adapter.download("a.txt")) == b"v2-longer"


def test_streaming_large_file_is_not_loaded_whole(local_adapter):
    # 5 MiB of deterministic bytes, uploaded + downloaded in chunks.
    payload = (b"abcdefgh" * 655360)  # exactly 5 MiB
    assert len(payload) == 5 * 1024 * 1024
    local_adapter.upload("big.bin", io.BytesIO(payload))
    digest = hashlib.sha256()
    total = 0
    for chunk in local_adapter.download("big.bin"):
        assert len(chunk) <= 1024 * 1024
        digest.update(chunk)
        total += len(chunk)
    assert total == len(payload)
    assert digest.hexdigest() == hashlib.sha256(payload).hexdigest()


def test_rename_onto_existing_is_refused(local_adapter):
    local_adapter.upload("a.txt", io.BytesIO(b"a"))
    local_adapter.upload("b.txt", io.BytesIO(b"b"))
    with pytest.raises(EntryAlreadyExistsError):
        local_adapter.rename("a.txt", "b.txt")
    assert b"".join(local_adapter.download("b.txt")) == b"b"


def test_delete_refuses_non_empty_folder(local_adapter):
    local_adapter.create_folder("docs")
    local_adapter.upload("docs/f.txt", io.BytesIO(b"x"))
    with pytest.raises(Exception, match="not empty"):
        local_adapter.delete("docs")
    # Nothing was deleted.
    assert local_adapter.stat("docs/f.txt").size_bytes == 1


def test_delete_root_is_refused(local_adapter):
    with pytest.raises(Exception, match="root itself"):
        local_adapter.delete("")


def test_create_folder_twice_is_refused(local_adapter):
    local_adapter.create_folder("docs")
    with pytest.raises(EntryAlreadyExistsError):
        local_adapter.create_folder("docs")


def test_stat_missing_raises_not_found(local_adapter):
    with pytest.raises(EntryNotFoundError):
        local_adapter.stat("nope.txt")


def test_download_folder_is_refused(local_adapter):
    local_adapter.create_folder("docs")
    with pytest.raises(EntryNotFoundError, match="not a file"):
        b"".join(local_adapter.download("docs"))


def test_copy_folder_is_not_supported(local_adapter):
    local_adapter.create_folder("docs")
    local_adapter.upload("docs/f.txt", io.BytesIO(b"x"))
    with pytest.raises(Exception, match="not supported"):
        local_adapter.copy("docs", "docs-copy")


# --------------------------------------------------------------------- scan

def test_scan_lists_tree_and_filters_by_mtime(local_adapter, tmp_root):
    local_adapter.create_folder("a/b")
    local_adapter.upload("a/f1.txt", io.BytesIO(b"1"))
    local_adapter.upload("a/b/f2.txt", io.BytesIO(b"22"))
    local_adapter.upload("top.txt", io.BytesIO(b"333"))

    all_entries = local_adapter.scan()
    rels = sorted(e.rel_path for e in all_entries)
    assert rels == ["a", "a/b", "a/b/f2.txt", "a/f1.txt", "top.txt"]
    assert all(isinstance(e, FileEntry) for e in all_entries)

    # Nothing changed after "now" -> empty incremental scan.
    assert local_adapter.scan(since=time.time() + 60) == []

    # Touch one file with an explicit future mtime, then only it (and
    # possibly its parents) is new. (Phase 8: previously this relied
    # on time.sleep(0.05) + wall clock and flaked under load when
    # the full suite ran — the write's mtime could land within the
    # same timestamp tick as the `before` sample. Setting mtimes
    # explicitly removes the race; the scan(since=...) behaviour
    # under test is unchanged.)
    import os

    now = time.time()
    target = tmp_root / "a" / "f1.txt"
    target.write_text("1-updated")
    os.utime(target, (now + 10, now + 10))
    recent = {e.rel_path for e in local_adapter.scan(since=now + 5)}
    assert "a/f1.txt" in recent
    assert "top.txt" not in recent
    assert "a/b/f2.txt" not in recent


def test_scan_does_not_follow_symlinked_dirs(local_adapter, tmp_root, tmp_path):
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    (outside_dir / "secret.txt").write_text("s")
    os.symlink(outside_dir, tmp_root / "linkdir")
    local_adapter.upload("real.txt", io.BytesIO(b"r"))

    rels = {e.rel_path for e in local_adapter.scan()}
    assert "real.txt" in rels
    assert "linkdir" in rels  # reported as an entry, not descended into
    assert "linkdir/secret.txt" not in rels
    assert "outside/secret.txt" not in rels
