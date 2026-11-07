"""Shared FastAPI dependencies (Phase 8).

Auth (Phase 8): ``require_auth`` validates the session token from
the ``nexcloud_session`` cookie or the ``Authorization: Bearer``
header and raises 401 otherwise; ``require_auth_csrf`` additionally
enforces the double-submit CSRF check on state-changing requests
authenticated via cookie. GET/HEAD/OPTIONS never need a CSRF token.

Public endpoints (no auth): ``GET /system/health``,
``GET /system/version``, ``GET /system/capabilities`` (backend
detection for the frontend shell — they reveal version/phase/
features only, never data), ``GET /auth/session``,
``POST /auth/login``, ``POST /auth/setup``. Everything else
requires a session.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from ..auth import (
    CSRF_COOKIE,
    CSRF_HEADER,
    SESSION_COOKIE,
    csrf_tokens_match,
    validate_session,
)
from ..config import get_db_path
from ..db.models import Session as SessionRow
from ..db.session import get_session
from ..storage.registry import ProviderRegistry


def get_db_path_dep() -> Path:
    return get_db_path()


def get_db_session():
    """One ORM session per request, closed afterwards. Yielding makes
    FastAPI run the teardown even when the endpoint raises."""
    session = get_session()
    try:
        yield session
    finally:
        session.close()


def get_registry_dep(request: Request) -> ProviderRegistry:
    registry = getattr(request.app.state, "provider_registry", None)
    if registry is None:
        raise HTTPException(
            status_code=503, detail="provider registry is not available"
        )
    return registry


def _bearer_token(request: Request) -> str | None:
    raw = request.headers.get("authorization", "")
    if raw.lower().startswith("bearer "):
        token = raw[7:].strip()
        return token or None
    return None


def _session_token(request: Request) -> tuple[str | None, str]:
    """(token, method) — cookie first, then Bearer header."""
    cookie = request.cookies.get(SESSION_COOKIE)
    if cookie:
        return cookie, "cookie"
    bearer = _bearer_token(request)
    if bearer:
        return bearer, "bearer"
    return None, "none"


def get_session_token(request: Request) -> str | None:
    """Raw session token from cookie or Bearer header, if any
    (used by the logout handler to delete its own session)."""
    token, _method = _session_token(request)
    return token


def require_auth(request: Request) -> SessionRow:
    """Validate the session; 401 when missing, unknown, or expired.

    Uses its own short-lived ORM session (router-level dependencies
    run before the route's ``get_db_session``). The validated row's
    id + expiry are stashed on ``request.state`` for the handler.
    """
    token, method = _session_token(request)
    if token is None:
        raise HTTPException(status_code=401, detail="login diperlukan")
    db = get_session()
    try:
        row = validate_session(db, token)
        # Persist the lazy purge of expired sessions: without this
        # commit, closing the session rolls the DELETEs back.
        db.commit()
        if row is None:
            raise HTTPException(
                status_code=401, detail="sesi tidak valid atau sudah kedaluwarsa"
            )
        request.state.auth_method = method
        request.state.session_id = row.id
        request.state.session_expires_at = row.expires_at
        return row
    finally:
        db.close()


def require_auth_csrf(request: Request) -> SessionRow:
    """Auth + CSRF for protected routers.

    Safe methods (GET/HEAD/OPTIONS) need only a valid session.
    State-changing methods additionally need the double-submit CSRF
    token — but only when the session came from a cookie (ambient
    credentials). Bearer-authenticated requests are exempt: the
    token is not sent automatically by browsers, so CSRF does not
    apply to them.
    """
    row = require_auth(request)
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return row
    if getattr(request.state, "auth_method", "none") != "cookie":
        return row
    header_value = request.headers.get(CSRF_HEADER)
    cookie_value = request.cookies.get(CSRF_COOKIE)
    if not csrf_tokens_match(header_value, cookie_value):
        raise HTTPException(
            status_code=403, detail="token CSRF tidak valid atau hilang"
        )
    return row
