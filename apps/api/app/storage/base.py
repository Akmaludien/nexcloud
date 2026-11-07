"""Common storage-adapter contract (Phase 1).

Every provider — local HDD now, Rclone-backed Google Drive / MEGA in
Phase 2 — implements this interface (PRD v1.1.0 §4.1, Handover Part 5).
The contract is intentionally SYNC: Phase 0/1 file I/O is plain
filesystem work, and FastAPI runs sync endpoints in a threadpool. If a
future provider needs true async I/O, it can run its blocking calls in
the same way instead of changing this contract.

Design notes:

- All paths are RELATIVE to the provider root (``""`` / ``"."`` = root).
  Absolute paths are rejected by ``paths.resolve_within_root``.
- ``download`` returns an iterator of byte chunks (streaming) — a
  large file must never be loaded fully into RAM.
- ``upload`` writes to a temporary file inside the destination folder
  and renames it into place only after the write (and size check)
  succeeds, so a failed upload never leaves a partial file behind.
- No method here encrypts anything. Encryption is DEFERRED by owner
  decision (6 Nov 2026): files stored through these adapters are NOT
  encrypted by NexCloud in Phase 1, and nothing in this module may
  claim otherwise.
- No method here performs routing, replication or cross-provider moves
  — those are Phase 4/5 concerns.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import BinaryIO, Iterator

from .capabilities import Capability


class ProviderStatus(str, Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    DEGRADED = "degraded"
    AUTH_REQUIRED = "auth_required"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ProviderHealth:
    provider_id: str
    status: ProviderStatus
    message: str
    last_checked_at: str
    details: dict | None = None

    def to_dict(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "status": self.status.value,
            "message": self.message,
            "last_checked_at": self.last_checked_at,
            "details": self.details or {},
        }


@dataclass(frozen=True)
class DiskUsage:
    total_bytes: int
    used_bytes: int
    free_bytes: int

    def to_dict(self) -> dict:
        return {
            "total_bytes": self.total_bytes,
            "used_bytes": self.used_bytes,
            "free_bytes": self.free_bytes,
        }


@dataclass(frozen=True)
class FileEntry:
    """One file/folder as seen by a provider.

    ``rel_path`` is POSIX-style and relative to the provider root.
    ``checksum`` is None in Phase 1 — integrity verification is a
    Phase 3/4 concern; no hash is computed (or claimed) here.
    """

    provider_id: str
    rel_path: str
    name: str
    is_dir: bool
    size_bytes: int
    modified_at: str
    is_symlink: bool = False
    checksum: str | None = None

    def to_dict(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "rel_path": self.rel_path,
            "name": self.name,
            "is_dir": self.is_dir,
            "size_bytes": self.size_bytes,
            "modified_at": self.modified_at,
            "is_symlink": self.is_symlink,
            "checksum": self.checksum,
        }


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class StorageAdapter(ABC):
    """Common interface every storage provider must implement."""

    provider_id: str
    provider_type: str
    name: str

    @property
    @abstractmethod
    def capabilities(self) -> Capability:
        """What this provider can actually do (from implementation)."""

    # -- lifecycle / health -------------------------------------------------

    @abstractmethod
    def connect(self) -> ProviderHealth:
        """Establish the provider connection; report real health."""

    @abstractmethod
    def disconnect(self) -> None:
        """Release the provider connection (no-op for local disk)."""

    @abstractmethod
    def health_check(self) -> ProviderHealth:
        """Cheap liveness/capacity probe. Must not raise for an
        unhealthy provider — it reports OFFLINE/UNKNOWN instead."""

    # -- browsing -----------------------------------------------------------

    @abstractmethod
    def list_entries(self, rel_path: str = "") -> list[FileEntry]:
        """List the direct children of a folder inside the provider."""

    @abstractmethod
    def stat(self, rel_path: str) -> FileEntry:
        """Metadata for one file/folder."""

    @abstractmethod
    def disk_usage(self) -> DiskUsage:
        """Capacity of the underlying storage."""

    @abstractmethod
    def scan(self, rel_path: str = "", since: float | None = None) -> list[FileEntry]:
        """Walk the tree under ``rel_path`` (no symlink following).

        ``since`` (unix timestamp, optional) returns only entries
        modified after that time — the primitive Phase 3 incremental
        indexing will build on. Full metadata indexing is Phase 3;
        this is a raw scan, not an index.
        """

    # -- mutations ----------------------------------------------------------

    @abstractmethod
    def upload(
        self, rel_path: str, stream: BinaryIO, size: int | None = None
    ) -> FileEntry:
        """Store ``stream`` at ``rel_path`` (streaming, atomic via
        temp-file + rename). Overwrites an existing file."""

    @abstractmethod
    def download(self, rel_path: str) -> Iterator[bytes]:
        """Stream a file's bytes in chunks. Path is validated eagerly
        (before the first chunk is yielded)."""

    @abstractmethod
    def create_folder(self, rel_path: str) -> FileEntry:
        """Create a folder (parents inside the root are created)."""

    @abstractmethod
    def rename(self, src_rel: str, dst_rel: str) -> FileEntry:
        """Rename/move an entry within the same provider. The
        destination must not already exist."""

    @abstractmethod
    def move(self, src_rel: str, dst_rel: str) -> FileEntry:
        """Move within the same provider (same semantics as rename)."""

    @abstractmethod
    def copy(self, src_rel: str, dst_rel: str) -> FileEntry:
        """Copy an entry within the same provider (streaming)."""

    @abstractmethod
    def delete(self, rel_path: str) -> None:
        """Delete a file, or an EMPTY folder. Non-empty folders are
        refused — recursive delete is deliberately not offered in
        Phase 1 (data safety: no destructive bulk operation yet)."""
