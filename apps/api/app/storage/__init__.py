"""Storage abstraction layer (Phase 1).

Public surface: the adapter contract (``StorageAdapter``), the
capability model (``Capability``), the local HDD adapter
(``LocalAdapter``), the provider registry (``ProviderRegistry``), the
Rclone skeleton (``RcloneAdapter`` — Phase 2), and the error types.

Encryption is DEFERRED by owner decision (6 Nov 2026): nothing in
this package encrypts files, and nothing here may claim files are
encrypted. Storage zones (PRD v1.0.0) are NOT used — architecture is
v1.1.0 distributed storage; routing is a Phase 5 concern.
"""

from __future__ import annotations

from .base import (
    DiskUsage,
    FileEntry,
    ProviderHealth,
    ProviderStatus,
    StorageAdapter,
)
from .capabilities import (
    LOCAL_CAPABILITIES,
    NOT_IMPLEMENTED_CAPABILITIES,
    Capability,
)
from .errors import (
    EntryAlreadyExistsError,
    EntryNotFoundError,
    InvalidPathError,
    PathOutsideRootError,
    ProviderError,
    RootMissingError,
    RootNotConfiguredError,
    SymlinkEscapeError,
    UnsupportedOperationError,
)
from .local import LocalAdapter
from .rclone import RcloneAdapter
from .registry import ProviderRegistry, build_default_registry

__all__ = [
    "StorageAdapter",
    "LocalAdapter",
    "RcloneAdapter",
    "ProviderRegistry",
    "build_default_registry",
    "Capability",
    "LOCAL_CAPABILITIES",
    "NOT_IMPLEMENTED_CAPABILITIES",
    "FileEntry",
    "ProviderHealth",
    "ProviderStatus",
    "DiskUsage",
    "ProviderError",
    "RootNotConfiguredError",
    "RootMissingError",
    "InvalidPathError",
    "PathOutsideRootError",
    "SymlinkEscapeError",
    "EntryNotFoundError",
    "EntryAlreadyExistsError",
    "UnsupportedOperationError",
]
