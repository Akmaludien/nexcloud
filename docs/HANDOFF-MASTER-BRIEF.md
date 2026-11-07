# NEXCLOUD PERSONAL — MASTER HANDOFF & IMPLEMENTATION BRIEF

- **Document Version:** 1.0 — **Architecture Version:** 1.1.0 — **Date:** 6 November 2026
- **Project Type:** Personal Distributed Storage Aggregator
- **Implementation Agent:** Muse.ai — **Owner:** Akmaludien Ramadhan
- **Priority:** Functional MVP, security, zero-cost operation
- **Sumber:** ChatGPT share, Prompt 10 (diambil 6 Nov 2026). File .md asli TIDAK pernah dibuat ChatGPT — dokumen ini adalah rekonstruksi setia dari isi handover di halaman share.

## PART 1. Your Role and Primary Objective

You are the primary software architect, senior full-stack engineer, infrastructure engineer, and security reviewer for this project.

Your job is to turn the product requirements in this document into a working personal storage management application. Do not merely generate a prototype, static dashboard, mock API, or UI demonstration. The final goal is a functional application that can connect to real storage providers, manage files, route uploads, monitor providers, and operate securely at zero mandatory cost.

You must:
1. Inspect the existing project workspace before making changes.
2. Identify the existing repository structure, technologies, and implementation progress.
3. Reuse existing code and dependencies when appropriate.
4. Avoid unnecessary rewrites.
5. Follow the architecture and product decisions in this document.
6. Implement features incrementally.
7. Test actual functionality rather than relying on visual appearance.
8. Document configuration, installation, testing, and deployment.
9. Prioritize data safety and security over implementation speed.
10. Never fabricate successful test results or provider integration.

Important: The project owner is a single user. This is a personal application, not a commercial multi-tenant SaaS product.

## PART 2. Product Vision

### 2.1 What Is NexCloud?
NexCloud Personal is a unified storage management application that combines multiple independently owned storage services into one interface. The user should be able to manage: Laptop HDD, multiple Google Drive accounts, MEGA, Telegram in a future optional integration, additional providers in the future. The user should be able to access the application from a laptop, Android phone, or another personal device. NexCloud is a storage orchestration layer, not a new physical cloud storage provider. Core philosophy: One dashboard. Multiple storage providers. One consistent file management experience.

### 2.2 Product Goals
Unify file management across providers; provide one searchable file browser; enable upload, download, rename, move, copy, and delete; automatically select a suitable provider for uploads; allow manual provider selection; include laptop HDD as a first-class storage provider; monitor provider connectivity and capacity; keep cached metadata available when a provider is offline; maintain privacy and user control; operate with Rp0 mandatory infrastructure cost.

### 2.3 Non-Goals
Do not attempt to: create unlimited cloud storage; bypass provider quotas; merge several accounts into a real physical disk; automatically replicate every file; expose private storage directly to the public internet; build a complex multi-user SaaS; implement AI features before the core storage system works; depend on paid infrastructure.

## PART 3. Final Architecture Decisions

These decisions have already been made by the project owner. Do not change them without explaining the reason and obtaining approval.

| Area | Final decision |
| Product | NexCloud Personal |
| Architecture | Modular monolith |
| Storage strategy | Distributed |
| Automatic replication | Disabled |
| Laptop HDD | First-class local provider |
| Laptop availability | On-demand |
| Offline behavior | Both metadata cache and provider monitoring |
| Default routing | Automatic |
| Routing override | Manual |
| Google Drive | Multiple accounts |
| MEGA | Included in MVP |
| Telegram | Optional future integration |
| Storage engine | Rclone where supported |
| Backend | Python FastAPI |
| Frontend | React + TypeScript |
| Database | SQLite |
| Network access | Tailscale |
| Frontend hosting | Cloudflare Pages Free, optional |
| Mandatory cost | Rp0 |
| User model | Single-user |

### 3.1 Distributed Storage
Each file has one primary storage provider. Example: dataset.csv → Laptop HDD; skripsi.pdf → Google Drive Personal; photos.zip → MEGA; archive.pdf → Google Drive Academic. No automatic replication. The application must preserve the actual provider location of every file.

