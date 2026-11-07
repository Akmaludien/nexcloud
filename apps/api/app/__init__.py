"""NexCloud Personal — backend API (Phase 8: auth & security hardening).

LocalAdapter + adapter contract + provider registry live in
``app.storage``; the SQLite metadata model + scan/search live in
``app.db`` and ``app.indexer``; file CRUD over HTTP lives in
``app.files_service`` + ``app.api.routes.files``; the routing engine
lives in ``app.routing`` (automatic + manual override, one file = one
provider, no replication); provider availability, offline cache
marking, reconnection + reconciliation, and interrupted-transfer
recovery live in ``app.availability`` + ``app.transfer_recovery``
(Phase 6); single-user authentication (Argon2id, sessions, CSRF,
rate limiting) lives in ``app.auth`` + ``app.api.routes.auth``
(Phase 8). No cloud providers yet (Phase 2). See
docs/implementation-status.md.
"""

__version__ = "0.8.0"
__phase__ = 8
__prd_version__ = "1.1.0"
