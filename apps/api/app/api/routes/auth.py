"""Auth endpoints (Phase 8, PRD §12).

- ``GET /auth/session`` — public: is there a valid session, and
  has a password been set up at all?
- ``POST /auth/setup`` — one-time first-run password setup (409
  once a password exists). No default password, no env password.
- ``POST /auth/login`` — password → session cookie + CSRF cookie.
  Failed attempts are rate-limited per IP (429 when locked out).
- ``POST /auth/logout`` — deletes the session, clears cookies.
- ``POST /auth/change-password`` — needs the current password;
  invalidates ALL sessions (including the caller's), so the user
  must log in again with the new password.

No endpoint ever returns, logs, or echoes a password, a hash, or
a session token. Login failures use one generic message so an
attacker cannot tell "no password set up" apart from "wrong
password" — except the 409 on login-before-setup, which only
reveals that setup has not happened yet (needed by the frontend
to show the setup screen instead of the login screen).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ... import auth as auth_core
from ...auth import (
    CSRF_COOKIE,
    MIN_PASSWORD_LENGTH,
    SESSION_COOKIE,
    audit_auth,
    create_session,
    csrf_cookie_kwargs,
    delete_all_sessions,
    delete_session,
    get_password_hash,
    hash_password,
    needs_rehash,
    session_cookie_kwargs,
    set_password_hash,
    validate_session,
    verify_password,
)
from ..dependencies import get_db_session, get_session_token, require_auth_csrf

router = APIRouter(prefix="/auth", tags=["auth"])


class SetupRequest(BaseModel):
    password: str = Field(
        min_length=MIN_PASSWORD_LENGTH,
        max_length=256,
        description="Password baru (minimal 12 karakter).",
    )


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(
        min_length=MIN_PASSWORD_LENGTH,
        max_length=256,
        description="Password baru (minimal 12 karakter).",
    )


def _client_ip(request: Request) -> str:
    if request.client is not None and request.client.host:
        return request.client.host
    return "unknown"


@router.get("/session")
def session_status(
    request: Request, session: Session = Depends(get_db_session)
) -> dict:
    """Public: session state + whether first-run setup is pending."""
    token = get_session_token(request)
    authenticated = False
    expires_at = None
    if token is not None:
        row = validate_session(session, token)
        if row is not None:
            authenticated = True
            expires_at = row.expires_at
    session.commit()
    return {
        "authenticated": authenticated,
        "setup_required": get_password_hash(session) is None,
        "expires_at": expires_at,
    }


@router.post("/setup", status_code=201)
def setup(
    body: SetupRequest, session: Session = Depends(get_db_session)
) -> dict:
    """One-time first-run password setup. 409 once a password
    exists — the endpoint can never overwrite or reset a password
    (resetting a forgotten password is a Phase 9/manual procedure,
    see docs/security.md)."""
    if get_password_hash(session) is not None:
        raise HTTPException(
            status_code=409, detail="password sudah diatur — gunakan ganti password"
        )
    set_password_hash(session, hash_password(body.password))
    audit_auth(session, "auth_setup", {"method": "first_run"})
    session.commit()
    return {"setup": True}


@router.post("/login")
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_db_session),
) -> dict:
    limiter = request.app.state.login_limiter
    ip = _client_ip(request)
    if limiter.is_locked_out(ip):
        raise HTTPException(
            status_code=429,
            detail="terlalu banyak percobaan login — coba lagi nanti",
            headers={"Retry-After": str(limiter.retry_after_seconds(ip))},
        )
    password_hash = get_password_hash(session)
    if password_hash is None:
        raise HTTPException(
            status_code=409,
            detail="password belum diatur — selesaikan setup dulu",
        )
    if not verify_password(password_hash, body.password):
        limiter.record_failure(ip)
        audit_auth(session, "auth_login_failed", {"ip": ip})
        session.commit()
        raise HTTPException(status_code=401, detail="password salah")
    # Transparent hash upgrade when Argon2 parameters change.
    if needs_rehash(password_hash):
        set_password_hash(session, hash_password(body.password))
    limiter.record_success(ip)
    token, csrf_token, expires_at = create_session(session)
    audit_auth(session, "auth_login", {"ip": ip})
    session.commit()
    response.set_cookie(SESSION_COOKIE, token, **session_cookie_kwargs())
    response.set_cookie(CSRF_COOKIE, csrf_token, **csrf_cookie_kwargs())
    return {"authenticated": True, "expires_at": expires_at}


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    session: Session = Depends(get_db_session),
    _auth=Depends(require_auth_csrf),
) -> dict:
    token = get_session_token(request)
    if token is not None:
        delete_session(session, token)
    audit_auth(session, "auth_logout", {})
    session.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"logged_out": True}


@router.post("/change-password")
def change_password(
    body: ChangePasswordRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_db_session),
    _auth=Depends(require_auth_csrf),
) -> dict:
    password_hash = get_password_hash(session)
    if password_hash is None or not verify_password(
        password_hash, body.current_password
    ):
        raise HTTPException(status_code=401, detail="password saat ini salah")
    set_password_hash(session, hash_password(body.new_password))
    # Invalidate every session, including the caller's: the old
    # password must stop working everywhere, immediately.
    delete_all_sessions(session)
    audit_auth(session, "auth_password_changed", {})
    session.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"changed": True, "re_login_required": True}