### 3.2 Laptop Offline Behavior
The laptop is an on-demand storage provider. When online: local files can be browsed; uploads and downloads can be performed; local HDD can be used as a transfer source or destination; provider health can be monitored. When offline: its provider status changes to OFFLINE; previously indexed metadata remains visible; local files are marked unavailable; operations requiring the HDD are disabled; other providers remain usable if an accessible backend is available. Critical distinction: cached metadata is not a cached file. The system must never imply that an offline local file can be opened or downloaded merely because it is still visible in the interface.

### 3.3 Backend Availability Limitation
The MVP backend runs on the laptop. If the laptop is powered off, its FastAPI backend is unavailable. A static frontend hosted on Cloudflare Pages does not provide backend functionality by itself. Therefore: frontend availability and backend availability must be shown separately; do not claim Google Drive and MEGA remain operational through NexCloud when the only backend is powered off; do not introduce paid always-on hosting; treat an alternative free always-on backend as a future research item, not an MVP assumption.

## PART 4. Technical Architecture

### 4.1 Recommended Stack
- Frontend: React, TypeScript, Vite, Tailwind CSS, shadcn/ui, TanStack Query, Zustand
- Backend: Python, FastAPI, Pydantic, SQLAlchemy, SQLite, Alembic, Asyncio
- Storage: Rclone, Local filesystem adapter, Google Drive adapter, MEGA adapter
- Network: Tailscale private networking, Windows Firewall, HTTPS where applicable
- Testing: Pytest, HTTPX, Vitest, React Testing Library, Playwright if practical
- Do not add dependencies without a clear reason. Prefer lightweight dependencies and avoid unnecessary abstraction.

### 4.2 High-Level Architecture
USER DEVICES — Android / Laptop / PC → NexCloud Backend → Storage Engine (Rclone) → Providers (Local HDD, Google Drive, MEGA).

### 4.3 Modular Backend Structure
Use a clean modular architecture. Backend: `backend/ ├── app/ │ ├── main.py │ ├── api/ │ │ ├── routes/ │ │ └── dependencies.py │ ├─ ...` Frontend: `frontend/ ├── src/ │ ├── app/ │ ├── components/ │ ├── features/ │ │ ├── dashboard/ │ │ ...` Adapt this structure if the existing project already has a better organization.

## PART 5. Storage Adapter Contract
All storage providers must implement a common adapter interface (`StorageAdapter` with `connect`, `disconnect`, etc.). The interface may be expanded to support streaming, pagination, cancellation, checksums, and resumable transfers.

### 5.1 Provider Capabilities
Each adapter must report its supported capabilities (supports_upload, supports_download, supports_rename, supports_delete, ...). Do not assume every provider supports every operation. Return explicit errors for unsupported operations.

### 5.2 Local Adapter
Configurable root directory (default example: D:/NexCloudStorage). Safe path resolution, path traversal protection, symbolic-link escape protection, disk capacity monitoring, file listing, file metadata, upload/download, folder creation, rename, delete, incremental scanning. The user must be able to configure the root directory. Never allow arbitrary filesystem access through API input.

### 5.3 Google Drive
Multiple independent accounts, OAuth authorization, account identification, file listing, upload/download, folder operations, rename, delete or trash according to provider semantics, quota reporting when supported, health checks, token expiration handling. Use provider-supported authentication. Do not hardcode credentials or tokens.

### 5.4 MEGA
Provider configuration, authentication, file listing, upload/download, folder operations where supported, rename/delete where supported, quota reporting where available, health checks, authentication failure handling. Verify the actual compatibility and behavior of the selected Rclone version before claiming full support.

### 5.5 Telegram
Not included in the MVP. Future implementation must use a user-owned or user-authorized bot and channel. Treat Telegram as an archive-oriented provider with documented limitations, not as a fully interchangeable storage provider.

## PART 6. File Identity and Metadata
### 6.1 File Identity
Each file must have an internal NexCloud UUID. A file identity consists of: NexCloud internal ID, Provider ID, Provider object ID, Parent folder ID, Provider-specific path, File metadata. Never use the filename as the unique identifier. Two files with identical names on different providers are different files.

