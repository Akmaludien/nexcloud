# NexCloud Personal — Architecture Notes (Phase 8)

Acuan: PRD v1.1.0 + Handover v1.0. Dokumen ini mencatat arsitektur yang
SUDAH diimplementasikan di Phase 0 dan yang direncanakan — bukan janji
tentang sesuatu yang belum ada.

## Bentuk saat ini (Phase 0)

```
nexcloud/
├── apps/api/          FastAPI + SQLite (stdlib)
│   ├── app/
│   │   ├── main.py            create_app() + lifespan (init DB)
│   │   ├── config.py          env-only, tanpa secrets
│   │   ├── database.py        sqlite3: tabel meta (schema_version)
│   │   └── api/routes/
│   │       └── system.py      GET /system/health|version|capabilities
│   ├── tests/                 pytest, DB sementara per test
│   └── data/nexcloud.db       dibuat saat runtime (gitignored)
├── apps/web/          Vite + React 19 + TS + Tailwind v4
│   └── src/
│       ├── App.tsx            starter page: status backend asli
│       └── lib/api.ts         fetch /system/health + /capabilities
└── docs/              PRD, Handover, status, arsitektur, keamanan
```

Alur data Phase 0: browser → Vite dev server (proxy `/api`) → FastAPI
(127.0.0.1:8000) → SQLite. Tidak ada provider, tidak ada Rclone, tidak
ada kredensial yang mengalir ke mana pun.

## Keputusan arsitektur yang berlaku (PRD v1.1.0 §2.4)

Modular monolith; storage distributed (satu file = satu provider, tanpa
replikasi otomatis); metadata source of truth SQLite; laptop HDD
first-class provider on-demand; offline = metadata cache + provider
monitoring; remote access Tailscale; frontend statis opsional di
Cloudflare Pages Free; backend tetap di laptop; biaya Rp0.

## Keputusan Phase 0 (menyimpang dari Handover — dicatat)

1. **SQLite via stdlib, bukan SQLAlchemy/Alembic.** Handover §4.1
   mencantumkan SQLAlchemy + Alembic. Phase 0 hanya butuh bukti DB hidup,
   jadi ORM ditunda ke Phase 3 (saat model metadata lengkap dibuat).
   Keuntungan: dependency lebih ringan untuk laptop target.
2. **Endpoint `GET /system/capabilities` ditambahkan.** PRD §12
   mencantumkannya; implementasi mengembalikan kemampuan nyata
   (`providers: []`, daftar `not_implemented`).
3. **Tidak ada shadcn/ui, TanStack Query, Zustand di Phase 0.**
   Handover §4.1 mencantumkannya untuk frontend lengkap (Phase 7).
   Starter page Phase 0 memakai `fetch` + `useState` saja — cukup dan
   ringan; library tersebut ditambahkan saat dibutuhkan.

## Phase 1 — Storage Abstraction (SELESAI 6 Nov 2026)

```
apps/api/app/storage/
├── __init__.py        exports publik paket
├── errors.py          ProviderError + turunan (path/root/not-found/...)
├── capabilities.py    Capability (flags) + LOCAL / NOT_IMPLEMENTED
├── paths.py           validate_rel_path + resolve_within_root
├── base.py            StorageAdapter ABC, FileEntry, ProviderHealth,
│                      DiskUsage, ProviderStatus
├── local.py           LocalAdapter (root terkonfigurasi)
├── registry.py        ProviderRegistry + build_default_registry
└── rclone.py          RcloneAdapter SKELETON (Phase 2)
```

Alur data Phase 1: `GET /system/capabilities` → registry →
`health_check_all()` → tiap adapter melaporkan status + capability
nyata. Operasi file (`upload`, `download`, `rename`, …) ada di
lapisan adapter (in-process) — belum ada endpoint HTTP untuknya
(Phase 4).

### Keputusan Phase 1 (dicatat)

1. **Kontrak SYNC, bukan async.** Handover mencontohkan `async def`,
   tapi I/O Phase 1 adalah filesystem biasa dan endpoint FastAPI
   sync sudah berjalan di threadpool. Provider yang butuh async
   nanti dapat membungkus blocking call-nya dengan cara yang sama.
