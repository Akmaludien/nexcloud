"""Safe path resolution inside a configured storage root (Phase 1).

Rules (PRD v1.1.0 §4.2, §10.4 — path traversal and symlink escape are
both hard rejects, never silent clamping):

1. The caller supplies a RELATIVE path only. Absolute paths (POSIX or
   Windows, including drive prefixes like ``C:``), NUL bytes and
   backslashes are rejected outright.
2. Any ``..`` component is rejected outright — even ``a/../b``, which
   would stay inside the root after normalisation. Strictness here is
   deliberate: a relative path with ``..`` in it is never a legitimate
   NexCloud request.
3. The root itself must be an absolute path on the current platform.
   The Windows default ``D:/NexCloudStorage`` is relative on Linux, so
   on Linux it is reported as "not configured" instead of silently
   resolving against the working directory.
4. After joining, the candidate is fully resolved (symlinks resolved)
   and must stay inside the resolved root — this is what blocks
   symlink escape: a symlink inside the root that points outside the
   root resolves outside, and the check fails.

No function here touches the filesystem except ``Path.resolve()``,
which only reads symlink metadata for existing components.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath, PureWindowsPath

from .errors import (
    InvalidPathError,
    PathOutsideRootError,
    RootNotConfiguredError,
    SymlinkEscapeError,
)

_DRIVE_RE = re.compile(r"^[A-Za-z]:")


def validate_rel_path(rel_path: str) -> str:
    """Validate a caller-supplied relative path; return it normalised.

    ``""`` and ``"."`` both mean the root itself. The returned string
    uses forward slashes.
    """
    if rel_path is None:
        raise InvalidPathError("path must be a string, got None")
    if not isinstance(rel_path, str):
        raise InvalidPathError(f"path must be a string, got {type(rel_path)}")
    if "\x00" in rel_path:
        raise InvalidPathError("path contains a NUL byte")
    if "\\" in rel_path:
        raise InvalidPathError(
            "path contains a backslash — use forward slashes, "
            "relative paths only"
        )
    if _DRIVE_RE.match(rel_path):
        raise InvalidPathError(
            f"path {rel_path!r} looks like a Windows drive path — "
            "relative paths only"
        )
    if PurePosixPath(rel_path).is_absolute() or PureWindowsPath(
        rel_path
    ).is_absolute():
        raise InvalidPathError(
            f"path {rel_path!r} is absolute — relative paths only"
        )
    parts = PurePosixPath(rel_path).parts
    if ".." in parts:
        raise PathOutsideRootError(
            f"path {rel_path!r} contains '..' — traversal is not allowed"
        )
    if rel_path in ("", "."):
        return ""
    return PurePosixPath(rel_path).as_posix()


def resolve_within_root(root: Path, rel_path: str) -> Path:
    """Resolve ``rel_path`` against ``root``; reject any escape.

    Returns the fully resolved absolute path of the entry (which may not
    exist yet — ``resolve()`` also resolves the existing parent chain,
    so a not-yet-created file inside the root still resolves inside).
    Raises ``SymlinkEscapeError`` when a symlink inside the root points
    outside it.
    """
    if not root.is_absolute():
        raise RootNotConfiguredError(
            f"local storage root {str(root)!r} is not an absolute path on "
            "this platform — set NEXCLOUD_LOCAL_ROOT to an absolute path "
            "(on Windows the default is D:/NexCloudStorage)"
        )
    rel = validate_rel_path(rel_path)
    root_resolved = root.resolve()
    candidate = (root_resolved / rel).resolve() if rel else root_resolved
    if not candidate.is_relative_to(root_resolved):
        # Distinguish a symlink escape from a plain traversal attempt:
        # validate_rel_path already rejects '..', so anything reaching
        # here got outside via a symlink.
        raise SymlinkEscapeError(
            f"path {rel_path!r} resolves outside the storage root "
            f"({root_resolved}) — symlink escape is not allowed"
        )
    return candidate


def resolve_root(root: Path) -> Path:
    """Return the resolved absolute root, or raise if not configured."""
    if not root.is_absolute():
        raise RootNotConfiguredError(
            f"local storage root {str(root)!r} is not an absolute path on "
            "this platform — set NEXCLOUD_LOCAL_ROOT to an absolute path "
            "(on Windows the default is D:/NexCloudStorage)"
        )
    return root.resolve()
