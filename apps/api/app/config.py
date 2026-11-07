"""Configuration from environment only. No secrets are read here.

Only non-secret operational settings: host/port, SQLite path, CORS origins.
Provider credentials are a Phase 2 concern and must never be put in .env
files committed to the repo — see docs/security.md.
"""

from __future__ import annotations

import os
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent


def get_db_path() -> Path:
    raw = os.environ.get("NEXCLOUD_DB_PATH", "").strip()
    if raw:
        return Path(raw).expanduser()
    return API_DIR / "data" / "nexcloud.db"


def get_host() -> str:
    return os.environ.get("NEXCLOUD_HOST", "127.0.0.1")


def get_port() -> int:
    try:
        return int(os.environ.get("NEXCLOUD_PORT", "8000"))
    except ValueError:
        return 8000


def get_cors_origins() -> list[str]:
    raw = os.environ.get(
        "NEXCLOUD_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    return [o.strip() for o in raw.split(",") if o.strip()]


def get_schema_version() -> int:
    return 1


def get_local_storage_root() -> Path:
    """Root folder of the LocalAdapter (Phase 1).

    Default ``D:/NexCloudStorage`` is the Windows target folder decided
    by the owner (6 Nov 2026). On a non-Windows machine that value is
    NOT an absolute path, so the adapter reports "not configured"
    instead of resolving it against the working directory. Set
    ``NEXCLOUD_LOCAL_ROOT`` to an absolute path for the current OS
    when developing on Linux.
    """
    raw = os.environ.get("NEXCLOUD_LOCAL_ROOT", "").strip()
    if raw:
        return Path(raw).expanduser()
    return Path("D:/NexCloudStorage")


def get_local_storage_name() -> str:
    return os.environ.get("NEXCLOUD_LOCAL_NAME", "My Laptop HDD").strip() or (
        "My Laptop HDD"
    )


def get_health_check_interval_seconds() -> int:
    """How often the background availability monitor refreshes
    provider statuses (Phase 6). Default 300 s. 0 disables the
    periodic check entirely (on-demand health-check + reconcile
    endpoints still work)."""
    try:
        value = int(
            os.environ.get("NEXCLOUD_HEALTH_CHECK_INTERVAL_SECONDS", "300")
        )
    except ValueError:
        return 300
    return max(0, value)


def get_local_storage_auto_create() -> bool:
    """Whether the backend may create the local root if missing.

    Default False: creating the root needs explicit owner approval.
    Only enable deliberately during setup on the owner's laptop.
    """
    return os.environ.get("NEXCLOUD_LOCAL_AUTO_CREATE", "").strip() in (
        "1",
        "true",
        "yes",
        "on",
    )


# --- Authentication (Phase 8) -------------------------------------------
# Only non-secret operational settings. The password itself is NEVER
# read from env — it is set once via POST /auth/setup and stored as an
# Argon2id hash in the settings table (see app.auth).


def get_session_days() -> int:
    """How long a login session stays valid (default 7 days)."""
    try:
        return max(1, int(os.environ.get("NEXCLOUD_SESSION_DAYS", "7")))
    except ValueError:
        return 7


def get_cookie_secure() -> bool:
    """Whether the session cookie gets the Secure flag.

    Default False: the app runs on plain-HTTP loopback in dev and on
    the owner's laptop, where Secure cookies would still work on
    localhost but plain HTTP is the transport. Set to 1 when the
    backend is served behind HTTPS (e.g. Tailscale with TLS in
    Phase 9) so the cookie is never sent over plain HTTP.
    """
    return os.environ.get("NEXCLOUD_COOKIE_SECURE", "").strip() in (
        "1",
        "true",
        "yes",
        "on",
    )


def get_login_max_failures() -> int:
    """Failed login attempts per IP before a temporary lockout."""
    try:
        return max(1, int(os.environ.get("NEXCLOUD_LOGIN_MAX_FAILURES", "5")))
    except ValueError:
        return 5


def get_login_lockout_seconds() -> int:
    """How long a login lockout lasts (default 900 s = 15 min)."""
    try:
        return max(1, int(os.environ.get("NEXCLOUD_LOGIN_LOCKOUT_SECONDS", "900")))
    except ValueError:
        return 900


def get_rate_limit_per_minute() -> int:
    """General API rate limit per client IP (default 600 req/min).

    0 disables the general limiter (login lockout still applies).
    """
    try:
        return max(0, int(os.environ.get("NEXCLOUD_RATE_LIMIT_PER_MINUTE", "600")))
    except ValueError:
        return 600