2. **RcloneAdapter sebagai skeleton, bukan integrasi.** Integrasi
   Rclone penuh adalah Phase 2; skeleton yang jujur (semua operasi
   raise `NotImplementedError`, capabilities semua False) dipilih
   agar tidak ada klaim palsu.
3. **Upload atomik + streaming.** Upload menulis ke temp file lalu
   `os.replace` setelah verifikasi ukuran; download streaming chunk
   1 MiB. File besar tidak pernah dimuat penuh ke RAM.
4. **Dua jalur path: `_resolve` vs `_lexical`.** `_resolve` mengikuti
   symlink (untuk baca/tulis konten, setelah validasi escape);
   `_lexical` menamai entry itu sendiri (untuk rename/delete/stat).
   Pemisahan ini lahir dari bug nyata yang ketemu saat testing:
   rename/delete symlink sempat mengenai TARGET, bukan link-nya.
5. **`..` ditolak mentah-mentah.** Bahkan `a/../b` yang hasil
   normalisasinya tetap di dalam root ditolak — strictness yang
   disengaja.
6. **Root tidak pernah dibuat diam-diam.** `ensure_root` tanpa
   persetujuan eksplisit melempar `RootMissingError`; startup tidak
   pernah gagal karena root belum ada (adapter melaporkan
   OFFLINE/UNKNOWN).

### Batasan LocalAdapter (ringkas — lengkap di implementation-status §9)

- Tanpa enkripsi (ditunda, keputusan owner). Tanpa Rclone, tanpa
  routing, tanpa replikasi. Copy hanya file; delete menolak folder
  tidak kosong; tidak ada recursive delete. `scan` adalah raw walk
  (bukan indeks). Upload membuat folder parent yang hilang di dalam
  root. Checksum: `FileEntry.checksum` masih None di adapter —
  SHA-256 dihitung di layer indexing (Phase 3), bukan di adapter.

## Phase 3 — Metadata & Indexing (SELESAI 6 Nov 2026)

Model metadata lengkap di SQLite + scan + search, di atas kontrak
adapter Phase 1. Detail lengkap di implementation-status §12.

### Model metadata (`app/db/models.py`)

- 8 tabel sesuai PRD §7.1 / Handover 6.2: `providers`, `files`,
  `folders`, `transfers`, `jobs`, `audit_logs`, `settings`,
  `sessions`. Timestamp = string ISO 8601 UTC; payload JSON = teks.
- `providers.id` = slug registry (mis. `local-hdd`), bukan UUID.
  UUID hanya untuk files/folders/transfers/jobs/audit-logs/sessions.
- `files` unik pada `(provider_id, provider_object_id)`. Untuk
  LocalAdapter, provider object id = relative path — rename lokal
  terlihat sebagai delete + create (baris lama Missing, baris baru
  dibuat). Provider dengan object id stabil (Drive/MEGA) tidak
  punya masalah ini.
- Freshness (`fresh`/`stale`/`unknown`) dan availability
  (`available`/`offline`/`unverified`/`missing`/`pending`) adalah
  kolom terpisah — metadata stale bukan bukti file masih ada.

### Migrasi (`app/db/migrations.py`)

- SQLAlchemy 2.0.44 dipakai; **Alembic TIDAK** — didokumentasikan di
  file itu: DB SQLite single-user, skema berubah sekali per fase dan
  direview owner; Alembic menambah failure mode (Mako, env.py,
  batch-mode SQLite) yang tidak sebanding. `CURRENT_SCHEMA_VERSION
  = 2` (v1 = tabel `meta` saja, v2 = 8 tabel metadata).
- Migrasi non-destruktif dan idempotent (`create_all` + ledger
  `meta`), dijalankan di lifespan startup setelah `init_db()`.

### Scan (`app/indexer.py`)

- `scan_provider(adapter, session, full=…)`: walk penuh tiap scan
  (deteksi hapusan butuh listing lengkap), reconcile ke SQLite.
