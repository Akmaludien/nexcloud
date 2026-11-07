"""Native Google Drive storage adapter (Phase 2 - No Rclone).

Connects directly to the Google Drive REST API v3 using pure httpx.
Credentials (client_id, client_secret, refresh_token) are supplied via web UI
and stored locally in the settings table of SQLite.
Tokens are refreshed automatically in the background.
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

OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
DRIVE_API_BASE = "https://www.googleapis.com/drive/v3"
DRIVE_UPLOAD_BASE = "https://www.googleapis.com/upload/drive/v3"


class GoogleDriveAdapter(StorageAdapter):
    """StorageAdapter implementation for Google Drive accounts."""

    provider_type = "gdrive"

    def __init__(
        self,
        provider_id: str,
        name: str,
        client_id: str = "",
        client_secret: str = "",
        refresh_token: str = "",
        access_token: str = "",
    ) -> None:
        self.provider_id = provider_id
        self.name = name
        self._client_id = client_id.strip()
        self._client_secret = client_secret.strip()
        self._refresh_token = refresh_token.strip()
        self._access_token = access_token.strip()
        self._token_expiry = 0.0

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

    def _ensure_token(self) -> str:
        now = time.time()
        if self._access_token and now < self._token_expiry - 60:
            return self._access_token

        if not self._refresh_token:
            if self._access_token:
                return self._access_token
            raise ProviderError(
                self.provider_id,
                "Kredensial Google Drive tidak lengkap: refresh_token diperlukan.",
            )

        try:
            with httpx.Client(timeout=15.0) as client:
                data = {
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "refresh_token": self._refresh_token,
                    "grant_type": "refresh_token",
                }
                res = client.post(OAUTH_TOKEN_URL, data=data)
                if res.status_code != 200:
                    raise ProviderError(
                        self.provider_id,
                        f"Gagal refresh token Google Drive: {res.text}",
                    )
                payload = res.json()
                self._access_token = payload["access_token"]
                expires_in = int(payload.get("expires_in", 3600))
                self._token_expiry = now + expires_in
                return self._access_token
        except Exception as exc:
            raise ProviderError(
                self.provider_id,
                f"Kesalahan autentikasi Google Drive: {exc}",
            ) from exc

    def _auth_headers(self) -> dict[str, str]:
        token = self._ensure_token()
        return {"Authorization": f"Bearer {token}"}

    def connect(self) -> ProviderHealth:
        try:
            headers = self._auth_headers()
            with httpx.Client(timeout=15.0) as client:
                res = client.get(
                    f"{DRIVE_API_BASE}/about?fields=user,storageQuota",
                    headers=headers,
                )
                if res.status_code != 200:
                    return ProviderHealth(
                        provider_id=self.provider_id,
                        status=ProviderStatus.AUTH_REQUIRED,
                        message=f"Autentikasi Google Drive ditolak: {res.text}",
                        last_checked_at=_now_iso(),
                    )
                data = res.json()
                email = data.get("user", {}).get("emailAddress", "Google Drive")
                return ProviderHealth(
                    provider_id=self.provider_id,
                    status=ProviderStatus.ONLINE,
                    message=f"Terhubung ke akun Google Drive ({email})",
                    last_checked_at=_now_iso(),
                )
        except Exception as exc:
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.OFFLINE,
                message=f"Koneksi Google Drive gagal: {exc}",
                last_checked_at=_now_iso(),
            )

    def disconnect(self) -> None:
        self._access_token = ""
        self._token_expiry = 0.0

    def health_check(self) -> ProviderHealth:
        return self.connect()

    def disk_usage(self) -> DiskUsage:
        headers = self._auth_headers()
        try:
            with httpx.Client(timeout=15.0) as client:
                res = client.get(
                    f"{DRIVE_API_BASE}/about?fields=storageQuota",
                    headers=headers,
                )
                if res.status_code == 200:
                    quota = res.json().get("storageQuota", {})
                    limit = quota.get("limit")
                    usage = int(quota.get("usage", 0))
                    total = int(limit) if limit is not None else 15 * 1024 * 1024 * 1024
                    free = max(0, total - usage)
                    return DiskUsage(total_bytes=total, used_bytes=usage, free_bytes=free)
        except Exception:
            pass
        # Fallback Google Drive free quota: 15 GB
        fallback = 15 * 1024 * 1024 * 1024
        return DiskUsage(total_bytes=fallback, used_bytes=0, free_bytes=fallback)

    def _find_file_id_by_path(self, rel_path: str) -> tuple[str | None, dict | None]:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        if not clean_rel or clean_rel == ".":
            return "root", {"name": "root", "mimeType": "application/vnd.google-apps.folder"}

        parts = [p for p in clean_rel.split("/") if p]
        headers = self._auth_headers()
        current_id = "root"
        current_meta = None

        with httpx.Client(timeout=20.0) as client:
            for part in parts:
                escaped_name = part.replace("'", "\\'")
                q = f"'{current_id}' in parents and name = '{escaped_name}' and trashed = false"
                res = client.get(
                    f"{DRIVE_API_BASE}/files",
                    headers=headers,
                    params={"q": q, "fields": "files(id, name, mimeType, size, modifiedTime)"},
                )
                if res.status_code != 200:
                    return None, None
                files = res.json().get("files", [])
                if not files:
                    return None, None
                current_id = files[0]["id"]
                current_meta = files[0]

        return current_id, current_meta

    def list_entries(self, rel_path: str = "") -> list[FileEntry]:
        folder_id, _ = self._find_file_id_by_path(rel_path)
        if not folder_id:
            if not rel_path:
                return []
            raise EntryNotFoundError(self.provider_id, rel_path)

        clean_rel = rel_path.strip("/").replace("\\", "/")
        headers = self._auth_headers()
        entries: list[FileEntry] = []

        with httpx.Client(timeout=25.0) as client:
            q = f"'{folder_id}' in parents and trashed = false"
            res = client.get(
                f"{DRIVE_API_BASE}/files",
                headers=headers,
                params={
                    "q": q,
                    "fields": "files(id, name, mimeType, size, modifiedTime)",
                    "pageSize": 1000,
                },
            )
            if res.status_code != 200:
                raise ProviderError(self.provider_id, f"Gagal membaca folder Google Drive: {res.text}")

            files = res.json().get("files", [])
            for f in files:
                name = f.get("name", "")
                is_dir = f.get("mimeType") == "application/vnd.google-apps.folder"
                size = int(f.get("size", 0)) if not is_dir else 0
                mod_iso = f.get("modifiedTime", _now_iso())
                item_rel = f"{clean_rel}/{name}" if clean_rel else name

                entries.append(
                    FileEntry(
                        provider_id=self.provider_id,
                        rel_path=item_rel,
                        name=name,
                        is_dir=is_dir,
                        size_bytes=size,
                        modified_at=mod_iso,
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

        file_id, meta = self._find_file_id_by_path(clean_rel)
        if not file_id or not meta:
            raise EntryNotFoundError(self.provider_id, rel_path)

        is_dir = meta.get("mimeType") == "application/vnd.google-apps.folder"
        name = meta.get("name", os.path.basename(clean_rel))
        size = int(meta.get("size", 0)) if not is_dir else 0
        mod_iso = meta.get("modifiedTime", _now_iso())

        return FileEntry(
            provider_id=self.provider_id,
            rel_path=clean_rel,
            name=name,
            is_dir=is_dir,
            size_bytes=size,
            modified_at=mod_iso,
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

        parent_path = os.path.dirname(clean_rel)
        folder_name = os.path.basename(clean_rel)

        existing_id, _ = self._find_file_id_by_path(clean_rel)
        if existing_id:
            return self.stat(clean_rel)

        parent_id, _ = self._find_file_id_by_path(parent_path)
        if not parent_id:
            self.create_folder(parent_path)
            parent_id, _ = self._find_file_id_by_path(parent_path)

        headers = self._auth_headers()
        with httpx.Client(timeout=20.0) as client:
            meta = {
                "name": folder_name,
                "mimeType": "application/vnd.google-apps.folder",
                "parents": [parent_id or "root"],
            }
            res = client.post(
                f"{DRIVE_API_BASE}/files",
                headers=headers,
                json=meta,
            )
            if res.status_code not in (200, 201):
                raise ProviderError(self.provider_id, f"Gagal membuat folder Google Drive: {res.text}")

        return self.stat(clean_rel)

    def upload(
        self, rel_path: str, stream: BinaryIO, size: int | None = None
    ) -> FileEntry:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        parent_path = os.path.dirname(clean_rel)
        filename = os.path.basename(clean_rel)

        if parent_path:
            self.create_folder(parent_path)
        parent_id, _ = self._find_file_id_by_path(parent_path)

        # Delete existing file if present to overwrite
        existing_id, _ = self._find_file_id_by_path(clean_rel)
        if existing_id:
            try:
                self.delete(clean_rel)
            except Exception:
                pass

        headers = self._auth_headers()
        content = stream.read()

        meta = {
            "name": filename,
            "parents": [parent_id or "root"],
        }

        # Multipart upload
        files = {
            "data": ("metadata", json.dumps(meta), "application/json; charset=UTF-8"),
            "file": (filename, content, "application/octet-stream"),
        }

        with httpx.Client(timeout=120.0) as client:
            res = client.post(
                f"{DRIVE_UPLOAD_BASE}/files?uploadType=multipart",
                headers=headers,
                files=files,
            )
            if res.status_code not in (200, 201):
                raise ProviderError(self.provider_id, f"Gagal upload ke Google Drive: {res.text}")

        return self.stat(clean_rel)

    def download(self, rel_path: str) -> Iterator[bytes]:
        file_id, meta = self._find_file_id_by_path(rel_path)
        if not file_id or not meta:
            raise EntryNotFoundError(self.provider_id, rel_path)

        headers = self._auth_headers()
        with httpx.Client(timeout=60.0) as client:
            with client.stream(
                "GET",
                f"{DRIVE_API_BASE}/files/{file_id}?alt=media",
                headers=headers,
            ) as stream:
                if stream.status_code != 200:
                    raise ProviderError(self.provider_id, f"Gagal unduh dari Google Drive: status {stream.status_code}")
                for chunk in stream.iter_bytes(chunk_size=1024 * 1024):
                    yield chunk

    def rename(self, src_rel: str, dst_rel: str) -> FileEntry:
        src_id, _ = self._find_file_id_by_path(src_rel)
        if not src_id:
            raise EntryNotFoundError(self.provider_id, src_rel)

        dst_id, _ = self._find_file_id_by_path(dst_rel)
        if dst_id:
            raise EntryAlreadyExistsError(self.provider_id, dst_rel)

        new_name = os.path.basename(dst_rel)
        headers = self._auth_headers()
        with httpx.Client(timeout=20.0) as client:
            res = client.patch(
                f"{DRIVE_API_BASE}/files/{src_id}",
                headers=headers,
                json={"name": new_name},
            )
            if res.status_code != 200:
                raise ProviderError(self.provider_id, f"Gagal mengubah nama Google Drive: {res.text}")

        return self.stat(dst_rel)

    def move(self, src_rel: str, dst_rel: str) -> FileEntry:
        src_id, meta = self._find_file_id_by_path(src_rel)
        if not src_id:
            raise EntryNotFoundError(self.provider_id, src_rel)

        dst_id, _ = self._find_file_id_by_path(dst_rel)
        if dst_id:
            raise EntryAlreadyExistsError(self.provider_id, dst_rel)

        dst_parent = os.path.dirname(dst_rel)
        dst_name = os.path.basename(dst_rel)

        if dst_parent:
            self.create_folder(dst_parent)
        dst_parent_id, _ = self._find_file_id_by_path(dst_parent)

        headers = self._auth_headers()
        with httpx.Client(timeout=20.0) as client:
            # Move parents
            res = client.patch(
                f"{DRIVE_API_BASE}/files/{src_id}",
                headers=headers,
                params={"addParents": dst_parent_id or "root"},
                json={"name": dst_name},
            )
            if res.status_code != 200:
                raise ProviderError(self.provider_id, f"Gagal memindahkan berkas Google Drive: {res.text}")

        return self.stat(dst_rel)

    def copy(self, src_rel: str, dst_rel: str) -> FileEntry:
        src_id, _ = self._find_file_id_by_path(src_rel)
        if not src_id:
            raise EntryNotFoundError(self.provider_id, src_rel)

        dst_parent = os.path.dirname(dst_rel)
        dst_name = os.path.basename(dst_rel)

        if dst_parent:
            self.create_folder(dst_parent)
        dst_parent_id, _ = self._find_file_id_by_path(dst_parent)

        headers = self._auth_headers()
        with httpx.Client(timeout=20.0) as client:
            meta = {
                "name": dst_name,
                "parents": [dst_parent_id or "root"],
            }
            res = client.post(
                f"{DRIVE_API_BASE}/files/{src_id}/copy",
                headers=headers,
                json=meta,
            )
            if res.status_code not in (200, 201):
                raise ProviderError(self.provider_id, f"Gagal menyalin berkas Google Drive: {res.text}")

        return self.stat(dst_rel)

    def delete(self, rel_path: str) -> None:
        file_id, _ = self._find_file_id_by_path(rel_path)
        if not file_id:
            raise EntryNotFoundError(self.provider_id, rel_path)

        headers = self._auth_headers()
        with httpx.Client(timeout=20.0) as client:
            res = client.delete(
                f"{DRIVE_API_BASE}/files/{file_id}",
                headers=headers,
            )
            if res.status_code not in (200, 204):
                raise ProviderError(self.provider_id, f"Gagal menghapus dari Google Drive: {res.text}")