### 6.2 Database Tables
providers (id, name, type, remote_name, status, enabled, last_health_check, last_seen_online, last_successful_scan, total_bytes, used_bytes, free_bytes, quota_status, priority, created_at, updated_at); files (id, provider_id, provider_object_id, parent_id, name, path, mime_type, size_bytes, checksum, modified_at, indexed_at, metadata_freshness, availability_status, is_starred, deleted_at); folders; transfers; jobs; audit_logs; settings; sessions. Use migrations. Avoid destructive database schema changes.

### 6.3 Metadata Freshness
Metadata freshness: FRESH / STALE / UNKNOWN. Availability: AVAILABLE / OFFLINE / UNVERIFIED / MISSING / PENDING. These concepts must remain separate. A stale file record does not prove that the physical file still exists.

## PART 7. Storage Routing
### 7.1 Routing Modes
Automatic routing is the default. Manual routing is available for every upload. The user can configure provider priority.
### 7.2 Automatic Routing Criteria
Provider online status, available quota, capacity, maximum upload size, provider capabilities, provider priority, user preferences, read-only status, upload restrictions. Never select an offline provider. Never treat unknown quota as unlimited. If no eligible provider exists, show a clear error and allow manual resolution.
### 7.3 Routing Pseudocode
`def select_provider(file, providers): ...` — starting point, not complete production implementation. Every routing decision must be logged.
### 7.4 No Automatic Replication
Do not copy every upload to multiple providers. If a future backup feature is proposed, it must be a separate explicitly enabled feature with a different data model and explicit user consent.

## PART 8. File Operations and Data Safety
Required operations: Browse, Upload, Download, Create folder, Rename, Delete, Copy, Move, Search, Star/unstar.
### 8.1 Cross-Provider Copy
Validate source → validate destination → check destination capacity → start transfer → track progress → verify destination → record destination file identity → mark operation complete.
### 8.2 Cross-Provider Move
A move must never delete the source prematurely. Validate source and destination → copy source to destination → verify destination by checksum if available, otherwise size and available metadata → mark destination verified → ask for confirmation before deleting source → delete source only after confirmation → update metadata → record the entire operation in audit logs. If verification fails, preserve the source.
### 8.3 Large Files
Use streaming. Do not load entire files into RAM. Support cancellation, progress reporting, detect partial transfers, implement resume only when the provider supports it, clean up incomplete temporary objects safely. Never label an incomplete file as verified.

## PART 9. Offline and Availability System
### 9.1 Provider State
ONLINE, OFFLINE, DEGRADED, AUTH_REQUIRED, UNKNOWN.
### 9.2 Laptop Offline Scenario
Detect failed health checks → set Local HDD provider to OFFLINE → preserve last indexed metadata → mark local files unavailable → disable operations requiring local provider access → keep frontend's cached listing available where possible → keep other connected providers usable if backend is still available → show last successful scan time.
### 9.3 Reconnection
Restore provider connection → run health check → perform incremental scan → reconcile metadata → detect missing or changed files → update availability → re-evaluate interrupted jobs → report recovery status.
### 9.4 Backend Offline
Frontend must show backend offline. Do not display stale data as live data. Cached metadata may be shown with a clear stale indicator. Do not claim any operation succeeded. Do not promise cloud operations will work without a backend.
### 9.5 Transfer Failure
States: QUEUED, RUNNING, PAUSED, INTERRUPTED, VERIFYING, COMPLETED, FAILED, CANCELLED. A queued job is not a successful transfer.

## PART 10. API Design — Base path `/api/v1`
Auth: POST /auth/login, POST /auth/logout, GET /auth/session, POST /auth/change-password. Dashboard: GET /dashboard/overview, GET /dashboard/activity. Providers: GET /providers, POST /providers, GET /providers/{id}, PATCH /providers/{id}, DELETE /providers/{id}, POST /providers/{id}/connect, POST /providers/{id}/disconnect, POST /providers/{id}/health-check, POST /providers/{id}/refresh-quota, POST /providers/{id}/scan, GET /providers/{id}/availability, POST /providers/{id}/reconcile. Files: GET /files, GET /files/{id}, POST /files/upload, GET /files/{id}/download, POST /files/folders, PATCH /files/{id}, POST /files/{id}/copy, POST /files/{id}/move, DELETE /files/{id}. Transfers: GET /transfers, GET /transfers/{id}, POST /transfers, POST /transfers/{id}/cancel, POST /transfers/{id}/retry. Search: GET /search, POST /search/reindex. System: GET /system/health, GET /system/version, GET /system/capabilities, GET /system/metadata-status. All endpoints must implement input validation, authorization, safe error handling, and appropriate HTTP semantics. Use pagination for file listings. Use streaming for large downloads and uploads. Do not expose internal provider credentials through API responses.