- Incremental: file yang size+mtime-nya sama tidak di-hash ulang;
  hanya file baru/berubah yang (re-)hash SHA-256 via
  `adapter.download` (streaming). Full scan: pre-mark semua baris
  STALE/UNVERIFIED, lalu re-verifikasi + re-hash semuanya.
- File yang hilang dari walk → MISSING + STALE, baris dipertahankan.
  Provider offline → scan dilewati, baris dipertahankan sebagai
  cache (OFFLINE + STALE). Konten tak terbaca → checksum None,
  UNVERIFIED. Tiap scan menulis `audit_logs`.

### Search (`app/api/routes/search.py`)

- `GET /api/v1/search?q=…` — LIKE pada `files.name`
  (case-insensitive ASCII), `%`/`_` di-escape; filter
  `provider_id`; limit maks 100 + offset. Hasil selalu membawa
  `provider_id` + `provider_object_id`.
- `POST /api/v1/search/reindex` — memicu scan (sinkron), per
  provider atau semua; mengembalikan ScanReport. Bukan operasi
  file — file CRUD via HTTP adalah Phase 4.

### Batasan Phase 3 (ringkas — lengkap di implementation-status §12)

- Scan hanya LocalAdapter; search hanya nama file; reindex sinkron
  (job queue Phase 6); folder terhapus tidak di-prune dari indeks;
  tidak ada endpoint `/providers`/`/files`, tidak ada UI search,
  tidak ada auth, tidak ada enkripsi.

## Phase 4 — File Management, local only (SELESAI 6 Nov 2026)

Operasi file lewat HTTP di atas LocalAdapter. Detail lengkap di
implementation-status §14.

### Service layer (`app/files_service.py`)

Satu fungsi = satu operasi adapter + satu update indeks + satu
baris transfer + satu baris audit. Aturan yang ditegakkan di sini:

- Upload target dipilih routing engine (Phase 5): tanpa
  `provider_id` = otomatis, eksplisit = manual override.
- Copy/move hanya dalam provider; cross-provider ditolak 400.
- Verifikasi sebelum sumber dihapus: tujuan move/copy diverifikasi
  (size + SHA-256) — gagal → rollback rename / hapus salinan.
- File baru selalu UUID baru; tombstone di object id yang sama
  dihapus dulu (riwayat di audit + transfers). Rename/move
  mempertahankan UUID sumber — perbaikan atas keterbatasan scanner
  Phase 3 yang hanya melihat path.
- Delete = hapus fisik + tombstone (`deleted_at`, MISSING); butuh
  konfirmasi eksplisit; tanpa restore di fase ini.
- Error mapping: 404/409/400/503/501/502 — tidak pernah 200 untuk
  operasi yang gagal. Request yang ditolak sebelum kerja dimulai
  bukan transfer (tidak ada baris transfer untuknya).

### Endpoint (`app/api/routes/files.py`, `transfers.py`)

`GET /files` (filter provider/folder/search + pagination, beserta
folder dalam listing yang sama), `GET /files/{id}`,
`POST /files/upload` (multipart, 201, checksum ekspektasi opsional),
`GET /files/{id}/download` (streaming + Range → 206/416),
`POST /files/folders`, `POST /files/{id}/rename`,
`PATCH /files/{id}` (alias rename, PRD §12.2),
`POST /files/{id}/copy` (201, UUID baru),
`POST /files/{id}/move` (UUID stabil),
`DELETE /files/{id}` (konfirmasi wajib),
`GET /transfers` + `GET /transfers/{id}` (read-only).

### Batasan Phase 4 (ringkas — lengkap di implementation-status §14)

- Upload tanpa provider eksplisit kini di-routing otomatis;
  copy/move hanya dalam provider; delete tanpa restore; tidak ada
  delete folder via API; Range download tanpa seek asli (prefix
  dibaca lalu dibuang); transfer download dicatat sebelum streaming
  selesai; rollback verifikasi tidak dites deterministik; tidak ada
  endpoint `/providers`, tidak ada UI file browser, tidak ada auth,
  tidak ada enkripsi.

