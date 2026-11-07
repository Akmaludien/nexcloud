"""Local HDD adapter (Phase 1).

The laptop's configured folder (default ``D:/NexCloudStorage`` on
Windows) as a first-class storage provider (PRD v1.1.0 §2.2, §4.2).

Safety rules — all enforced here, not left to callers:

- Every filesystem operation is confined to the configured root via
  ``paths.resolve_within_root`` (traversal + symlink escape rejected).
- The adapter NEVER creates the root on its own. If the root does not
  exist, operations raise ``RootMissingError``; creating it requires
  explicit owner approval — either ``ensure_root(create=True)`` or the
  ``NEXCLOUD_LOCAL_AUTO_CREATE=1`` setting. The adapter never indexes
  or touches anything outside the root (never the whole D: drive).
- Uploads are atomic: stream to a temp file in the destination folder,
  verify the size when known, then ``os.replace`` into place. A failed
  upload leaves no partial file behind.
- Downloads stream in 1 MiB chunks; files are never loaded fully
  into RAM.
- Deletes refuse non-empty folders (no recursive delete in Phase 1).
- No encryption is performed here — deferred by owner decision
  (6 Nov 2026). Files are stored as-is; nothing may claim otherwise.
"""

from __future__ import annotations

import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO, Iterator

from .base import (
    DiskUsage,
    FileEntry,
    ProviderHealth,
    ProviderStatus,
    StorageAdapter,
    _now_iso,
)
from .capabilities import LOCAL_CAPABILITIES, Capability
from .errors import (
    EntryAlreadyExistsError,
    EntryNotFoundError,
    ProviderError,
    RootMissingError,
)
from .paths import resolve_root, resolve_within_root, validate_rel_path

CHUNK_SIZE = 1024 * 1024  # 1 MiB streaming chunks


def _iso_from_mtime(mtime: float) -> str:
    return datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()