## PART 11. Frontend Requirements
Interface combines: (1) a Drive-like file manager, (2) a cloud storage control center.
- Main Navigation: Overview, All Files, Recent, Starred, Transfers, Providers, Trash, Settings.
- Dashboard: indexed storage, known used capacity, known free capacity, number of providers, online providers, offline providers, active transfers, recent activity, backend status, metadata freshness. Never add unknown quota to confirmed available capacity. Clearly label aggregate capacity as estimated or known.
- Provider Cards: provider name, provider type, account identifier, online/offline status, used capacity, available capacity, quota confidence, last health check, last scan, connection actions.
- File Browser: file name, file type, size, modified date, provider source, availability, metadata freshness. Support grid and list views, sorting, search, provider filters, file type filters, date filters, size filters, multi-select where safe.
- Transfer Manager: source provider, destination provider, filename, progress, transfer speed when available, status, error details, retry/cancel actions.
- Design Direction: clean modern cloud dashboard, minimal but information-rich, dark and light themes if practical, responsive for desktop and mobile browsers, clear provider status indicators, accessible contrast, consistent spacing and typography, avoid unnecessary animation. UI should prioritize usability over decorative complexity.

## PART 12. Security Requirements
### 12.1 Authentication
Single-user login, Argon2id password hashing, secure sessions, HttpOnly cookies, SameSite cookie policy, CSRF protection, rate limiting, session expiration, login error handling.
### 12.2 Credentials
No credentials in frontend code, no secrets in Git, no secrets in logs, no plaintext OAuth tokens, use Windows DPAPI or another appropriate OS-protected credential mechanism where possible, restrict access to Rclone configuration, use environment variables only for non-secret configuration or securely injected secrets.
### 12.3 Rclone RC
Rclone RC is powerful and must be treated as an internal privileged interface. Bind to localhost only, authentication enabled if used, never expose publicly, never connect frontend directly, backend must expose allowlisted operations only, do not pass arbitrary user-generated commands, use safe argument handling, never construct shell commands by concatenating untrusted input.
### 12.4 Filesystem Security
Restrict LocalAdapter to configured root, resolve paths safely, prevent path traversal, prevent symbolic-link escape, validate filenames, avoid arbitrary absolute path access, prevent command injection.
### 12.5 Network Security
Use Tailscale for private remote access, avoid opening public router ports, configure Windows Firewall, keep authentication enabled even within Tailscale, restrict CORS to trusted origins, use secure cookies and HTTPS where appropriate.
### 12.6 Encryption
Rclone Crypt may be supported as an optional feature. Do not activate it automatically. Explain what it encrypts, what metadata may remain visible, how key backup works, consequences of losing keys. Never promise that encryption makes all metadata invisible.

## PART 13. Zero-Cost Policy
The application must not require paid services. Forbidden mandatory dependencies: paid VPS, paid database, paid object storage, paid API, paid domain, paid subscription, automatic paid trial, credit card requirement. Potential free services must be verified against current terms before implementation. Use local services wherever possible. Cloudflare Pages Free is optional for static frontend hosting. It must not be mistaken for a persistent backend. Do not introduce a service that can incur automatic charges without explicit owner approval. The application must continue to work locally without Cloudflare Pages.

