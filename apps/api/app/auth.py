"""Single-user authentication (Phase 8).

Design (PRD v1.1.0 §10, Handover Part 12.1):

- **One password, one user.** The password hash (Argon2id) lives in
  the ``settings`` table under ``auth.password_hash`` — no schema
  change was needed (the ``sessions`` table already exists since
  Phase 3). The password itself is NEVER stored, logged, or
  returned by any endpoint; the hash string is never returned
  either.
- **First-run setup is one-time.** ``POST /auth/setup`` only works
  while no hash exists; afterwards it is 409. There is NO env-var
  password (an env password would end up in ``.env`` files and
  shell history) and NO default password. The bootstrap trust is
  the loopback bind: setup is only reachable from the same machine
  until the owner sets a password — documented in ``docs/security.md``.
- **Sessions are opaque random tokens.** A login creates a row in
  ``sessions`` holding only the SHA-256 hash of the token (the
  ``session_hash`` column), never the token itself — a stolen
  database does not yield usable sessions. The token is delivered
  as an HttpOnly cookie (``nexcloud_session``) and is also accepted
  as ``Authorization: Bearer <token>`` for API clients / curl.
  Sessions expire (default 7 days, ``NEXCLOUD_SESSION_DAYS``) and
  are deleted on logout. Expired rows are purged lazily on every
  auth check.
- **CSRF: double-submit cookie.** Login also sets a non-HttpOnly
  ``nexcloud_csrf`` cookie with a random value; state-changing
  requests authenticated via cookie must send the same value in
  the ``X-CSRF-Token`` header. Bearer-authenticated requests are
  not ambient credentials, so they are exempt (standard practice).
- **Failed logins are rate-limited** (see ``app.rate_limit``) and
  audited; successful logins, logouts, setup, and password changes
  are audited too — without ever recording the password.
- **This is NOT file encryption.** Password hashing + session
  security protect access to the app; files on disk are still
  stored unencrypted (encryption deferred, owner decision 6 Nov
  2026 — see ``docs/security.md``).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHash, VerificationError
from sqlalchemy.orm import Session as OrmSession

from .config import get_cookie_secure, get_session_days
from .db.models import AuditLog, Session as SessionRow, Setting, new_uuid

# Cookie / header names (single source of truth — the frontend reads
# the CSRF cookie name from here via the API, not from a copy).
SESSION_COOKIE = "nexcloud_session"
CSRF_COOKIE = "nexcloud_csrf"
CSRF_HEADER = "x-csrf-token"

SETTING_PASSWORD_HASH = "auth.password_hash"

MIN_PASSWORD_LENGTH = 12

_ph = PasswordHasher()  # Argon2id defaults (OWASP: m=64 MiB, t=3, p=4)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


# -- password ------------------------------------------------------------


def hash_password(password: str) -> str:
    """Argon2id hash (includes random salt + parameters)."""
    return _ph.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """True only when the password matches; malformed hashes fail
    closed (False) instead of raising."""
    try:
        return _ph.verify(password_hash, password)
    except (VerificationError, InvalidHash):
        return False


def needs_rehash(password_hash: str) -> bool:
    try:
        return _ph.check_needs_rehash(password_hash)
    except InvalidHash:
        return True


def get_password_hash(session: OrmSession) -> str | None:
    row = session.get(Setting, SETTING_PASSWORD_HASH)
    return row.value if row is not None else None


def set_password_hash(session: OrmSession, password_hash: str) -> None:
    row = session.get(Setting, SETTING_PASSWORD_HASH)
    if row is None:
        row = Setting(
            key=SETTING_PASSWORD_HASH, value=password_hash, updated_at=_now_iso()
        )
        session.add(row)
    else:
        row.value = password_hash
        row.updated_at = _now_iso()


# -- sessions ------------------------------------------------------------


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def create_session(
    session: OrmSession, days: int | None = None
) -> tuple[str, str, str]:
    """Create a session row and return ``(token, csrf_token,
    expires_at_iso)``. The raw token is returned exactly once — the
    caller puts it in the cookie; only its SHA-256 is stored."""
    token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    expires_at = _now() + timedelta(days=days or get_session_days())
    session.add(
        SessionRow(
            id=new_uuid(),
            session_hash=_token_hash(token),
            expires_at=expires_at.isoformat(),
            created_at=_now_iso(),
        )
    )
    return token, csrf_token, expires_at.isoformat()


def _purge_expired(session: OrmSession, now: datetime) -> None:
    """Delete expired session rows (best effort; never raises)."""
    try:
        for row in session.query(SessionRow).all():
            try:
                expires = datetime.fromisoformat(row.expires_at)
            except ValueError:
                session.delete(row)
                continue
            if expires <= now:
                session.delete(row)
        session.flush()
    except Exception:
        session.rollback()


def validate_session(session: OrmSession, token: str) -> SessionRow | None:
    """Return the session row for a valid, unexpired token, else
    None. Expired rows are deleted lazily."""
    if not token:
        return None
    _purge_expired(session, _now())
    row = (
        session.query(SessionRow)
        .filter(SessionRow.session_hash == _token_hash(token))
        .one_or_none()
    )
    return row


def delete_session(session: OrmSession, token: str) -> bool:
    row = validate_session(session, token)
    if row is None:
        return False
    session.delete(row)
    return True


def delete_all_sessions(session: OrmSession) -> int:
    rows = session.query(SessionRow).all()
    for row in rows:
        session.delete(row)
    return len(rows)


# -- audit ---------------------------------------------------------------


def audit_auth(
    session: OrmSession,
    action: str,
    details: dict | None = None,
) -> None:
    """One audit row for an auth event. Never records a password,
    hash, or token — only the event and its (non-secret) context."""
    session.add(
        AuditLog(
            id=new_uuid(),
            action=action,
            resource_type="auth",
            resource_id=None,
            details=json.dumps(details or {}),
            created_at=_now_iso(),
        )
    )


# -- cookies -------------------------------------------------------------


def session_cookie_kwargs() -> dict:
    """Cookie flags for the session cookie. ``Secure`` is off by
    default on loopback (plain HTTP) and on via
    ``NEXCLOUD_COOKIE_SECURE=1`` behind HTTPS (Phase 9)."""
    return {
        "httponly": True,
        "samesite": "lax",
        "secure": get_cookie_secure(),
        "path": "/",
        "max_age": get_session_days() * 24 * 3600,
    }


def csrf_cookie_kwargs() -> dict:
    """CSRF cookie: readable by JS on purpose (double-submit), but
    still SameSite=Lax so a cross-site form cannot plant it."""
    return {
        "httponly": False,
        "samesite": "lax",
        "secure": get_cookie_secure(),
        "path": "/",
        "max_age": get_session_days() * 24 * 3600,
    }


def csrf_tokens_match(header_value: str | None, cookie_value: str | None) -> bool:
    """Constant-time double-submit comparison; missing either side
    is a mismatch."""
    if not header_value or not cookie_value:
        return False
    return hmac.compare_digest(header_value, cookie_value)
