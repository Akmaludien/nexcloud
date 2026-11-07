"""Capability model (Phase 1).

A provider must report what it can actually do — capabilities come from
the implementation, never from assumption (PRD v1.1.0 §4.1, Handover
Part 5.1). Routing (Phase 5) will read these flags; an unknown value
must never be treated as "supported".

``max_file_size_bytes = None`` means the limit is UNKNOWN, not
unlimited — callers must not treat it as permission to upload any size.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Capability:
    supports_list: bool = False
    supports_upload: bool = False
    supports_download: bool = False
    supports_create_folder: bool = False
    supports_rename: bool = False
    supports_move: bool = False
    supports_copy: bool = False
    supports_delete: bool = False
    supports_streaming: bool = False
    supports_health_check: bool = False
    readonly: bool = False
    # None = unknown limit (NOT unlimited).
    max_file_size_bytes: int | None = None

    def to_dict(self) -> dict:
        return {
            "supports_list": self.supports_list,
            "supports_upload": self.supports_upload,
            "supports_download": self.supports_download,
            "supports_create_folder": self.supports_create_folder,
            "supports_rename": self.supports_rename,
            "supports_move": self.supports_move,
            "supports_copy": self.supports_copy,
            "supports_delete": self.supports_delete,
            "supports_streaming": self.supports_streaming,
            "supports_health_check": self.supports_health_check,
            "readonly": self.readonly,
            "max_file_size_bytes": self.max_file_size_bytes,
        }


# The LocalAdapter (Phase 1): full local CRUD, streaming, health checks.
LOCAL_CAPABILITIES = Capability(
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
    readonly=False,
    max_file_size_bytes=None,  # unknown — limited only by free disk space
)

# Rclone-backed providers (Phase 2): not implemented yet, so nothing is
# claimed as supported. This is the honest placeholder — see rclone.py.
NOT_IMPLEMENTED_CAPABILITIES = Capability()