## PART 14. Implementation Roadmap — Phases in order
- PHASE 0 Repository Audit and Foundation: inspect repository, identify current implementation, review dependencies, identify existing bugs, create architecture notes, set up frontend and backend if missing, configure SQLite, implement health endpoint, configure environment, add .gitignore, add basic tests, write README, create implementation status report. Deliverables: working project scaffold, backend health endpoint, frontend starter page, SQLite initialization, environment template, test commands, documentation.
- PHASE 1 Storage Abstraction: define adapter contract, implement provider registry, implement capability model, implement LocalAdapter, implement health monitoring, implement path validation, implement provider error handling. Acceptance: Local HDD can be browsed; files can be uploaded and downloaded; folder creation, rename, and delete work safely; tests cover path traversal and root restrictions.
- PHASE 2 Cloud Providers: integrate Google Drive, support multiple Google accounts, integrate MEGA, implement credential management, implement provider health, implement quota detection, implement authentication expiry handling. Acceptance: each provider can be independently registered; provider status is accurate; real file listing works; real upload and download work; errors are explicit and recoverable.
- PHASE 3 Metadata Indexing: implement file identity, create database models, implement initial scan, implement incremental scan, implement metadata freshness, implement offline cache, implement filename search. Acceptance: files from all connected providers appear in one index; duplicate filenames remain distinguishable; offline metadata is clearly marked stale when appropriate.
- PHASE 4 File Management: upload, download, rename, create folder, delete, copy, move, transfer jobs, verification, transfer history. Acceptance: real CRUD operations work; cross-provider copy works; cross-provider move verifies before source deletion; failed operations do not corrupt the source.
- PHASE 5 Distributed Routing: automatic routing, manual provider selection, provider priority, capacity checks, availability checks, routing logs, no eligible provider handling. Acceptance: automatic upload selects an eligible provider; manual selection overrides automatic routing; offline or unknown-capacity providers are not incorrectly selected.
- PHASE 6 Offline System: backend availability detection, provider availability detection, metadata cache, stale metadata display, laptop reconnection, incremental reconciliation, interrupted transfer recovery, offline UI states. Acceptance: laptop offline does not cause false file availability; cloud provider operations remain possible while backend is reachable; reconnection updates metadata correctly; failed operations are not reported as successful.
- PHASE 7 Frontend Implementation: dashboard, file browser, provider manager, transfer manager, search, settings, offline indicators, responsive layout. Acceptance: real API integration; no fake data in production screens; clear error and loading states; usable on desktop and Android browser.
- PHASE 8 Security Hardening: authentication review, credential review, path traversal tests, command injection tests, CSRF and CORS review, session review, Rclone RC isolation, secret leakage review. Acceptance: no known critical security issues; credentials are not exposed; local storage root is protected; Rclone RC is not publicly reachable.
- PHASE 9 Deployment: Windows installation guide, backend startup script, Rclone setup guide, provider connection guide, Tailscale setup guide, optional Cloudflare Pages deployment, database backup, restore procedure, troubleshooting guide. Acceptance: NexCloud runs on the owner's Windows laptop; remote access works through Tailscale while the host is online; the application can be restored from backup; no mandatory paid service is required.

## PART 15. Testing and Quality Gates
Do not mark a phase complete until its acceptance criteria have been tested. Unit: adapter contract, routing, file identity, path validation, metadata freshness, provider state, transfer state, credential handling. Integration: Local HDD, Google Drive, multiple Google accounts, MEGA, upload, download, copy, move, rename, delete, quota detection, provider reconnection. Failure: laptop shutdown, laptop sleep, network disconnection, expired OAuth token, quota exceeded, provider unavailable, interrupted upload, interrupted download, duplicate filenames, missing source file, destination write failure, database restart. Security: unauthorized API access, path traversal, symbolic-link escape, command injection, credential exposure, CSRF, CORS, session misuse, Rclone RC exposure. Use disposable test files and test accounts. Do not run destructive tests against the owner's real data.

## PART 16. Required Documentation
Maintain: README.md, docs/PRD.md, docs/architecture.md, docs/security.md, docs/implementation-status.md, docs/setup-windows.md, docs/provider-setup.md, docs/deployment.md, docs/backup-restore.md, docs/testing.md, CHANGELOG.md. Update implementation status after each completed phase.

