"""Phase 8 tests: single-user auth, sessions, CSRF, rate limiting.

All tests use throwaway databases (``tmp_db``) and a clearly
test-only password from conftest (never a real credential, never
logged). No test ever writes a password — or a hash, or a token —
to a log or a document; assertions check behaviour only.
"""

import hashlib
import time

import pytest
from fastapi.testclient import TestClient

from tests.conftest import TEST_PASSWORD

WRONG_PASSWORD = "password-yang-salah"


def _login(c, password=TEST_PASSWORD):
    return c.post("/api/v1/auth/login", json={"password": password})


def _fresh_client(tmp_db, monkeypatch, **env):
    """A brand-new app (fresh in-memory rate limiters) on the
    throwaway database, with extra env vars applied first."""
    from app.main import create_app

    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return TestClient(create_app())


@pytest.fixture()
def root_client(tmp_db, tmp_root, monkeypatch):
    """Logged-in client WITHOUT the auto CSRF header, whose registry
    points at a throwaway root (online) — for CSRF tests that need
    a state change to actually succeed."""
    monkeypatch.setenv("NEXCLOUD_LOCAL_ROOT", str(tmp_root))
    from app.main import create_app

    with TestClient(create_app()) as c:
        setup = c.post("/api/v1/auth/setup", json={"password": TEST_PASSWORD})
        # 409 is fine: another fixture may already have set the
        # password up on this same throwaway database.
        assert setup.status_code in (201, 409), setup.text
        login = c.post("/api/v1/auth/login", json={"password": TEST_PASSWORD})
        assert login.status_code == 200, login.text
        yield c


def _csrf(c):
    return c.cookies.get("nexcloud_csrf")


# -- setup ---------------------------------------------------------------


def test_session_reports_setup_required_before_setup(tmp_db, monkeypatch):
    with _fresh_client(tmp_db, monkeypatch) as c:
        r = c.get("/api/v1/auth/session")
        assert r.status_code == 200
        assert r.json() == {
            "authenticated": False,
            "setup_required": True,
            "expires_at": None,
        }


def test_setup_once_then_409_and_login_before_setup_is_409(tmp_db, monkeypatch):
    with _fresh_client(tmp_db, monkeypatch) as c:
        # Login before any password exists is 409, not 401.
        r = _login(c)
        assert r.status_code == 409
        r = c.post("/api/v1/auth/setup", json={"password": TEST_PASSWORD})
        assert r.status_code == 201
        assert r.json() == {"setup": True}
        # Second setup can never overwrite the password.
        r = c.post("/api/v1/auth/setup", json={"password": "password-lain-123"})
        assert r.status_code == 409
        # And the original password still works.
        assert _login(c).status_code == 200


def test_setup_rejects_short_password(tmp_db, monkeypatch):
    with _fresh_client(tmp_db, monkeypatch) as c:
        r = c.post("/api/v1/auth/setup", json={"password": "pendek"})
        assert r.status_code == 422


def test_password_hash_never_leaks_in_responses(unauth_client):
    r = _login(unauth_client)
    assert r.status_code == 200
    assert "argon2" not in r.text
    assert TEST_PASSWORD not in r.text
    # The setup endpoint also never echoes the password back.
    r = unauth_client.post(
        "/api/v1/auth/setup", json={"password": "password-lain-123"}
    )
    assert r.status_code == 409
    assert "password-lain-123" not in r.text


# -- login / session -----------------------------------------------------


def test_login_wrong_password_401_and_no_cookies(unauth_client):
    r = _login(unauth_client, WRONG_PASSWORD)
    assert r.status_code == 401
    assert "nexcloud_session" not in r.cookies
    assert r.json()["detail"] == "password salah"


def test_login_sets_cookies_and_session_endpoint_reports_it(unauth_client):
    r = _login(unauth_client)
    assert r.status_code == 200
    body = r.json()
    assert body["authenticated"] is True
    assert body["expires_at"]
    # Session cookie is HttpOnly; CSRF cookie is readable by JS
    # (double-submit needs that); both are SameSite=Lax.
    set_cookie = r.headers.get("set-cookie", "")
    assert "nexcloud_session=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie
    assert "nexcloud_csrf=" in set_cookie
    r = unauth_client.get("/api/v1/auth/session")
    assert r.status_code == 200
    assert r.json()["authenticated"] is True
    assert r.json()["setup_required"] is False
    assert r.json()["expires_at"] == body["expires_at"]