## Phase 5 — Distributed Routing (SELESAI 6 Nov 2026)

Routing hybrid di atas registry — engine tidak pernah hardcode
provider id; ia menilai apa yang dilaporkan registry (capability,
health live, kapasitas `disk_usage()`). Provider Drive/MEGA (Phase
2) dinilai kode yang sama tanpa perubahan engine. Detail lengkap di
implementation-status §15.

### Engine (`app/routing/engine.py`)

- **Automatic (default):** semua adapter dinilai; yang eligible
  di-skor `priority * 1000 + free_ratio * 100 - penalti`
  (DEGRADED −100, free < 10% total −50), seri → provider id
  terkecil. Rule `routing.default_provider_id` menang bila eligible;
  bila tidak eligible, scoring jalan seperti biasa (preferensi,
  bukan override — tidak pernah error karenanya).
- **Manual override** (`provider_id` eksplisit per upload /
  `GET /routing/decision?provider_id=…`): provider divalidasi penuh
  — unknown → 404, offline → 503, disabled → 400, read-only/tanpa
  upload → 501, ukuran melebihi max → 400. Gagal = error eksplisit,
  TIDAK PERNAH fallback diam-diam ke provider lain.
- **Kapasitas unknown = unknown** (bukan unlimited, bukan nol):
  `disk_usage()` gagal → kapasitas unknown. Mode otomatis melewati
  provider itu; manual override mengizinkan dengan catatan
  eksplisit di audit log. Kandidat juga harus menyisakan
  `routing.min_free_bytes` (default 0) setelah upload:
  `free >= size + min_free`. Upload streaming tidak tahu ukuran di
  awal — keputusan routing saat itu hanya memeriksa free space
  (dicatat di audit); write yang kehabisan disk tetap gagal
  sebagai transfer failed, bukan sukses.
- **Satu file = satu provider** — engine mengembalikan tepat satu
  target; tidak ada replikasi otomatis (PRD §5, Handover §7.4).
- **Audit:** tiap keputusan — pilihan otomatis, manual override,
  DAN kegagalan (tidak ada provider eligible) — ditulis ke
  `audit_logs` (`action=routing_decision`) berisi mode, alasan,
  dan penilaian per provider, lalu di-commit segera (keputusan
  adalah fakta walau upload sesudahnya gagal).
- **Tanpa perubahan skema** (schema tetap v2): rule disimpan di
  tabel `settings` (`routing.default_provider_id`,
  `routing.min_free_bytes`); prioritas di `providers.priority`
  (sudah ada sejak Phase 3).

### Endpoint (`app/api/routes/routing.py`)

`GET /routing/decision` (preview; `size_bytes` opsional,
`provider_id` opsional = manual override; preview juga dicatat di
audit dengan `preview: true`), `GET /routing/rules`,
`POST /routing/rules` (default provider / min free / prioritas;
provider tak dikenal → 404, min free negatif → 422).
`POST /files/upload` tanpa `provider_id` kini 201 via routing
(sebelumnya 422).

### Batasan Phase 5 (ringkas — lengkap di implementation-status §15)

- Baru satu provider nyata (local-hdd); scoring multi-provider
  dites dengan adapter palsu, bukan provider cloud sungguhan.
- Keputusan routing memakai health check saat itu — provider bisa
  berubah status antara keputusan dan write; write yang gagal
  tetap dilaporkan sebagai transfer failed.
- Ukuran upload stream tidak diketahui saat routing (hanya free
  space yang diperiksa); aturan berdasarkan jenis file belum ada
  (PRD tidak menyebutnya — tidak dikarang).
- Tidak ada aturan routing per folder; prioritas diubah lewat
  `/routing/rules`, bukan `PATCH /providers/{id}` (itu Phase 2).

## Phase 6 — Offline System (SELESAI 6 Nov 2026)

