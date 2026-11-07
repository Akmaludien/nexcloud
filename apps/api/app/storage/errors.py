"""Provider errors (Phase 1).

Every failure in the storage layer raises one of these — never a bare
``OSError`` or a silent ``None``. HTTP mapping (Phase 4, when file
endpoints exist) is: ``EntryNotFoundError`` -> 404,
``EntryAlreadyExistsError`` -> 409, path/root errors -> 400/403,
everything else -> 502/500. Phase 1 has no file endpoints yet, so the
mapping is documented here, not implemented.
"""

from __future__ import annotations


class ProviderError(Exception):
    """Base class for all storage-provider failures."""


class RootNotConfiguredError(ProviderError):
    """The configured local root is not usable on this platform.

    Example: the Windows default ``D:/NexCloudStorage`` on a Linux
    machine is a relative path there. Set ``NEXCLOUD_LOCAL_ROOT`` to an
    absolute path for the current OS.
    """


class RootMissingError(ProviderError):
    """The configured local root does not exist yet.

    NexCloud never creates the root silently: creating it needs explicit
    owner approval (``LocalAdapter.ensure_root(create=True)`` or
    ``NEXCLOUD_LOCAL_AUTO_CREATE=1``). Until then every operation that
    needs the root raises this error.
    """


class InvalidPathError(ProviderError):
    """The requested relative path is malformed.

    Absolute paths, NUL bytes, backslashes and Windows drive prefixes
    are rejected outright — a relative path inside the root is the only
    accepted form.
    """


class PathOutsideRootError(ProviderError):
    """The requested path escapes the configured root (``..`` traversal)."""


class SymlinkEscapeError(PathOutsideRootError):
    """A symlink inside the root resolves to a target outside the root."""


class EntryNotFoundError(ProviderError):
    """No file/folder exists at the requested path inside the root."""


class EntryAlreadyExistsError(ProviderError):
    """A file/folder already exists at the destination path."""


class UnsupportedOperationError(ProviderError):
    """The provider does not support this operation (see capabilities)."""
