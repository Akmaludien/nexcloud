"""NexCloud Personal API — application factory (Phase 8).

Run (from ``apps/api`` with the project venv active)::

    uvicorn app.main:app --host 127.0.0.1 --port 8000

or ``./run-dev.sh``. The server binds loopback only by default: this is a
single-user personal app, it must not be exposed on a LAN/public interface
without Tailscale + auth (Phase 8/9).
"""

from __future__ import annotations

import asyncio
import sys
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from . import __phase__, __version__
from .api.dependencies import require_auth_csrf
from .api.routes import auth as auth_routes
from .api.routes import files as files_routes
from .api.routes import providers as providers_routes
from .api.routes import routing as routing_routes
from .api.routes import search as search_routes
from .api.routes import system as system_routes
from .api.routes import transfers as transfers_routes
from .availability import refresh_provider_status, startup_availability
from .config import (
    get_cors_origins,
    get_health_check_interval_seconds,
    get_login_lockout_seconds,
    get_login_max_failures,
    get_rate_limit_per_minute,
)
from .database import init_db
from .rate_limit import ApiLimiter, LoginLimiter
from .db.migrations import migrate
from .storage import build_default_registry


async def _health_monitor(app: FastAPI, interval: int) -> None:
    """Phase 6 background availability monitor: one lightweight
    task, one refresh per interval, in a thread (health checks are
    sync). A reconnected provider is reconciled incrementally on
    the transition. Never crashes the app — a failed pass is
    reported to stderr and the next interval retries it."""
    registry = app.state.provider_registry
    while True:
        await asyncio.sleep(interval)
        try:
            await asyncio.to_thread(
                _refresh_all_once, registry
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 — monitor must not die
            print(
                f"[nexcloud] health monitor pass failed: {exc}",
                file=sys.stderr,
            )


def _refresh_all_once(registry) -> None:
    """One monitor pass: its own DB session, closed afterwards."""
    from .db.session import get_session

    session = get_session()
    try:
        refresh_provider_status(
            session, registry, reconcile_on_reconnect=True
        )
    finally:
        session.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # Phase 3: non-destructive migration to the full metadata model
    # (v1 -> v2, v3 in Phase 6). Idempotent; existing rows (incl.
    # the meta table) are never dropped or altered.
    migrate()
    # Phase 1: registry with the local HDD adapter only. The adapter
    # never fails startup when its root is missing/unusable — it
    # reports OFFLINE/UNKNOWN in health checks instead, and nothing is
    # created without owner approval.
    app.state.provider_registry = build_default_registry()
    from .storage.registry import load_persisted_providers
    load_persisted_providers(app.state.provider_registry)
    # Phase 6: startup availability pass — recover transfers
    # interrupted by a previous shutdown, refresh provider statuses,
    # and reconcile providers that reconnected while we were down.
    # Never fails startup (see availability.startup_availability).
    startup_availability(app.state.provider_registry)
    # Phase 6: periodic health monitor (default 300 s; 0 disables).
    interval = get_health_check_interval_seconds()
    monitor_task = None
    if interval > 0:
        monitor_task = asyncio.create_task(_health_monitor(app, interval))
        app.state.health_monitor_task = monitor_task
    try:
        yield
    finally:
        if monitor_task is not None:
            monitor_task.cancel()
            try:
                await monitor_task
            except asyncio.CancelledError:
                pass


def create_app() -> FastAPI:
    app = FastAPI(
        title="NexCloud Personal API",
        version=__version__,
        description=(
            "Personal distributed storage aggregator. "
            f"Phase {__phase__} authentication & security hardening "
            "(local only) — system, search, files, transfers, routing, "
            "provider availability, and auth endpoints. No cloud "
            "providers yet."
        ),
        lifespan=lifespan,
    )
    # Phase 8: rate limiters live on app.state (fresh per app
    # instance, so tests get isolated state). Login lockout is
    # separate from the general limiter — see app.rate_limit.
    app.state.login_limiter = LoginLimiter(
        max_failures=get_login_max_failures(),
        window_seconds=get_login_lockout_seconds(),
    )
    app.state.api_limiter = ApiLimiter(
        limit_per_minute=get_rate_limit_per_minute()
    )
    # Phase 8: general rate-limit middleware. Liveness probes and
    # CORS preflights are exempt — they must keep working under load.
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_cors_origins(),
        # Phase 8: cookie auth needs credentials; origins stay an
        # explicit allowlist (never "*") so credentials are safe.
        allow_credentials=True,
        # Only the methods Phase 4 endpoints actually use — no
        # blanket "*". PUT is not used by any endpoint yet.
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        # Explicit headers only: the CSRF header must be listed
        # here or the browser preflight rejects it.
        allow_headers=["Content-Type", "Authorization", "X-CSRF-Token"],
    )
    app.include_router(auth_routes.router, prefix="/api/v1")
    app.include_router(system_routes.router, prefix="/api/v1")
    # Phase 8: every data endpoint requires a valid session; state
    # changes additionally require the CSRF token (cookie auth).
    # Public: GET /system/health, /version, /capabilities.
    protected = [Depends(require_auth_csrf)]
    app.include_router(
        search_routes.router, prefix="/api/v1", dependencies=protected
    )
    app.include_router(
        files_routes.router, prefix="/api/v1", dependencies=protected
    )
    app.include_router(
        transfers_routes.router, prefix="/api/v1", dependencies=protected
    )
    app.include_router(
        routing_routes.router, prefix="/api/v1", dependencies=protected
    )
    app.include_router(
        providers_routes.router, prefix="/api/v1", dependencies=protected
    )
    return app


class RateLimitMiddleware(BaseHTTPMiddleware):
    """General API rate limiting (Phase 8).

    Counts requests per client IP in a 60 s sliding window
    (``app.state.api_limiter``). Exempt: liveness probes
    (``/system/health``, ``/system/version``) and CORS preflights
    (OPTIONS) — those must never be throttled. Over the limit →
    429 JSON + ``Retry-After``.
    """

    _EXEMPT_PATHS = ("/api/v1/system/health", "/api/v1/system/version")

    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS" or request.url.path in self._EXEMPT_PATHS:
            return await call_next(request)
        limiter: ApiLimiter = request.app.state.api_limiter
        ip = request.client.host if request.client else "unknown"
        if not limiter.allow(ip):
            return JSONResponse(
                status_code=429,
                content={"detail": "terlalu banyak permintaan — coba lagi nanti"},
                headers={"Retry-After": str(limiter.retry_after_seconds())},
            )
        return await call_next(request)


app = create_app()
