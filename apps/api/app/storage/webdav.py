"""Native WebDAV storage adapter (Phase 2 - No Rclone).

Connects to any WebDAV-compatible cloud storage (Nextcloud, ownCloud,
Koofr, Yandex Disk, Box, or personal NAS) using pure httpx with Basic Auth.
"""

from __future__ import annotations

import io
import os
import xml.etree.ElementTree as ET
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


class WebDAVAdapter(StorageAdapter):
    """StorageAdapter implementation for WebDAV accounts."""

    provider_type = "webdav"

    def __init__(
        self,
        provider_id: str,
        name: str,
        url: str,
        username: str = "",
        password: str = "",
    ) -> None:
        self.provider_id = provider_id
        self.name = name
        self._url = url.rstrip("/")
        self._username = username.strip()
        self._password = password.strip()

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

    def _client(self) -> httpx.Client:
        auth = (self._username, self._password) if self._username else None
        return httpx.Client(auth=auth, timeout=30.0)

    def _full_url(self, rel_path: str) -> str:
        clean = rel_path.strip("/").replace("\\", "/")
        return f"{self._url}/{clean}" if clean else self._url

    def connect(self) -> ProviderHealth:
        try:
            with self._client() as client:
                headers = {"Depth": "0"}
                res = client.request("PROPFIND", self._url, headers=headers)
                if res.status_code in (401, 403):
                    return ProviderHealth(
                        provider_id=self.provider_id,
                        status=ProviderStatus.AUTH_REQUIRED,
                        message=f"Autentikasi WebDAV ditolak (HTTP {res.status_code})",
                        last_checked_at=_now_iso(),
                    )
                if res.status_code not in (200, 207):
                    return ProviderHealth(
                        provider_id=self.provider_id,
                        status=ProviderStatus.OFFLINE,
                        message=f"Server WebDAV merespons HTTP {res.status_code}",
                        last_checked_at=_now_iso(),
                    )
                return ProviderHealth(
                    provider_id=self.provider_id,
                    status=ProviderStatus.ONLINE,
                    message=f"Terhubung ke WebDAV ({self._url})",
                    last_checked_at=_now_iso(),
                )
        except Exception as exc:
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.OFFLINE,
                message=f"Koneksi WebDAV gagal: {exc}",
                last_checked_at=_now_iso(),
            )

    def disconnect(self) -> None:
        pass

    def health_check(self) -> ProviderHealth:
        return self.connect()

    def disk_usage(self) -> DiskUsage:
        try:
            with self._client() as client:
                body = (
                    '<?xml version="1.0" encoding="utf-8" ?>'
                    '<D:propfind xmlns:D="DAV:">'
                    '<D:prop><D:quota-available-bytes/><D:quota-used-bytes/></D:prop>'
                    '</D:propfind>'
                )
                headers = {"Depth": "0", "Content-Type": "application/xml; charset=utf-8"}
                res = client.request("PROPFIND", self._url, content=body, headers=headers)
                if res.status_code in (200, 207):
                    root = ET.fromstring(res.text)
                    avail_elem = root.find(".//{DAV:}quota-available-bytes")
                    used_elem = root.find(".//{DAV:}quota-used-bytes")
                    if avail_elem is not None and used_elem is not None:
                        free = int(avail_elem.text or 0)
                        used = int(used_elem.text or 0)
                        return DiskUsage(total_bytes=used + free, used_bytes=used, free_bytes=free)
        except Exception:
            pass
        # Fallback 50 GB
        total = 50 * 1024 * 1024 * 1024
        return DiskUsage(total_bytes=total, used_bytes=0, free_bytes=total)

    def list_entries(self, rel_path: str = "") -> list[FileEntry]:
        url = self._full_url(rel_path)
        clean_rel = rel_path.strip("/").replace("\\", "/")
        try:
            with self._client() as client:
                headers = {"Depth": "1"}
                res = client.request("PROPFIND", url, headers=headers)
                if res.status_code == 404:
                    raise EntryNotFoundError(self.provider_id, rel_path)
                if res.status_code not in (200, 207):
                    raise ProviderError(self.provider_id, f"WebDAV PROPFIND gagal: HTTP {res.status_code}")

                root = ET.fromstring(res.text)
                entries: list[FileEntry] = []
                is_first = True

                for resp in root.findall(".//{DAV:}response"):
                    if is_first:
                        is_first = False
                        continue
                    href = resp.findtext(".//{DAV:}href", "")
                    clean_href = href.rstrip("/")
                    item_name = os.path.basename(clean_href)
                    if not item_name:
                        continue

                    is_dir = resp.find(".//{DAV:}collection") is not None
                    size_text = resp.findtext(".//{DAV:}getcontentlength", "0")
                    size = int(size_text) if size_text and size_text.isdigit() else 0
                    mod_text = resp.findtext(".//{DAV:}getlastmodified", _now_iso())

                    item_rel = f"{clean_rel}/{item_name}" if clean_rel else item_name
                    entries.append(
                        FileEntry(
                            provider_id=self.provider_id,
                            rel_path=item_rel,
                            name=item_name,
                            is_dir=is_dir,
                            size_bytes=size,
                            modified_at=mod_text,
                        )
                    )

                entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
                return entries
        except EntryNotFoundError:
            raise
        except Exception as exc:
            raise ProviderError(self.provider_id, f"Gagal membaca folder WebDAV: {exc}") from exc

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

        url = self._full_url(clean_rel)
        with self._client() as client:
            headers = {"Depth": "0"}
            res = client.request("PROPFIND", url, headers=headers)
            if res.status_code == 404:
                raise EntryNotFoundError(self.provider_id, rel_path)
            if res.status_code not in (200, 207):
                raise ProviderError(self.provider_id, f"WebDAV stat gagal: HTTP {res.status_code}")

            root = ET.fromstring(res.text)
            is_dir = root.find(".//{DAV:}collection") is not None
            size_text = root.findtext(".//{DAV:}getcontentlength", "0")
            size = int(size_text) if size_text and size_text.isdigit() else 0
            mod_text = root.findtext(".//{DAV:}getlastmodified", _now_iso())

            return FileEntry(
                provider_id=self.provider_id,
                rel_path=clean_rel,
                name=os.path.basename(clean_rel),
                is_dir=is_dir,
                size_bytes=size,
                modified_at=mod_text,
            )

    def scan(self, rel_path: str = "", since: float | None = None) -> list[FileEntry]:
        results: list[FileEntry] = []
        stack = [rel_path]
        while stack:
            curr = stack.pop()
            try:
                children = self.list_entries(curr)
            except EntryNotFoundError:
                continue
            for child in children:
                results.append(child)
                if child.is_dir:
                    stack.append(child.rel_path)
        return results

    def create_folder(self, rel_path: str) -> FileEntry:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        if not clean_rel:
            return self.stat("")

        url = self._full_url(clean_rel)
        parent = os.path.dirname(clean_rel)
        if parent:
            self.create_folder(parent)

        with self._client() as client:
            res = client.request("MKCOL", url)
            if res.status_code not in (200, 201, 405):  # 405 = already exists
                raise ProviderError(self.provider_id, f"Gagal membuat folder WebDAV: HTTP {res.status_code}")

        return self.stat(clean_rel)

    def upload(
        self, rel_path: str, stream: BinaryIO, size: int | None = None
    ) -> FileEntry:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        parent = os.path.dirname(clean_rel)
        if parent:
            self.create_folder(parent)

        url = self._full_url(clean_rel)
        content = stream.read()
        with self._client() as client:
            res = client.put(url, content=content)
            if res.status_code not in (200, 201, 204):
                raise ProviderError(self.provider_id, f"Gagal upload ke WebDAV: HTTP {res.status_code}")

        return self.stat(clean_rel)

    def download(self, rel_path: str) -> Iterator[bytes]:
        url = self._full_url(rel_path)
        with self._client() as client:
            with client.stream("GET", url) as stream:
                if stream.status_code == 404:
                    raise EntryNotFoundError(self.provider_id, rel_path)
                if stream.status_code != 200:
                    raise ProviderError(self.provider_id, f"Gagal unduh dari WebDAV: HTTP {stream.status_code}")
                for chunk in stream.iter_bytes(chunk_size=1024 * 1024):
                    yield chunk

    def rename(self, src_rel: str, dst_rel: str) -> FileEntry:
        src_url = self._full_url(src_rel)
        dst_url = self._full_url(dst_rel)

        with self._client() as client:
            headers = {"Destination": dst_url, "Overwrite": "F"}
            res = client.request("MOVE", src_url, headers=headers)
            if res.status_code == 404:
                raise EntryNotFoundError(self.provider_id, src_rel)
            if res.status_code == 412:
                raise EntryAlreadyExistsError(self.provider_id, dst_rel)
            if res.status_code not in (200, 201, 204):
                raise ProviderError(self.provider_id, f"Gagal memindahkan berkas WebDAV: HTTP {res.status_code}")

        return self.stat(dst_rel)

    def move(self, src_rel: str, dst_rel: str) -> FileEntry:
        return self.rename(src_rel, dst_rel)

    def copy(self, src_rel: str, dst_rel: str) -> FileEntry:
        src_url = self._full_url(src_rel)
        dst_url = self._full_url(dst_rel)

        with self._client() as client:
            headers = {"Destination": dst_url, "Overwrite": "F"}
            res = client.request("COPY", src_url, headers=headers)
            if res.status_code == 404:
                raise EntryNotFoundError(self.provider_id, src_rel)
            if res.status_code not in (200, 201, 204):
                raise ProviderError(self.provider_id, f"Gagal menyalin berkas WebDAV: HTTP {res.status_code}")

        return self.stat(dst_rel)

    def delete(self, rel_path: str) -> None:
        url = self._full_url(rel_path)
        with self._client() as client:
            res = client.delete(url)
            if res.status_code == 404:
                raise EntryNotFoundError(self.provider_id, rel_path)
            if res.status_code not in (200, 204):
                raise ProviderError(self.provider_id, f"Gagal menghapus berkas WebDAV: HTTP {res.status_code}")