def test_protected_endpoints_401_without_session(unauth_client):
    assert unauth_client.get("/api/v1/files").status_code == 401
    assert unauth_client.get("/api/v1/providers").status_code == 401
    assert unauth_client.get("/api/v1/system/metadata-status").status_code == 401
    assert unauth_client.post("/api/v1/search/reindex", json={}).status_code == 401
    # Public endpoints stay public.
    assert unauth_client.get("/api/v1/system/health").status_code == 200
    assert unauth_client.get("/api/v1/system/version").status_code == 200
    assert unauth_client.get("/api/v1/system/capabilities").status_code == 200


def test_unknown_session_token_401(unauth_client):
    r = unauth_client.get(
        "/api/v1/files", headers={"Authorization": "Bearer token-palsu"}
    )
    assert r.status_code == 401


def test_expired_session_401(tmp_db, unauth_client):
    # Forge an expired session row directly in the DB: the token is
    # valid in form (correct hash) but past its expiry.
    from app.db.models import Session as SessionRow
    from app.db.session import get_session

    token = "token-kedaluwarsa-untuk-test"
    db = get_session()
    try:
        db.add(
            SessionRow(
                id="expired-session-test",
                session_hash=hashlib.sha256(token.encode()).hexdigest(),
                expires_at="2020-01-01T00:00:00+00:00",
                created_at="2020-01-01T00:00:00+00:00",
            )
        )
        db.commit()
    finally:
        db.close()
    r = unauth_client.get(
        "/api/v1/files", headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 401
    # The expired row is purged lazily by the auth check.
    db = get_session()
    try:
        assert db.get(SessionRow, "expired-session-test") is None
    finally:
        db.close()


def test_logout_invalidates_session(unauth_client):
    assert _login(unauth_client).status_code == 200
    assert unauth_client.get("/api/v1/files").status_code == 200
    r = unauth_client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": _csrf(unauth_client)},
    )
    assert r.status_code == 200
    assert r.json() == {"logged_out": True}
    assert unauth_client.get("/api/v1/files").status_code == 401
    assert unauth_client.get("/api/v1/auth/session").json()["authenticated"] is False


def test_login_audit_rows_are_written(tmp_db, unauth_client):
    from app.db.models import AuditLog
    from app.db.session import get_session

    _login(unauth_client, WRONG_PASSWORD)
    _login(unauth_client)
    unauth_client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": _csrf(unauth_client)},
    )
    db = get_session()
    try:
        actions = [
            row.action
            for row in db.query(AuditLog)
            .filter(AuditLog.resource_type == "auth")
            .order_by(AuditLog.created_at)
            .all()
        ]
    finally:
        db.close()
    assert "auth_login_failed" in actions
    assert "auth_login" in actions
    assert "auth_logout" in actions


# -- CSRF ----------------------------------------------------------------


def test_state_change_without_csrf_token_403(unauth_client):
    assert _login(unauth_client).status_code == 200
    # Cookie auth, no CSRF header at all.
    r = unauth_client.post(
        "/api/v1/files/folders",
        json={"provider_id": "local-hdd", "path": "baru"},
    )
    assert r.status_code == 403


def test_state_change_with_wrong_csrf_token_403(unauth_client):
    assert _login(unauth_client).status_code == 200
    r = unauth_client.post(
        "/api/v1/files/folders",
        json={"provider_id": "local-hdd", "path": "baru"},
        headers={"X-CSRF-Token": "token-salah"},
    )
    assert r.status_code == 403


def test_state_change_with_correct_csrf_token_ok(root_client):
    r = root_client.post(
        "/api/v1/files/folders",
        json={"provider_id": "local-hdd", "path": "baru"},
        headers={"X-CSRF-Token": _csrf(root_client)},
    )
    assert r.status_code == 201, r.text


