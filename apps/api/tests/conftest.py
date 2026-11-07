"""Pytest fixtures: every test gets its own throwaway SQLite file.

No test touches the real dev database or any user data.
"""

import os

import pytest
from fastapi.testclient import TestClient

# Test-only password (Phase 8). Used ONLY inside throwaway test
# databases created by these fixtures. It is not a real credential,
# it is never a production password, and it is never logged. The
# length (21) satisfies the 12-character minimum.
TEST_PASSWORD = "nexcloud-test-password"


@pytest.fixture()
def tmp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test-nexcloud.db"
    monkeypatch.setenv("NEXCLOUD_DB_PATH", str(db_path))
    return db_path


def authenticate_test_client(c):
    """Run the REAL first-run setup + login flow on a TestClient
    (Phase 8) and attach the CSRF token as a default header.

    Used by the ``client`` fixture and by the custom fixtures in
    other test modules (files/routing/offline/search) that build
    their own app — so every pre-Phase 8 test keeps testing its
    own concern instead of failing on 401/403. The test-only
    password never leaves this module (never logged, never a real
    credential — it only exists inside throwaway test databases).
    """
    setup = c.post("/api/v1/auth/setup", json={"password": TEST_PASSWORD})
    # 409 is fine here: another fixture may already have set the
    # password up on this same throwaway database (same test-only
    # password), and setup is one-time by design.
    assert setup.status_code in (201, 409), setup.text
    login = c.post("/api/v1/auth/login", json={"password": TEST_PASSWORD})
    assert login.status_code == 200, login.text
    # State-changing requests need the double-submit CSRF header
    # (Phase 8). CSRF itself is tested explicitly in test_auth.py
    # with a client that does NOT get this header.
    csrf = c.cookies.get("nexcloud_csrf")
    assert csrf, "login did not set the CSRF cookie"
    c.headers["X-CSRF-Token"] = csrf
    return c


@pytest.fixture()
def client(tmp_db):
    """Authenticated client (Phase 8)."""
    from app.main import create_app

    with TestClient(create_app()) as c:
        yield authenticate_test_client(c)


@pytest.fixture()
def unauth_client(tmp_db):
    """Client without any session (Phase 8) — for 401/403 tests.

    The database HAS a password set up (via the setup endpoint),
    but this client never logs in.
    """
    from app.main import create_app

    with TestClient(create_app()) as c:
        setup = c.post("/api/v1/auth/setup", json={"password": TEST_PASSWORD})
        # 409 is fine: another fixture may already have set the
        # password up on this same throwaway database.
        assert setup.status_code in (201, 409), setup.text
        yield c


@pytest.fixture()
def tmp_root(tmp_path):
    """Throwaway LocalAdapter root (a real folder inside tmp_path).

    No test ever points an adapter at a real user folder.
    """
    root = tmp_path / "nexcloud-root"
    root.mkdir()
    return root


@pytest.fixture()
def local_adapter(tmp_root):
    from app.storage import LocalAdapter

    return LocalAdapter(root=tmp_root)


@pytest.fixture()
def db_session(tmp_db):
    """ORM session on a migrated throwaway database (Phase 3).

    Runs the same startup steps as the app lifespan (init_db +
    non-destructive migrate) against ``tmp_db`` — never the real dev
    database.
    """
    from app.database import init_db
    from app.db.migrations import migrate
    from app.db.session import get_session

    init_db()
    migrate()
    session = get_session()
    yield session
    session.close()

