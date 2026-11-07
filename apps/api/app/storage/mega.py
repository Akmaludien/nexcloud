"""Native MEGA storage adapter (Phase 2 - No Rclone).

Connects directly to MEGA using the mega.py client library.
Credentials (email and password) are supplied at runtime and stored locally
in the settings table of SQLite.

All file operations stream or buffer cleanly without storing secrets in logs.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
import struct
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import BinaryIO, Iterator

import requests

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

try:
    from mega import Mega
except ImportError:
    Mega = None  # type: ignore[assignment, misc]

logger = logging.getLogger(__name__)

MEGA_ERROR_MESSAGES: dict[int, str] = {
    -1: "EINTERNAL: Terjadi kesalahan internal pada server MEGA.",
    -2: "EARGS: Argumen API tidak valid.",
    -3: "EAGAIN: Server MEGA sedang sibuk, coba lagi nanti.",
    -4: "ERATELIMIT: Terlalu banyak permintaan ke MEGA. Harap tunggu sebentar.",
    -5: "EFAILED: Operasi upload atau transfer gagal di sisi server MEGA.",
    -6: "ETOOMANY: Terlalu banyak koneksi bersamaan ke MEGA.",
    -7: "ERANGE: Ukuran paket di luar rentang.",
    -8: "EEXPIRED: Sesi atau tautan MEGA telah kedaluwarsa.",
    -9: "ENOENT: Email atau password akun MEGA salah.",
    -10: "ECIRCULAR: Struktur folder melingkar.",
    -11: "EACCESS: Akses ditolak oleh MEGA.",
    -12: "EEXIST: Objek sudah ada di akun MEGA.",
    -13: "EINCOMPLETE: Sumber daya MEGA tidak lengkap.",
    -14: "EKEY: Kesalahan kunci enkripsi.",
    -15: "ESID: Sesi pengguna tidak valid atau telah berakhir, silakan login ulang.",
    -16: "EBLOCKED: Akun MEGA diblokir atau ditangguhkan.",
    -17: "EOVERQUOTA: Kapasitas penyimpanan akun MEGA telah penuh.",
    -18: "ETEMPUNAVAIL: Layanan MEGA sementara tidak tersedia.",
    -26: "EMFAREQUIRED: Akun MEGA memerlukan verifikasi Two-Factor Authentication (2FA).",
}


def solve_mega_hashcash(challenge: str, max_workers: int = 2) -> str:
    """Solve MEGA Proof of Work (X-Hashcash) computational challenge.

    Format header: 1:<easiness>:<timestamp>:<token>
    Returns response header: 1:<token>:<prefix_b64>
    """
    parts = challenge.split(":")
    if len(parts) != 4:
        raise ValueError(f"Format header X-Hashcash tidak valid: {challenge}")
    easiness = int(parts[1])
    token_str = parts[3]

    base_val = ((easiness & 63) << 1) + 1
    shifts = (easiness >> 6) * 7 + 3
    threshold = (base_val << shifts) & 0xFFFFFFFF

    token_bytes = base64.urlsafe_b64decode(token_str + "==")
    if len(token_bytes) % 16 != 0:
        token_bytes += b"\x00" * (16 - (len(token_bytes) % 16))

    num_replications = 262144
    token_slot_size = 48

    base_buf = bytearray(4 + num_replications * token_slot_size)
    chunk = token_bytes * 1024
    for i in range(256):
        base_buf[4 + i * 1024 * token_slot_size : 4 + (i + 1) * 1024 * token_slot_size] = chunk

    stop_event = threading.Event()
    result_holder: list[str] = []

    def worker(worker_id: int, step: int):
        buf = bytearray(base_buf)
        prefix_int = worker_id
        while not stop_event.is_set():
            buf[0] = prefix_int & 0xFF
            buf[1] = (prefix_int >> 8) & 0xFF
            buf[2] = (prefix_int >> 16) & 0xFF
            buf[3] = (prefix_int >> 24) & 0xFF

            h = hashlib.sha256(buf).digest()
            hash_val = struct.unpack(">I", h[:4])[0]
            if hash_val <= threshold:
                stop_event.set()
                prefix = bytes(buf[:4])
                prefix_b64 = base64.urlsafe_b64encode(prefix).decode().rstrip("=")
                result_holder.append(f"1:{token_str}:{prefix_b64}")
                return

            prefix_int += step
            if prefix_int >= 0xFFFFFFFF:
                break

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for w in range(max_workers):
            executor.submit(worker, w, max_workers)

    if result_holder:
        return result_holder[0]
    raise RuntimeError("Gagal menyelesaikan tantangan Hashcash MEGA")


class NexCloudMega(Mega if Mega is not None else object):  # type: ignore[misc]
    """Custom Mega client wrapper with automatic X-Hashcash challenge solving
    and localized Indonesian error handling.
    """

    def _api_request(self, data):
        params = {"id": self.sequence_num}
        self.sequence_num += 1

        if self.sid:
            params.update({"sid": self.sid})

        if not isinstance(data, list):
            data = [data]

        url = f"{self.schema}://g.api.{self.domain}/cs"
        headers: dict[str, str] = {}
        json_resp = None

        for _attempt in range(3):
            response = requests.post(
                url,
                params=params,
                data=json.dumps(data),
                headers=headers,
                timeout=self.timeout,
            )
            # Detect MEGA anti-bot or computational challenge
            if response.status_code == 402 and "X-Hashcash" in response.headers:
                challenge = response.headers["X-Hashcash"]
                solution = solve_mega_hashcash(challenge, max_workers=2)
                headers["X-Hashcash"] = solution
                continue

            if response.status_code != 200:
                raise RuntimeError(
                    f"MEGA API mengembalikan status HTTP {response.status_code}: {response.text}"
                )

            try:
                json_resp = json.loads(response.text)
            except Exception as err:
                raise RuntimeError(
                    f"Gagal memproses respon JSON MEGA: {err}"
                ) from err

            break
        else:
            raise RuntimeError("Gagal menyelesaikan tantangan Hashcash MEGA setelah beberapa percobaan")

        try:
            if isinstance(json_resp, list):
                int_resp = json_resp[0] if isinstance(json_resp[0], int) else None
            elif isinstance(json_resp, int):
                int_resp = json_resp
        except IndexError:
            int_resp = None

        if int_resp is not None:
            if int_resp == 0:
                return int_resp
            if int_resp == -3:
                msg = "Request failed, retrying"
                raise RuntimeError(msg)
            err_msg = MEGA_ERROR_MESSAGES.get(int_resp, f"Kode kesalahan MEGA: {int_resp}")
            raise ProviderError("mega", err_msg)

        return json_resp[0]

    def login(self, email=None, password=None):
        if email:
            self._login_user(email, password)
        else:
            self.login_anonymous()
        trash = self.get_node_by_type(4)
        self._trash_folder_node_id = trash[0] if trash else None
        return self


class MegaAdapter(StorageAdapter):
    """StorageAdapter implementation for MEGA cloud accounts."""

    provider_type = "mega"

    def __init__(
        self,
        provider_id: str,
        name: str,
        email: str,
        password: str,
    ) -> None:
        self.provider_id = provider_id
        self.name = name
        self._email = email
        self._password = password
        self._client = None
        self._root_node = None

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

    def _ensure_connected(self):
        if self._client is not None:
            return self._client
        if Mega is None:
            raise ProviderError(
                self.provider_id,
                "Pustaka mega.py belum terpasang di backend.",
            )
        try:
            m = NexCloudMega()
            self._client = m.login(self._email, self._password)
            return self._client
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(
                self.provider_id,
                f"Gagal login ke akun MEGA: {exc}",
            ) from exc

    def connect(self) -> ProviderHealth:
        try:
            client = self._ensure_connected()
            # Test getting user info / quota
            client.get_user()
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.ONLINE,
                message=f"Terhubung ke akun MEGA ({self._email})",
                last_checked_at=_now_iso(),
            )
        except Exception as exc:
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.OFFLINE,
                message=f"Koneksi MEGA gagal: {exc}",
                last_checked_at=_now_iso(),
            )

    def disconnect(self) -> None:
        self._client = None

    def health_check(self) -> ProviderHealth:
        try:
            client = self._ensure_connected()
            client.get_user()
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.ONLINE,
                message="Akun MEGA online dan aktif",
                last_checked_at=_now_iso(),
            )
        except Exception as exc:
            return ProviderHealth(
                provider_id=self.provider_id,
                status=ProviderStatus.OFFLINE,
                message=f"Pemeriksaan kesehatan MEGA gagal: {exc}",
                last_checked_at=_now_iso(),
            )

    def disk_usage(self) -> DiskUsage:
        client = self._ensure_connected()
        try:
            space = client.get_storage_space()
            # space returns dict: {'used': bytes, 'total': bytes}
            used = int(space.get("used", 0))
            total = int(space.get("total", 0))
            free = max(0, total - used)
            return DiskUsage(total_bytes=total, used_bytes=used, free_bytes=free)
        except Exception:
            # Default MEGA free tier is 20 GB
            fallback_total = 20 * 1024 * 1024 * 1024
            return DiskUsage(
                total_bytes=fallback_total,
                used_bytes=0,
                free_bytes=fallback_total,
            )

    def _get_files_dict(self):
        client = self._ensure_connected()
        return client.get_files()

    def _find_node_by_path(self, rel_path: str):
        rel_path = rel_path.strip("/").replace("\\", "/")
        files = self._get_files_dict()
        if not rel_path or rel_path == ".":
            # Find Root folder node (type 2 is root)
            for handle, node in files.items():
                if node.get("t") == 2:
                    return handle, node
            return None, None

        parts = [p for p in rel_path.split("/") if p]
        # Start at root
        current_handle = None
        for handle, node in files.items():
            if node.get("t") == 2:
                current_handle = handle
                break

        for part in parts:
            found = False
            for handle, node in files.items():
                if node.get("p") == current_handle:
                    name = node.get("a", {}).get("n")
                    if name == part:
                        current_handle = handle
                        found = True
                        break
            if not found:
                return None, None

        return current_handle, files.get(current_handle)

    def list_entries(self, rel_path: str = "") -> list[FileEntry]:
        parent_handle, parent_node = self._find_node_by_path(rel_path)
        if not parent_handle:
            if not rel_path:
                return []
            raise EntryNotFoundError(self.provider_id, rel_path)

        files = self._get_files_dict()
        entries: list[FileEntry] = []
        clean_rel = rel_path.strip("/").replace("\\", "/")

        for handle, node in files.items():
            if node.get("p") == parent_handle:
                name = node.get("a", {}).get("n", "")
                if not name:
                    continue
                is_dir = (node.get("t") == 1 or node.get("t") == 2)
                size = int(node.get("s", 0)) if not is_dir else 0
                ts = node.get("ts", time.time())
                mod_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))
                item_rel = f"{clean_rel}/{name}" if clean_rel else name

                entries.append(
                    FileEntry(
                        provider_id=self.provider_id,
                        rel_path=item_rel,
                        name=name,
                        is_dir=is_dir,
                        size_bytes=size,
                        modified_at=mod_iso,
                        is_symlink=False,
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

        handle, node = self._find_node_by_path(clean_rel)
        if not handle or not node:
            raise EntryNotFoundError(self.provider_id, rel_path)

        is_dir = (node.get("t") == 1 or node.get("t") == 2)
        name = node.get("a", {}).get("n", os.path.basename(clean_rel))
        size = int(node.get("s", 0)) if not is_dir else 0
        ts = node.get("ts", time.time())
        mod_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))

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
                if since is not None:
                    try:
                        # parse ISO time
                        entry_ts = time.mktime(
                            time.strptime(child.modified_at, "%Y-%m-%dT%H:%M:%SZ")
                        )
                        if entry_ts < since:
                            continue
                    except Exception:
                        pass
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

        # Check if already exists
        existing_handle, _ = self._find_node_by_path(clean_rel)
        if existing_handle:
            return self.stat(clean_rel)

        # Find or create parent
        parent_handle, _ = self._find_node_by_path(parent_path)
        if not parent_handle:
            self.create_folder(parent_path)
            parent_handle, _ = self._find_node_by_path(parent_path)

        client = self._ensure_connected()
        client.create_folder(folder_name, dest=parent_handle)
        return self.stat(clean_rel)

    def upload(
        self, rel_path: str, stream: BinaryIO, size: int | None = None
    ) -> FileEntry:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        parent_path = os.path.dirname(clean_rel)
        filename = os.path.basename(clean_rel)

        if parent_path:
            self.create_folder(parent_path)
        parent_handle, _ = self._find_node_by_path(parent_path)

        # Check existing file: if exists, delete first to overwrite
        existing_handle, existing_node = self._find_node_by_path(clean_rel)
        if existing_handle:
            client = self._ensure_connected()
            try:
                client.destroy(existing_handle)
            except Exception:
                pass

        # Write stream to a temporary local file then upload
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp_path = tmp.name
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                tmp.write(chunk)

        try:
            client = self._ensure_connected()
            client.upload(tmp_path, dest=parent_handle, dest_filename=filename)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

        return self.stat(clean_rel)

    def download(self, rel_path: str) -> Iterator[bytes]:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        handle, node = self._find_node_by_path(clean_rel)
        if not handle or not node:
            raise EntryNotFoundError(self.provider_id, rel_path)
        if node.get("t") == 1 or node.get("t") == 2:
            raise ProviderError(self.provider_id, rel_path)

        client = self._ensure_connected()
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_tuple = (handle, node)
            client.download(file_tuple, dest_path=tmp_dir)
            filename = node.get("a", {}).get("n", os.path.basename(clean_rel))
            downloaded_file = os.path.join(tmp_dir, filename)

            if not os.path.exists(downloaded_file):
                # Search inside tmp_dir if filename differs
                downloaded_candidates = os.listdir(tmp_dir)
                if downloaded_candidates:
                    downloaded_file = os.path.join(tmp_dir, downloaded_candidates[0])

            with open(downloaded_file, "rb") as f:
                while True:
                    chunk = f.read(1024 * 1024)
                    if not chunk:
                        break
                    yield chunk

    def rename(self, src_rel: str, dst_rel: str) -> FileEntry:
        clean_src = src_rel.strip("/").replace("\\", "/")
        clean_dst = dst_rel.strip("/").replace("\\", "/")

        src_handle, src_node = self._find_node_by_path(clean_src)
        if not src_handle:
            raise EntryNotFoundError(self.provider_id, src_rel)

        dst_handle, _ = self._find_node_by_path(clean_dst)
        if dst_handle:
            raise EntryAlreadyExistsError(self.provider_id, dst_rel)

        client = self._ensure_connected()
        new_name = os.path.basename(clean_dst)
        client.rename((src_handle, src_node), new_name)
        return self.stat(clean_dst)

    def move(self, src_rel: str, dst_rel: str) -> FileEntry:
        clean_src = src_rel.strip("/").replace("\\", "/")
        clean_dst = dst_rel.strip("/").replace("\\", "/")

        src_handle, src_node = self._find_node_by_path(clean_src)
        if not src_handle:
            raise EntryNotFoundError(self.provider_id, src_rel)

        dst_parent = os.path.dirname(clean_dst)
        dst_name = os.path.basename(clean_dst)

        if dst_parent:
            self.create_folder(dst_parent)
        dst_parent_handle, _ = self._find_node_by_path(dst_parent)

        client = self._ensure_connected()
        client.move((src_handle, src_node), dst_parent_handle)
        if dst_name != os.path.basename(clean_src):
            client.rename((src_handle, src_node), dst_name)

        return self.stat(clean_dst)

    def copy(self, src_rel: str, dst_rel: str) -> FileEntry:
        # Stream download then upload
        stream_chunks = self.download(src_rel)
        buffer = io.BytesIO(b"".join(stream_chunks))
        return self.upload(dst_rel, buffer)

    def delete(self, rel_path: str) -> None:
        clean_rel = rel_path.strip("/").replace("\\", "/")
        handle, node = self._find_node_by_path(clean_rel)
        if not handle:
            raise EntryNotFoundError(self.provider_id, rel_path)

        is_dir = (node.get("t") == 1 or node.get("t") == 2)
        if is_dir:
            # Verify folder is empty
            files = self._get_files_dict()
            for h, n in files.items():
                if n.get("p") == handle:
                    raise ProviderError(
                        self.provider_id,
                        "Folder tidak kosong: hapus isinya terlebih dahulu.",
                    )

        client = self._ensure_connected()
        client.destroy(handle)