"Offline" di sini berarti root lokal tidak tersedia (folder
hilang / tidak ter-mount), backend restart, atau laptop mati lalu
hidup lagi — baru satu provider nyata (local-hdd), jadi belum ada
skenario "cloud tetap jalan saat laptop mati" (itu butuh Phase 2 +
backend di host lain). Sistem dirancang agar provider cloud bisa
ikut belakangan tanpa merombak: semua logika berjalan di atas
kontrak `StorageAdapter` + registry, bukan hardcode local.
Detail lengkap di implementation-status §16.

### Availability (`app/availability.py`)

- **Health refresh** — `refresh_provider_status(session, registry,
  provider_id?, reconcile_on_reconnect?)`: health check live per
  provider, disimpan (`status`, `last_health_check`;
  `last_seen_online` hanya maju saat ONLINE; kuota dari
  `disk_usage()` saat ONLINE). Perubahan status = satu baris audit
  (`provider_status_changed`); status yang tidak berubah TIDAK
  di-log ulang (audit mencatat transisi, bukan polling).
- **Offline marking** — transisi ke non-online menandai baris
  terindeks OFFLINE + STALE (`indexer.mark_provider_offline`) +
  audit `provider_offline`. Metadata cache tetap terlihat, tidak
  pernah disajikan sebagai data segar.
- **Reconnect + reconciliation** — transisi offline → online
  menjalankan scan incremental (`scan_provider(full=False)`):
  file yang berubah/hilang selama offline terdeteksi (updated /
  missing / new), baris yang terlihat kembali FRESH/AVAILABLE.
  Row provider yang baru dibuat (first sighting) TIDAK memicu
  scan — indexing di boot pertama adalah reindex eksplisit, bukan
  efek samping startup.
- **Tiga jalur refresh** — (1) startup pass di lifespan
  (`startup_availability`: pulihkan transfer terputus + refresh +
  reconcile yang reconnected; tidak pernah menggagalkan startup);
  (2) monitor latar belakang ringan (satu asyncio task, interval
  `NEXCLOUD_HEALTH_CHECK_INTERVAL_SECONDS`, default 300 dtk, 0 =
  mati; tiap pass jalan di thread, gagal → stderr + coba lagi
  interval berikut); (3) on-demand
  `POST /providers/{id}/health-check` (reconcile saat reconnect)
  dan `POST /providers/{id}/reconcile` (refresh + scan incremental
  eksplisit; 503 bila provider masih offline).
- **Status tersimpan adalah sumber kebenaran API** —
  `GET /files` dan `GET /search` membawa ringkasan `providers`
  (status + `last_health_check` + hitungan fresh/stale/available/
  offline/missing); `GET /files/{id}` membawa `provider_status`;
  `GET /system/metadata-status` agregat hitungan freshness +
  availability; `GET /system/health` membawa status live provider.
  UI Phase 7 tidak perlu menebak state offline.
- **Interrupted transfers** — `recover_interrupted_transfers` di
  startup: transfer `pending`/`in_progress` yang tertinggal
  menjadi `interrupted` (tidak pernah `completed`), + audit
  `transfer_interrupted` per transfer. Download yang terputus di
  tengah stream ditutup `interrupted` oleh wrapper streaming
  (`files_service.finalize_download`, idempotent) dengan bytes
  yang benar-benar terkirim; download penuh tetap `completed`.
  Resume download = HTTP Range (`bytes=N-` → 206, sudah ada sejak
  Phase 4). Upload gagal di tengah jalan tidak meninggalkan file
  parsial (atomik, temp + rename) — restart = upload ulang, lalu
  verifikasi checksum.

### Transfer recovery (`app/transfer_recovery.py`)

- **Retry** (`POST /transfers/{id}/retry`): rename/move/copy/
  delete/create_folder yang `failed`/`interrupted`/`cancelled`
  dijalankan ulang dari `retry_payload` (kolom baru
  `transfers.retry_payload`, skema v3 — migrasi non-destruktif
  `ALTER TABLE ... ADD COLUMN` + guard PRAGMA). Retry = percobaan
  baru dengan baris transfer BARU (service function yang sama,
  verifikasi + rollback yang sama); baris gagal lama tetap sebagai
  riwayat, tidak pernah ditulis ulang jadi sukses.
