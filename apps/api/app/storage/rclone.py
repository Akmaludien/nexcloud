"""Rclone-backed adapter — SKELETON ONLY (Phase 1).

Decision (Phase 1 scope): the full Rclone integration is Phase 2 work.
This module exists so the shape of that work is visible and so nothing
pretends to be implemented. Every operation raises
``NotImplementedError``; the capability flags are all False; health
reports UNKNOWN with an explicit message.

Hard rules carried forward from the Handover (Part 12.3) — these apply
when this adapter is actually built in Phase 2:

- Rclone RC is NEVER exposed: bind localhost only, frontend never
  connects to it, the backend only exposes allowlisted operations.
- No arbitrary shell commands: Rclone must be driven via its library /
  structured invocation with fixed arguments, never by concatenating
  user input into a command line.
- No credentials in code, logs or API responses.
"""

from __future__ import annotations

from typing import BinaryIO, Iterator

from .base import (
    DiskUsage,
    FileEntry,
    ProviderHealth,
    ProviderStatus,
    StorageAdapter,
    _now_iso,
)
from .capabilities import NOT_IMPLEMENTED_CAPABILITIES, Capability

_NOT_IMPLEMENTED_MSG = (
    "Rclone-backed providers (Google Drive, MEGA) are Phase 2 work — "
    "this adapter is a skeleton only. Rclone RC is never exposed and "
    "no shell command is run from here."
)


class RcloneAdapter(StorageAdapter):
    """Placeholder for a future Rclone-backed provider.

    ``remote_name`` is the Rclone remote name (e.g. ``gdrive_personal``)
    — it is only an identifier here; no remote is contacted.
    """

    provider_type = "rclone"

    def __init__(
        self, remote_name: str, *, provider_id: str, name: str
    ) -> None:
        self.provider_id = provider_id
        self.name = name
        self.remote_name = remote_name

    @property
    def capabilities(self) -> Capability:
        return NOT_IMPLEMENTED_CAPABILITIES

    def connect(self) -> ProviderHealth:
        return self.health_check()

    def disconnect(self) -> None:
        return None

    def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider_id=self.provider_id,
            status=ProviderStatus.UNKNOWN,
            message=_NOT_IMPLEMENTED_MSG,
            last_checked_at=_now_iso(),
            details={"remote_name": self.remote_name},
        )

    def list_entries(self, rel_path: str = "") -> list[FileEntry]:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def stat(self, rel_path: str) -> FileEntry:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def disk_usage(self) -> DiskUsage:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def scan(
        self, rel_path: str = "", since: float | None = None
    ) -> list[FileEntry]:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def upload(
        self, rel_path: str, stream: BinaryIO, size: int | None = None
    ) -> FileEntry:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def download(self, rel_path: str) -> Iterator[bytes]:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def create_folder(self, rel_path: str) -> FileEntry:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def rename(self, src_rel: str, dst_rel: str) -> FileEntry:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def move(self, src_rel: str, dst_rel: str) -> FileEntry:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def copy(self, src_rel: str, dst_rel: str) -> FileEntry:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def delete(self, rel_path: str) -> None:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)