## PART 17. Coding Agent Rules
General: inspect before modifying; reuse existing code where reasonable; prefer small, testable modules; avoid unnecessary abstractions; avoid premature optimization; avoid unnecessary dependencies; keep code readable; use type hints; validate inputs; handle errors explicitly; write tests; update documentation; never fabricate test output. Development: do not implement all phases in one unreviewed code dump; complete one phase at a time; run relevant tests after each phase; keep the application runnable after every milestone; do not break working features without justification; report incomplete features honestly; if a provider integration is technically unsupported, explain the limitation and propose a safe alternative. Approval Boundaries: you may proceed independently with reversible code changes, tests, documentation, and local scaffolding. Request owner approval before: deleting or overwriting user data; performing destructive migrations; connecting a real account if authorization is required; changing storage strategy; introducing a paid service; publishing private services to the public internet; changing credential or encryption policies; enabling automatic replication. Never ask the owner to paste OAuth tokens, passwords, encryption keys, or other secrets into the conversation.

## PART 18. Initial Execution Instructions — Start now
Step 1 Inspect: inspect the current workspace and report existing files and directories, existing framework and versions, current implementation status, existing dependencies, existing tests, existing bugs or architectural problems, whether the workspace is empty or contains an existing NexCloud project. Do not assume the repository is empty. Step 2 Architecture Gap Analysis: compare the existing project with this specification. Create a table: Requirement | Existing status | Required action — rows: Frontend, Backend, Database, Storage abstraction, Local provider, Google Drive, MEGA, Metadata cache, Routing, Authentication, Security. Step 3 Execution Plan: provide phase breakdown, files to create or modify, dependencies, risks, testing approach, expected deliverables. Step 4 Start Implementation: after the audit, implement Phase 0. Do not start real provider integrations before the foundation and adapter contract are tested. Once Phase 0 passes, continue sequentially through the MVP phases when the environment and required credentials are available. Do not wait unnecessarily between safe, reversible development steps. If a task requires real user credentials or an external authorization step, prepare the integration and request authorization rather than making assumptions. Step 5 Report Every Milestone: for each phase, report Completed (what is actually implemented), Changed Files, Dependencies, Tests (actual test commands and results), Limitations, Next Phase.

## PART 19. Final MVP Acceptance Criteria
Local HDD works as a real provider; multiple Google Drive accounts can be managed; MEGA works as a real provider; all connected files can be browsed through one interface; file identities remain provider-aware; upload works with automatic routing; upload works with manual routing; download works; rename, folder creation, and deletion work where supported; cross-provider copy works; cross-provider move verifies the destination before source deletion; provider online/offline states are accurate; cached metadata remains visible when a provider is offline; offline files are not falsely presented as available; transfer jobs and failures are visible; credentials are protected; Rclone RC is not exposed publicly; the application works locally without mandatory paid services; remote access works through Tailscale when the laptop is powered on and connected; documentation explains installation, configuration, backup, and recovery.

## PART 20. Final Product Principle
NexCloud is not trying to manufacture one enormous cloud drive from unrelated services. It is building a private control layer over multiple independent storage systems. Every file must have a traceable location. Every operation must be verifiable. Every provider must report its actual capabilities and availability. Every limitation must be communicated honestly. Build a reliable personal storage system first. Add convenience and intelligence only after the foundation is proven.

END OF MASTER HANDOFF DOCUMENT.

Cara meneruskannya ke Muse.ai (dari ChatGPT): buka workspace/repository NexCloud di Muse.ai; pastikan Muse memiliki akses ke file proyek; salin seluruh dokumen di atas dan kirim sebagai instruksi utama; jika Muse meminta konfirmasi sebelum mengubah file, izinkan perubahan kode yang aman dan reversibel; jangan masukkan password Google Drive, MEGA, OAuth token, atau encryption key ke prompt — autentikasi dilakukan melalui konfigurasi Rclone yang aman. Catatan penting: Muse diminta audit terlebih dahulu, bukan langsung membangun, karena akan memeriksa kode yang sudah ada, menganalisis kesenjangan teknis, dan menyampaikan rencana implementasi yang akurat. Setelah Muse selesai audit, kirimkan kembali hasil audit, rencana implementasi, dan daftar file yang akan diubah untuk validasi arsitektur dan pengujian sebelum pengembangan dilanjutkan.