- **Tidak bisa retry server-side** (409 eksplisit): upload /
  download — bytes-nya tidak pernah disimpan backend, jadi klien
  harus mengulang (upload aman karena atomik; download resume via
  Range). `completed` / `in_progress` / `pending` / `paused` juga
  409 dengan alasan.
- **Cancel** (`POST /transfers/{id}/cancel`): hanya baris
  `pending`/`paused`. Transfer `in_progress` tidak bisa dibatalkan
  (berjalan sinkron di dalam satu request); yang sudah selesai /
  gagal adalah terminal.

### Batasan Phase 6 (ringkas — lengkap di implementation-status §16)

- Belum ada antrean/paused transfer sungguhan (transfer berjalan
  sinkron di dalam request); tidak ada resume upload per-byte
  (belum ada protokol chunked upload); pause/resume transfer belum
  diimplementasikan.
- Health check periodik hanya menyegarkan status + reconcile saat
  reconnect — tidak ada file watcher / deteksi perubahan real-time.
- Reconcile saat reconnect adalah scan incremental sinkron (bisa
  lambat di pohon file raksasa).

## Phase 7 — Frontend (SELESAI 6 Nov 2026)

Satu sumber kebenaran: semua angka/status di UI berasal dari API
backend live. Tidak ada data hardcode, tidak ada mock di UI
produksi — mock hanya ada di test (fetch di-stub di sana).

### Struktur (`apps/web/src/`)

- `lib/api.ts` — client bertipe penuh untuk semua endpoint
  Phase 0–6 (system, providers, files, search, transfers,
  routing) + `ApiError` (status HTTP + `detail` backend).
  Download memakai `fetch` → blob → object URL → klik anchor.
