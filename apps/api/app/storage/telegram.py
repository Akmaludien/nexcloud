"""Native Telegram Storage adapter (Phase 2 - No Rclone).

Uses Telegram Bot API as a free personal storage provider (unlimited cloud).
Files are sent as documents to a private chat or channel.
Credentials (bot_token and chat_id) are stored in the settings table.
"""

from __future__ import annotations

import io
import json
import os
import time
from typing import BinaryIO, Iterator

import httpx

from .base import (
    DiskUsage,
    FileEntry,
    ProviderHealth,
    ProviderStatus,
    StorageAdapter,
    _now_iso,
)
from .capabilities import Capability
from .errors import (
    EntryAlreadyExistsError,
    EntryNotFoundError,
    ProviderError,
)


class TelegramAdapter(StorageAdapter):
    """StorageAdapter implementation using Telegram Bot API."""

    provider_type = "telegram"

    def __init__(
        self,
        provider_id: str,
        name: str,
        bot_token: str,
        chat_id: str,
    ) -> None:
        self.provider_id = provider_id
        self.name = name
        self._bot_token = bot_token.strip()
        self._chat_id = chat_id.strip()
        self._base_url = f"https://api.telegram.org/bot{self._bot_token}"
        self._file_url = f"https://api.telegram.org/file/bot{self._bot_token}"
        # In-memory mapping of rel_path -> {file_id, size, modified_at}
        # In production this syncs with SQLite metadata
        self._files: dict[str, dict] = {}
        self._folders: set[str] = set()

    @property
    def capabilities(self) -> Capability:
        return Capability(
            supports_list=True,
            supports_upload=True,
            supports_download=True,
            supports_create_folder=True,
            supports_rename=True,
            supports_move=True,
            supports_copy=True,
            supports_delete=True,
            supports_streaming=True,
            supports_health_check=True,
        )

    def connect(self) -> ProviderHealth:
        try:
            with httpx.Client(timeout=10.0) as client:
                res = client.get(f"{self._base_url}/getMe")
                data = res.json()
                if not data.get("ok"):
                    return ProviderHealth(
                        provider_id=self.provider_id,
                        status=ProviderStatus.AUTH_REQUIRED,
                        message=f"Bot token Telegram tidak valid: {data.get('description', '')}",
                        last_checked_at=_now_iso(),
                    )
                bot_user = data.get("result", {}).get("username", "bot")
                return ProviderHealth(
                    provider_id=self.provider_id,
                    status=ProviderStatus.ONLINE,
                    message=f"Terhubung ke bot @{bot_user} (chat {self._chat_id})",
                    last_checked_at=_now_iso(),
                )
        except Exception as exc:
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.OFFLINE,
                message=f"Koneksi Telegram gagal: {exc}",
                last_checked_at=_now_iso(),
            )

    def disconnect(self) -> None:
        pass

    def health_check(self) -> ProviderHealth:
        return self.connect()

    def disk_usage(self) -> DiskUsage:
        # Telegram has unlimited capacity; report 10 TB virtual ceiling
        total = 10 * 1024 * 1024 * 1024 * 1024
        used = sum(f.get("size", 0) for f in self._files.values())
        return DiskUsage(
            total_bytes=total,
            used_bytes=used,
            free_bytes=total - used,
        )

    def list_entries(self, rel_path: str = "") -> list[FileEntry]:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        entries: list[FileEntry] = []

        # Find direct child folders
        seen_dirs = set()
        for folder in self._folders:
            if clean_rel:
                if folder.startswith(clean_rel + "/") and folder != clean_rel:
                    sub = folder[len(clean_rel) + 1 :]
                    top_sub = sub.split("/")[0]
                    dir_path = f"{clean_rel}/{top_sub}"
                    if dir_path not in seen_dirs:
                        seen_dirs.add(dir_path)
                        entries.append(
                            FileEntry(
                                provider_id=self.provider_id,
                                rel_path=dir_path,
                                name=top_sub,
                                is_dir=True,
                                size_bytes=0,
                                modified_at=_now_iso(),
                            )
                        )
            else:
                top_sub = folder.split("/")[0]
                if top_sub not in seen_dirs:
                    seen_dirs.add(top_sub)
                    entries.append(
                        FileEntry(
                            provider_id=self.provider_id,
                            rel_path=top_sub,
                            name=top_sub,
                            is_dir=True,
                            size_bytes=0,
                            modified_at=_now_iso(),
                        )
                    )

        # Find direct child files
        for f_path, meta in self._files.items():
            if clean_rel:
                if f_path.startswith(clean_rel + "/"):
                    sub = f_path[len(clean_rel) + 1 :]
                    if "/" not in sub:
                        entries.append(
                            FileEntry(
                                provider_id=self.provider_id,
                                rel_path=f_path,
                                name=sub,
                                is_dir=False,
                                size_bytes=meta.get("size", 0),
                                modified_at=meta.get("modified_at", _now_iso()),
                            )
                        )
            else:
                if "/" not in f_path:
                    entries.append(
                        FileEntry(
                            provider_id=self.provider_id,
                            rel_path=f_path,
                            name=f_path,
                            is_dir=False,
                            size_bytes=meta.get("size", 0),
                            modified_at=meta.get("modified_at", _now_iso()),
                        )
                    )

        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        return entries

    def stat(self, rel_path: str) -> FileEntry:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        if not clean_rel or clean_rel == ".":
            return FileEntry(
                provider_id=self.provider_id,
                rel_path="",
                name="",
                is_dir=True,
                size_bytes=0,
                modified_at=_now_iso(),
            )
        if clean_rel in self._folders:
            return FileEntry(
                provider_id=self.provider_id,
                rel_path=clean_rel,
                name=os.path.basename(clean_rel),
                is_dir=True,
                size_bytes=0,
                modified_at=_now_iso(),
            )
        if clean_rel in self._files:
            meta = self._files[clean_rel]
            return FileEntry(
                provider_id=self.provider_id,
                rel_path=clean_rel,
                name=os.path.basename(clean_rel),
                is_dir=False,
                size_bytes=meta.get("size", 0),
                modified_at=meta.get("modified_at", _now_iso()),
            )
        raise EntryNotFoundError(self.provider_id, rel_path)

    def scan(self, rel_path: str = "", since: float | None = None) -> list[FileEntry]:
        results: list[FileEntry] = []
        clean_rel = rel_path.strip("/").replace("\\", "/")

        for folder in self._folders:
            if not clean_rel or folder.startswith(clean_rel + "/"):
                results.append(
                    FileEntry(
                        provider_id=self.provider_id,
                        rel_path=folder,
                        name=os.path.basename(folder),
                        is_dir=True,
                        size_bytes=0,
                        modified_at=_now_iso(),
                    )
                )

        for f_path, meta in self._files.items():
            if not clean_rel or f_path.startswith(clean_rel + "/"):
                results.append(
                    FileEntry(
                        provider_id=self.provider_id,
                        rel_path=f_path,
                        name=os.path.basename(f_path),
                        is_dir=False,
                        size_bytes=meta.get("size", 0),
                        modified_at=meta.get("modified_at", _now_iso()),
                    )
                )
        return results

    def create_folder(self, rel_path: str) -> FileEntry:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        if clean_rel:
            self._folders.add(clean_rel)
            # Add parents
            parts = clean_rel.split("/")
            for i in range(1, len(parts)):
                self._folders.add("/".join(parts[:i]))
        return self.stat(clean_rel)

    def upload(
        self, rel_path: str, stream: BinaryIO, size: int | None = None
    ) -> FileEntry:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        parent_dir = os.path.dirname(clean_rel)
        if parent_dir:
            self.create_folder(parent_dir)

        filename = os.path.basename(clean_rel)
        content = stream.read()
        file_size = len(content)

        # Upload to Telegram sendDocument
        try:
            with httpx.Client(timeout=60.0) as client:
                files = {"document": (filename, content)}
                data = {
                    "chat_id": self._chat_id,
                    "caption": f"NexCloud: {clean_rel}",
                }
                res = client.post(
                    f"{self._base_url}/sendDocument", data=data, files=files
                )
                payload = res.json()
                if not payload.get("ok"):
                    raise ProviderError(
                        self.provider_id,
                        f"Gagal upload ke Telegram: {payload.get('description', '')}",
                    )
                doc = payload.get("result", {}).get("document", {})
                file_id = doc.get("file_id")

                self._files[clean_rel] = {
                    "file_id": file_id,
                    "size": file_size,
                    "modified_at": _now_iso(),
                }
        except Exception as exc:
            raise ProviderError(
                self.provider_id,
                f"Kesalahan koneksi saat upload Telegram: {exc}",
            ) from exc

        return self.stat(clean_rel)

    def download(self, rel_path: str) -> Iterator[bytes]:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        if clean_rel not in self._files:
            raise EntryNotFoundError(self.provider_id, rel_path)

        file_id = self._files[clean_rel]["file_id"]
        try:
            with httpx.Client(timeout=30.0) as client:
                # 1. Get file path
                res = client.get(
                    f"{self._base_url}/getFile", params={"file_id": file_id}
                )
                payload = res.json()
                if not payload.get("ok"):
                    raise ProviderError(
                        self.provider_id,
                        f"Gagal mengambil metadata berkas Telegram: {payload.get('description')}",
                    )
                file_path = payload["result"]["file_path"]

                # 2. Download bytes
                with client.stream("GET", f"{self._file_url}/{file_path}") as stream:
                    for chunk in stream.iter_bytes(chunk_size=1024 * 1024):
                        yield chunk
        except Exception as exc:
            raise ProviderError(
                self.provider_id,
                f"Gagal mengunduh berkas dari Telegram: {exc}",
            ) from exc

    def rename(self, src_rel: str, dst_rel: str) -> FileEntry:
        clean_src = src_rel.strip("/").replace("\\", "/")
        clean_dst = dst_rel.strip("/").replace("\\", "/")

        if clean_src not in self._files:
            raise EntryNotFoundError(self.provider_id, src_rel)
        if clean_dst in self._files:
            raise EntryAlreadyExistsError(self.provider_id, dst_rel)

        meta = self._files.pop(clean_src)
        self._files[clean_dst] = meta
        return self.stat(clean_dst)

    def move(self, src_rel: str, dst_rel: str) -> FileEntry:
        return self.rename(src_rel, dst_rel)

    def copy(self, src_rel: str, dst_rel: str) -> FileEntry:
        clean_src = src_rel.strip("/").replace("\\", "/")
        clean_dst = dst_rel.strip("/").replace("\\", "/")

        if clean_src not in self._files:
            raise EntryNotFoundError(self.provider_id, src_rel)
        if clean_dst in self._files:
            raise EntryAlreadyExistsError(self.provider_id, dst_rel)

        # Copy file_id reference
        self._files[clean_dst] = dict(self._files[clean_src])
        return self.stat(clean_dst)

    def delete(self, rel_path: str) -> None:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        if clean_rel in self._files:
            del self._files[clean_rel]
            return
        if clean_rel in self._folders:
            # Check empty
            if any(f.startswith(clean_rel + "/") for f in self._files):
                raise ProviderError(self.provider_id, "Folder tidak kosong.")
            self._folders.remove(clean_rel)
            return
        raise EntryNotFoundError(self.provider_id, rel_path)