class LocalAdapter(StorageAdapter):
    provider_type = "local"

    def __init__(
        self,
        root: str | Path,
        *,
        provider_id: str = "local-hdd",
        name: str = "My Laptop HDD",
        auto_create_root: bool = False,
    ) -> None:
        self.provider_id = provider_id
        self.name = name
        self._root = Path(root)
        self._auto_create_root = auto_create_root

    # -- configuration ------------------------------------------------------

    @property
    def root(self) -> Path:
        """Configured root as given (may be relative/unusable — see
        ``health_check``; use ``root_resolved`` for the real path)."""
        return self._root

    def root_resolved(self) -> Path:
        return resolve_root(self._root)

    def ensure_root(self, create: bool | None = None) -> Path:
        """Return the resolved root, creating it only with explicit
        approval. ``create=True`` = owner approved creation (setup
        step, never called silently by an operation)."""
        root = self.root_resolved()
        if root.exists():
            if not root.is_dir():
                raise ProviderError(
                    f"local storage root {root} exists but is not a folder"
                )
            return root
        do_create = self._auto_create_root if create is None else create
        if not do_create:
            raise RootMissingError(
                f"local storage root {root} does not exist yet — "
                "create it only with owner approval "
                "(ensure_root(create=True) or NEXCLOUD_LOCAL_AUTO_CREATE=1)"
            )
        root.mkdir(parents=True, exist_ok=True)
        return root

    # -- capabilities -------------------------------------------------------

    @property
    def capabilities(self) -> Capability:
        return LOCAL_CAPABILITIES

    # -- lifecycle / health -------------------------------------------------

    def connect(self) -> ProviderHealth:
        return self.health_check()

    def disconnect(self) -> None:
        return None

    def health_check(self) -> ProviderHealth:
        try:
            root = self.root_resolved()
        except ProviderError as exc:
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.UNKNOWN,
                message=str(exc),
                last_checked_at=_now_iso(),
                details={"root": str(self._root)},
            )
        if not root.exists():
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.OFFLINE,
                message=(
                    f"local storage root {root} does not exist yet — "
                    "create it only with owner approval"
                ),
                last_checked_at=_now_iso(),
                details={"root": str(root), "exists": False},
            )
        if not root.is_dir():
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.DEGRADED,
                message=f"local storage root {root} is not a folder",
                last_checked_at=_now_iso(),
                details={"root": str(root)},
            )
        try:
            usage = self.disk_usage()
        except ProviderError as exc:
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.DEGRADED,
                message=f"root is present but disk usage failed: {exc}",
                last_checked_at=_now_iso(),
                details={"root": str(root)},
            )
        return ProviderHealth(
            provider_id=self.provider_id,
            status=ProviderStatus.ONLINE,
            message=f"local storage root {root} is available",
            last_checked_at=_now_iso(),
            details={"root": str(root), "exists": True, **usage.to_dict()},
        )

    # -- internal helpers ---------------------------------------------------

    def _resolve(self, rel_path: str) -> Path:
        """Resolve a relative path inside the root (root must exist).

        The returned path is fully resolved (symlinks followed) — use
        it for READING/WRITING content. For operations that must act on
        the link itself (rename, delete), use ``_lexical`` instead:
        resolving first would silently operate on the link target.
        """
        self.ensure_root()
        return resolve_within_root(self._root, rel_path)

    def _lexical(self, rel_path: str) -> Path:
        """The requested path joined to the resolved root WITHOUT
        following symlinks — describes the entry the caller named
        (a symlink stays a symlink). Call ``_resolve`` first so an
        escaping symlink is rejected before this path is used."""
        rel = validate_rel_path(rel_path)
        root = self.root_resolved()
        return (root / rel) if rel else root

    def _entry(self, path: Path, rel: str) -> FileEntry:
        st = path.lstat()
        is_dir = path.is_dir() and not path.is_symlink()
        return FileEntry(
            provider_id=self.provider_id,
            rel_path=rel,
            name=path.name,
            is_dir=is_dir,
            size_bytes=0 if is_dir else st.st_size,
            modified_at=_iso_from_mtime(st.st_mtime),
            is_symlink=path.is_symlink(),
        )

    def _rel_of(self, path: Path) -> str:
        root = self.root_resolved()
        return path.relative_to(root).as_posix()

    def _require_entry(self, path: Path, rel: str) -> None:
        if not os.path.lexists(path):
            raise EntryNotFoundError(
                f"no file or folder at {rel!r} in provider {self.provider_id}"
            )

    # -- browsing -----------------------------------------------------------

    def list_entries(self, rel_path: str = "") -> list[FileEntry]:
        target = self._resolve(rel_path)
        if not target.is_dir():
            raise EntryNotFoundError(
                f"{validate_rel_path(rel_path)!r} is not a folder "
                f"in provider {self.provider_id}"
            )
        rel_base = validate_rel_path(rel_path)
        entries: list[FileEntry] = []
        with os.scandir(target) as it:
            for child in it:
                child_path = Path(child.path)
                child_rel = (
                    f"{rel_base}/{child.name}" if rel_base else child.name
                )
                entries.append(self._entry(child_path, child_rel))
        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        return entries

    def stat(self, rel_path: str) -> FileEntry:
        rel = validate_rel_path(rel_path)
        self._resolve(rel)  # rejects traversal / symlink escape
        path = self._lexical(rel)
        self._require_entry(path, rel)
        return self._entry(path, rel)

    def disk_usage(self) -> DiskUsage:
        root = self.ensure_root()
        total, used, free = shutil.disk_usage(root)
        return DiskUsage(
            total_bytes=total, used_bytes=used, free_bytes=free
        )

    def scan(
        self, rel_path: str = "", since: float | None = None
    ) -> list[FileEntry]:
        """Walk the tree without following symlinks.

        Symlinked folders are reported as entries but never descended
        into; symlinked files are reported with ``is_symlink=True`` and
        are only readable via ``download``/``stat`` when their target
        resolves inside the root (see ``paths``).
        """
        top = self._resolve(rel_path)
        if not top.is_dir():
            raise EntryNotFoundError(
                f"{validate_rel_path(rel_path)!r} is not a folder "
                f"in provider {self.provider_id}"
            )
        found: list[FileEntry] = []
        for dirpath, dirnames, filenames in os.walk(top, followlinks=False):
            dir_path = Path(dirpath)
            # Never descend into symlinked folders; report them as entries.
            for dirname in list(dirnames):
                child = dir_path / dirname
                if child.is_symlink():
                    dirnames.remove(dirname)
                    rel = self._rel_of(child)
                    entry = self._entry(child, rel)
                    if since is None or os.lstat(child).st_mtime > since:
                        found.append(entry)
            for filename in filenames:
                child = dir_path / filename
                rel = self._rel_of(child)
                if since is not None and os.lstat(child).st_mtime <= since:
                    continue
                found.append(self._entry(child, rel))
            # Directories themselves (excluding the scan root).
            if dir_path != top:
                rel = self._rel_of(dir_path)
                if since is None or os.lstat(dir_path).st_mtime > since:
                    found.append(self._entry(dir_path, rel))
        found.sort(key=lambda e: e.rel_path)
        return found

    # -- mutations ----------------------------------------------------------

    def upload(
        self, rel_path: str, stream: BinaryIO, size: int | None = None
    ) -> FileEntry:
        rel = validate_rel_path(rel_path)
        if rel == "":
            raise EntryNotFoundError("cannot upload to the root itself")
        target = self._resolve(rel)
        parent = target.parent
        parent.mkdir(parents=True, exist_ok=True)
        tmp_name = f".nexcloud-upload-{uuid.uuid4().hex}.tmp"
        tmp_path = parent / tmp_name
        written = 0
        try:
            with open(tmp_path, "wb") as out:
                while True:
                    chunk = stream.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    out.write(chunk)
                    written += len(chunk)
            if size is not None and written != size:
                tmp_path.unlink(missing_ok=True)
                raise ProviderError(
                    f"upload of {rel!r} wrote {written} bytes, "
                    f"expected {size} — partial file discarded"
                )
            os.replace(tmp_path, target)
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise
        return self.stat(rel)

    def download(self, rel_path: str) -> Iterator[bytes]:
        # Validate eagerly — before any chunk is yielded.
        rel = validate_rel_path(rel_path)
        target = self._resolve(rel)
        self._require_entry(target, rel)
        if target.is_dir():
            raise EntryNotFoundError(
                f"{rel!r} is a folder, not a file, "
                f"in provider {self.provider_id}"
            )

        def _stream() -> Iterator[bytes]:
            with open(target, "rb") as fh:
                while True:
                    chunk = fh.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    yield chunk

        return _stream()

    def create_folder(self, rel_path: str) -> FileEntry:
        rel = validate_rel_path(rel_path)
        if rel == "":
            raise EntryAlreadyExistsError("the root folder already exists")
        target = self._resolve(rel)
        if os.path.lexists(target):
            raise EntryAlreadyExistsError(
                f"an entry already exists at {rel!r} "
                f"in provider {self.provider_id}"
            )
        target.mkdir(parents=True, exist_ok=False)
        return self.stat(rel)

    def rename(self, src_rel: str, dst_rel: str) -> FileEntry:
        src = validate_rel_path(src_rel)
        dst = validate_rel_path(dst_rel)
        if dst == "":
            raise EntryAlreadyExistsError("cannot rename onto the root")
        src_resolved = self._resolve(src)
        self._require_entry(src_resolved, src)
        dst_resolved = self._resolve(dst)
        if os.path.lexists(dst_resolved):
            raise EntryAlreadyExistsError(
                f"an entry already exists at {dst!r} "
                f"in provider {self.provider_id}"
            )
        # Rename the entry itself (lexical path): renaming the
        # resolved path would rename a symlink's TARGET instead.
        src_lex = self._lexical(src)
        dst_lex = self._lexical(dst)
        dst_lex.parent.mkdir(parents=True, exist_ok=True)
        os.rename(src_lex, dst_lex)
        return self.stat(dst)

    def move(self, src_rel: str, dst_rel: str) -> FileEntry:
        return self.rename(src_rel, dst_rel)

    def copy(self, src_rel: str, dst_rel: str) -> FileEntry:
        src = validate_rel_path(src_rel)
        dst = validate_rel_path(dst_rel)
        if dst == "":
            raise EntryAlreadyExistsError("cannot copy onto the root")
        src_path = self._resolve(src)
        self._require_entry(src_path, src)
        if src_path.is_dir():
            raise ProviderError(
                "copy of folders is not supported in Phase 1 "
                "(copy one file at a time)"
            )
        dst_path = self._resolve(dst)
        if os.path.lexists(dst_path):
            raise EntryAlreadyExistsError(
                f"an entry already exists at {dst!r} "
                f"in provider {self.provider_id}"
            )
        with open(src_path, "rb") as stream:
            return self.upload(dst, stream)

    def delete(self, rel_path: str) -> None:
        rel = validate_rel_path(rel_path)
        if rel == "":
            raise ProviderError("cannot delete the storage root itself")
        self._resolve(rel)  # rejects traversal / symlink escape
        # Delete the entry itself (lexical path): unlinking the
        # resolved path would delete a symlink's TARGET instead.
        target = self._lexical(rel)
        self._require_entry(target, rel)
        if target.is_dir() and not target.is_symlink():
            try:
                target.rmdir()  # only succeeds when the folder is empty
            except OSError as exc:
                raise ProviderError(
                    f"cannot delete folder {rel!r}: it is not empty "
                    "(recursive delete is not offered in Phase 1)"
                ) from exc
        else:
            target.unlink()