def test_bearer_auth_is_exempt_from_csrf(root_client):
    """Bearer tokens are not ambient credentials, so a state change
    with a Bearer token needs no CSRF header (standard practice)."""
    token = root_client.cookies.get("nexcloud_session")
    assert token
    # A separate client with no cookies at all, Bearer only, on the
    # same throwaway database (same NEXCLOUD_DB_PATH env).
    from app.main import create_app

    with TestClient(create_app()) as bare:
        r = bare.post(
            "/api/v1/files/folders",
            json={"provider_id": "local-hdd", "path": "baru"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 201, r.text


# -- change password -----------------------------------------------------


def test_change_password(unauth_client):
    assert _login(unauth_client).status_code == 200
    # Wrong current password.
    r = unauth_client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": WRONG_PASSWORD,
            "new_password": "password-baru-1234",
        },
        headers={"X-CSRF-Token": _csrf(unauth_client)},
    )
    assert r.status_code == 401
    # Short new password is a validation error, not a silent accept.
    r = unauth_client.post(
        "/api/v1/auth/change-password",
        json={"current_password": TEST_PASSWORD, "new_password": "pendek"},
        headers={"X-CSRF-Token": _csrf(unauth_client)},
    )
    assert r.status_code == 422
    # Correct change: old session dies immediately.
    r = unauth_client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": TEST_PASSWORD,
            "new_password": "password-baru-1234",
        },
        headers={"X-CSRF-Token": _csrf(unauth_client)},
    )
    assert r.status_code == 200
    assert r.json()["re_login_required"] is True
    assert unauth_client.get("/api/v1/files").status_code == 401
    # Old password no longer works; new one does.
    assert _login(unauth_client, TEST_PASSWORD).status_code == 401
    assert _login(unauth_client, "password-baru-1234").status_code == 200


# -- rate limiting -------------------------------------------------------


def test_login_lockout_after_repeated_failures(tmp_db, monkeypatch):
    with _fresh_client(tmp_db, monkeypatch) as c:
        assert c.post(
            "/api/v1/auth/setup", json={"password": TEST_PASSWORD}
        ).status_code == 201
        for _ in range(5):
            assert _login(c, WRONG_PASSWORD).status_code == 401
        # 6th attempt — even the CORRECT password is refused now.
        r = _login(c, WRONG_PASSWORD)
        assert r.status_code == 429
        assert "Retry-After" in r.headers
        assert _login(c).status_code == 429


def test_login_lockout_expires(tmp_db, monkeypatch):
    with _fresh_client(
        tmp_db, monkeypatch, NEXCLOUD_LOGIN_LOCKOUT_SECONDS="4"
    ) as c:
        assert c.post(
            "/api/v1/auth/setup", json={"password": TEST_PASSWORD}
        ).status_code == 201
        for _ in range(5):
            _login(c, WRONG_PASSWORD)
        assert _login(c, WRONG_PASSWORD).status_code == 429
        time.sleep(4.2)
        assert _login(c).status_code == 200


def test_general_rate_limit_and_liveness_exemption(tmp_db, monkeypatch):
    with _fresh_client(
        tmp_db, monkeypatch, NEXCLOUD_RATE_LIMIT_PER_MINUTE="5"
    ) as c:
        for _ in range(5):
            assert c.get("/api/v1/system/capabilities").status_code == 200
        r = c.get("/api/v1/system/capabilities")
        assert r.status_code == 429
        assert "Retry-After" in r.headers
        # Liveness probes are never throttled.
        for _ in range(6):
            assert c.get("/api/v1/system/health").status_code == 200
            assert c.get("/api/v1/system/version").status_code == 200


# -- CORS ----------------------------------------------------------------


def test_cors_allows_known_origin_with_credentials(unauth_client):
    r = unauth_client.options(
        "/api/v1/files",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-CSRF-Token",
        },
    )
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert r.headers.get("access-control-allow-credentials") == "true"
    assert "X-CSRF-Token" in r.headers.get("access-control-allow-headers", "")


def test_cors_rejects_unknown_origin(unauth_client):
    r = unauth_client.options(
        "/api/v1/files",
        headers={
            "Origin": "https://situs-asing.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in r.headers


# -- security audit: traversal still blocked when authenticated ---------


def test_path_traversal_still_rejected_when_authenticated(root_client):
    # CSRF passes here (correct token) so the request reaches path
    # validation, which must reject the traversal with 400.
    r = root_client.post(
        "/api/v1/files/upload",
        files={"file": ("x.txt", b"isi")},
        data={"path": "../keluar.txt"},
        headers={"X-CSRF-Token": _csrf(root_client)},
    )
    assert r.status_code == 400