- `lib/format.ts` — `formatBytes` (null/undefined = "tidak
  diketahui", bukan 0 dan bukan unlimited), `formatDate`
  (id-ID), label Indonesia + warna status (`statusTone` — satu
  sumber kebenaran: online/available/fresh/completed hijau,
  offline/missing/failed/interrupted merah, degraded/stale/
  unverified/pending kuning, in_progress/verifying biru,
  unknown/cancelled abu-abu).
- `components/ui.tsx` — `Badge`, `Loading`, `ErrorBox`,
  `EmptyState`, `Section`, kelas input/tombol bersama.
- `components/Dashboard.tsx` — health + capabilities +
  metadata-status + providers; banner offline bila ada provider
  offline ("metadata hanyalah cache — file tidak bisa diunduh/
  ditulis; stale bukan bukti file tersedia").
- `components/FileBrowser.tsx` — filter provider, breadcrumb
  (stack navigasi di state — folder id ancestor tidak ditebak
  dari path), folder + file dalam satu listing, pagination 50,
  upload (otomatis via routing / manual per provider), download
  (dinonaktifkan untuk file offline/missing), rename, move/copy
  (form provider + path tujuan), delete dua langkah (klik Hapus
  → konfirmasi "Ya, hapus" → `DELETE ?confirm=true`), buat
  folder. Error API ditampilkan apa adanya.
- `components/SearchPanel.tsx` — cari nama file (GET /search)
  + reindex (POST /search/reindex, opsi full) dengan laporan
  scan per provider (dilihat/baru/diperbarui/hilang/error).
- `components/ProvidersPanel.tsx` — daftar provider (kapasitas
  + last_seen_online + health check terakhir), detail +
  availability (hitungan fresh/stale/available/offline/missing,
  `as_of`), tombol health-check + reconcile (hasil JSON
  ditampilkan, error 503 ditampilkan apa adanya). TIDAK ADA
  form tambah akun (Phase 2) — tidak ada OAuth palsu.
- `components/TransfersPanel.tsx` — riwayat + filter
  status/jenis + pagination; retry/cancel hanya diaktifkan
  untuk status yang backend izinkan (retry: failed/interrupted/
  cancelled; cancel: pending/paused) — penolakan 409
  ditampilkan sebagai pesan error, bukan disembunyikan.
- `components/SettingsPanel.tsx` — aturan routing (default
  provider, min free bytes, prioritas per provider) + preview
  keputusan routing (ukuran opsional + override provider) dengan
  tabel kandidat (eligible, skor, sisa, alasan).
- `App.tsx` — shell: cek health + capabilities dulu; backend
  mati → halaman "Backend offline" (perilaku Phase 0); online →
  navigasi 6 tab (Dashboard, File, Cari, Provider, Transfer,
  Pengaturan) + badge status di header.

### Keputusan library (dicatat)

shadcn/ui, TanStack Query, dan Zustand **TIDAK dipakai** di
Phase 7. Alasan: aplikasi single-user lokal, 6 halaman, pola
fetch + `useState`/`useEffect` sudah cukup; ketiganya menambah
risiko peer-dep (npm install di VM ini sudah butuh
`--legacy-peer-deps`) dan kompleksitas build tanpa manfaat
jelas untuk scope ini. Keputusan ditinjau ulang bila halaman/
state tumbuh (mis. polling berkala, invalidasi cache) — saat
itu TanStack Query adalah kandidat pertama.

### Batasan Phase 7 (ringkas — lengkap di implementation-status §17)

- Frontend TIDAK dites di browser sungguhan (hanya vitest +
  build + curl proxy ke backend live); tidak ada screenshot /
  klik manual. Perilaku render per komponen ter-cover vitest,
  bukan uji browser.
- Vite di VM ini mengikat `[::1]:5173` — verifikasi live harus
  memakai `http://localhost:5173`, bukan `127.0.0.1:5173`.
- Tidak ada polling berkala di UI (refresh manual); tidak ada
  progress upload/download; tidak ada restore file yang
  dihapus (tombstone hanya penanda audit); tidak ada
  multi-select / drag-and-drop; tidak ada auth (Phase 8).

## Phase 8 — Authentication & Security Hardening (SELESAI 6 Nov 2026)

Satu password, satu pengguna. Tidak ada perubahan skema (tetap v3):
hash password di `settings`, sesi di tabel `sessions` Phase 3.

### Struktur (`apps/api/app/`)

- `auth.py` — Argon2id (`argon2-cffi`), sesi (token acak +
  SHA-256 yang disimpan), cookie (session HttpOnly + SameSite=Lax,
  CSRF readable-JS + SameSite=Lax), audit auth, perbandingan CSRF
  constant-time. Bukan enkripsi file — hashing password + keamanan
  sesi saja.
- `rate_limit.py` — `LoginLimiter` (gagal login saja yang
  dihitung; lockout + Retry-After) dan `ApiLimiter` (sliding
  window 60 dtk); in-memory, di `app.state`.
- `api/dependencies.py` — `require_auth` (cookie atau Bearer →
  401) dan `require_auth_csrf` (auth + CSRF untuk method
  state-changing dengan auth cookie).
- `api/routes/auth.py` — `GET /auth/session`,
  `POST /auth/setup` (sekali pakai, 409 setelahnya),
  `POST /auth/login` (429 saat lockout),
  `POST /auth/logout`, `POST /auth/change-password` (mencabut
  semua sesi).
- `main.py` — dependency `require_auth_csrf` di router
  search/files/transfers/routing/providers;
  `GET /system/metadata-status` dilindungi di `system.py`;
  middleware rate limit umum (kecuali health/version/OPTIONS);
  CORS `allow_credentials=True` + origin allowlist + header
  eksplisit.

### Alur request (Phase 8)

Browser → (Vite proxy `/api` atau langsung ke backend) →
middleware rate limit → CORS → dependency auth (sesi + CSRF bila
perlu) → route → SQLite. Endpoint publik tanpa sesi hanya
`GET /system/health|version|capabilities`, `GET /auth/session`,
`POST /auth/login|setup`. Frontend (`lib/api.ts`) mengirim
`credentials: "include"` + header `X-CSRF-Token` otomatis, dan
handler `onUnauthorized` global mengembalikan shell ke layar
login saat API menjawab 401.

### Batasan Phase 8 (ringkas — lengkap di implementation-status §19)

- Reset password yang lupa belum ada endpointnya (prosedur manual
  ada di `docs/backup-restore.md` §4, Phase 9); tidak ada daftar
  sesi aktif di UI; rate limiter in-memory per proses (restart
  mereset hitungan); cookie `Secure` mati default (loopback HTTP);
  tidak ada 2FA/passkey; frontend tidak dites di browser sungguhan.

## Phase 9 — Deployment (SELESAI 6 Nov 2026)

Fase dokumentasi + script, bukan fitur baru. Versi tetap 0.8.0 /
phase 8, schema tetap v3, tanpa dependency baru.

- **Dokumen:** `docs/deployment.md` (panduan lengkap),
  `docs/setup-windows.md` (instalasi Windows langkah demi langkah),
  `docs/backup-restore.md` (backup, restore, reset password).
- **Menjalankan di laptop:** `scripts/start-nexcloud.bat` /
  `start-nexcloud.ps1` — setup pertama kali (venv, pip install,
  npm install, build) + tanya persetujuan sebelum membuat
  `D:\NexCloudStorage` + jalankan backend `:8000` dan frontend
  `vite preview` `:5173` di dua jendela. `scripts/dev.sh` (Linux)
  diperbaiki: memanggil binary vite langsung (bukan `npm run dev`),
  karena kill terhadap wrapper npm tidak mematikan proses vite
  anaknya (server tertinggal di :5173 — bug ketemu saat testing
  Phase 9, diperbaiki + diverifikasi).
- **Frontend hasil build:** `vite.config.ts` mendapat bagian
  `preview` (proxy `/api` → `127.0.0.1:8000`, sama seperti dev)
  sehingga `npm run preview` bisa menyajikan `dist/` di laptop
  tanpa dev server — diverifikasi live (halaman 200, health via
  proxy 0.8.0/phase 8, session `setup_required: true`).
- **Remote access:** Tailscale (backend bind IP Tailscale via
  `NEXCLOUD_HOST`, CORS ditambah origin Tailscale) — panduan saja,
  belum dites end-to-end. **Cloudflare Pages: hanya panduan
  manual, tanpa deploy.** Batasan yang dicatat jujur: login dari
  Pages tidak bekerja dengan cookie `SameSite=Lax` (lintas situs)
  dan backend HTTP di belakang halaman HTTPS kena mixed content —
  jalur yang disarankan adalah Tailscale + frontend dari laptop.
- **Backup/restore:** hentikan backend → salin `data/nexcloud.db`
  (+ isi `D:\NexCloudStorage`); backup online lewat `sqlite3
  .backup`; reset password lupa = hapus baris
  `auth.password_hash` + semua baris `sessions`, lalu setup lagi.

## Yang belum diputuskan (memblokir detail Phase 2)

- Backend Go vs FastAPI: **diputus — FastAPI**.
- Storage zones v1.0.0 vs distributed murni v1.1.0: **diputus 6 Nov —
  TIDAK dipakai** (arsitektur v1.1.0 murni; routing hybrid tetap
  pendekatan utama, engine-nya Phase 5 — SELESAI 6 Nov 2026).
- Enkripsi MVP: **diputus 6 Nov — DITUNDA.** Phase 1 tanpa
  AES-256-GCM+BLAKE3 maupun Rclone Crypt; Rclone Crypt dievaluasi
  sebagai fitur opsional nanti. Jangan klaim file terenkripsi.
- Lokasi root HDD di laptop Akmal: **diputus 6 Nov —
  `D:/NexCloudStorage`** (default `NEXCLOUD_LOCAL_ROOT`; dapat
  diubah via env; pembuatan folder butuh persetujuan owner).
- Model metadata + migrasi: **diputus 6 Nov — SQLAlchemy 2.0 +
  migrasi manual berversi, tanpa Alembic** (lihat Phase 3 di atas).
