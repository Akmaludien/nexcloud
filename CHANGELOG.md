# Changelog: NexCloud Personal

## 0.8.3 (Warm Obsidian & Precision Amber Theme: Eliminasi Total AI Slop Biru) - 2026-11-07

- Perombakan Identitas Visual: Mengganti palet navy slate (#020617) dan sky/cyan blue (#0284c7 / #38bdf8) yang terkesan template AI generic dengan tema Opsi A yang disetujui owner: "Warm Obsidian & Precision Amber" (terinspirasi dari hardware workstation analog Dieter Rams & Teenage Engineering).
- Palet Warna Baru:
  - Latar belakang: Warm Obsidian (#111113), arang netral-hangat tanpa refleksi biru.
  - Kartu & Kontainer: Warm Charcoal (#18181c) dengan border Muted Zinc (#28282e).
  - Teks: Warm Chalk (#f4f4f5) dan Neutral Zinc (#a1a1aa).
  - Aksen Kunci: Precision Amber (#d97706 / hover #b45309) pada tombol aksi primer, indikator tab aktif, dan spinner muat.
  - Cincin Fokus Keyboard: Solar Amber (#f59e0b) dengan offset 2px di seluruh kontrol interaktif.
  - Monogram & Favicon: Monogram N SVG dan favicon.svg diperbarui ke Solar Amber (#f59e0b).
- Hasil Test: Vitest 40/40 PASSED, Production Build bersih 100% (tsc -b && vite build), 0 em dash, 0 emoji, kontras WCAG AAA/AA.

## 0.8.2 (Native Cloud Providers: MEGA, Google Drive, Telegram, & WebDAV - Tanpa Rclone) - 2026-11-07

- Fitur Baru: Tambah Akun Cloud langsung dari antarmuka web tanpa menyentuh terminal atau konfigurasi Rclone.
- Integrasi MEGA Native: Adapter Python mega.py langsung login via Email dan Password. Sesi dan kredensial tersimpan aman di tabel settings SQLite lokal.
- Integrasi Google Drive Native: Adapter REST API v3 murni (httpx) dengan auto token refresh, streaming multipart upload, dan download media tanpa CLI eksternal.
- Integrasi Telegram Storage: Adapter Telegram Bot API untuk penyimpanan file gratis tanpa batas via bot dan channel Telegram pribadi.
- Integrasi WebDAV / Nextcloud / NAS: Adapter WebDAV standar dengan HTTP Basic Auth untuk menghubungkan Nextcloud, ownCloud, Koofr, Box, Yandex Disk, atau NAS lokal.
- Endpoints Baru: POST /api/v1/providers/connect (validasi kredensial live + registrasi adapter dinamis) dan DELETE /api/v1/providers/{id} (putuskan akun cloud).
- Frontend UI: Tombol "+ Tambah Akun Cloud" dan modal dialog interaktif dengan 4 tab pilihan (MEGA, Google Drive, Telegram, WebDAV / NAS) di tab Provider, tombol Putuskan pada kartu akun cloud, serta badge penyedia file yang adaptif.
- Pengujian: Suite uji baru native providers di tests/test_native_providers.py dan ProvidersPanel.test.tsx. Total pytest backend 164/164 PASSED, vitest frontend 40/40 PASSED.

## 0.8.1 (UI/UX Anti-Slop Redesign) - 2026-11-07

- Perombakan total antarmuka pengguna frontend (apps/web/) berbasis panduan DESIGN.md dan prinsip anti-slop.
- Identitas & Desain: Monogram N node storage rail resmi, favicon SVG, tipografi sistem native 16px/14px/20px/28px, ring fokus terlihat di semua elemen input/tombol.
- Pembersihan Slop: 0 emoji di seluruh kode, 0 karakter em dash di UI copy dan pesan (diganti titik dua, koma, atau tanda kurung; tanggal kosong menjadi "Belum pernah").
- Kontras Warna: Semua teks sekunder sub-14px dinaikkan ke slate-400 (lolos rasio kontras WCAG AA).
- Perilaku & Interaktivitas: Kapasitas tidak diketahui tetap jujur "tidak diketahui" (Rp0, tanpa data palsu), empty states ramah dengan tombol aksi langsung, tombol download dan aksi file ditata rapi dalam menu Aksi (Rename, Pindah, Salin, Hapus).
- Hasil Test: Frontend Vitest 39/39 PASS (100% pada 8 file test), TypeScript & Vite build 100% sukses, Backend Pytest 158/158 PASS (backend tidak tersentuh).

## Phase 9 — 2026-11-06 — Deployment (SELESAI; versi tetap 0.8.0 / phase 8)

Fase TERAKHIR dari jalur yang diarahkan owner ("lanjut sampe
selesai, lewati akun, lokal tes, dan lainnya yg perlu manual dari
aku"). Dokumentasi + script, bukan fitur baru — versi tidak naik,
schema tetap v3, nol dependency baru.

- Dokumen baru: `docs/deployment.md` (cara menjalankan di laptop,
  environment, Tailscale, Cloudflare Pages manual, checklist
  produksi, troubleshooting), `docs/setup-windows.md` (instalasi
  Windows langkah demi langkah), `docs/backup-restore.md`
  (backup, restore, reset password lupa).
- Script Windows baru: `scripts/start-nexcloud.bat` +
  `scripts/start-nexcloud.ps1` — setup pertama kali (venv, pip
  install, npm install, build) + tanya persetujuan sebelum membuat
  `D:\NexCloudStorage` + jalankan backend `:8000` dan frontend
  `vite preview` `:5173`. Belum pernah dijalankan di Windows
  (ditulis di VM Linux).
- Perbaikan `scripts/dev.sh`: memanggil binary vite langsung
  (bukan `npm run dev`) — kill terhadap wrapper npm tidak
  mematikan proses vite anaknya (server tertinggal di :5173).
- `apps/web/vite.config.ts`: bagian `preview` baru (proxy `/api`
  → `127.0.0.1:8000`) sehingga `npm run preview` menyajikan
  hasil build di laptop tanpa dev server — diverifikasi live
  (halaman 200, health via proxy 0.8.0/phase 8).
- Batasan yang dicatat jujur: login dari Cloudflare Pages tidak
  bekerja dengan cookie `SameSite=Lax` (lintas situs) + backend
  HTTP kena mixed content di belakang halaman HTTPS — jalur
  remote access yang disarankan adalah Tailscale + frontend dari
  laptop. Tailscale end-to-end, script Windows, dan deploy Pages
  sungguhan belum dites.
- Test: pytest 158/158, vitest 38/38, build sukses; verifikasi
  live `vite preview` + `scripts/dev.sh` (port bebas, tidak ada
  server tertinggal); grep secrets bersih (hanya password
  test-only di file test). Detail: `docs/implementation-status.md`
  §20.

## 0.8.0 — 2026-11-06 — Phase 8: Authentication & Security Hardening (SELESAI)

- Autentikasi single-user: password Argon2id (hash di tabel
  `settings`, minimal 12 karakter), setup sekali pakai
  (`POST /auth/setup` → 409 setelahnya; tanpa password default
  dan tanpa password di env), sesi token acak (hanya SHA-256 yang
  disimpan di tabel `sessions`, 7 hari default, HttpOnly +
  SameSite=Lax, juga diterima sebagai Bearer), logout menghapus
  sesi, ganti password mencabut SEMUA sesi.
- CSRF double-submit cookie (`nexcloud_csrf` + header
  `X-CSRF-Token`, perbandingan constant-time; GET dan Bearer
  dikecualikan); rate limiting dua lapis in-memory (login: 5
  gagal/IP/15 menit → 429 + Retry-After; umum: 600 req/menit/IP,
  health/version + preflight dikecualikan).
- Semua endpoint data dilindungi sesi (401 tanpa sesi); publik
  hanya health/version/capabilities (deteksi backend),
  `GET /auth/session`, `POST /auth/login|setup`. CORS
  `allow_credentials=True` + origin allowlist + header eksplisit.
  Audit auth di `audit_logs` tanpa secret. BUKAN enkripsi file.
- Frontend: layar login/setup (`LoginPage`), shell mengecek sesi
  dulu, tombol Keluar, 401 global → layar login, ganti password
  di Pengaturan; `credentials: "include"` + header CSRF otomatis
  di semua fetch.
- Dependency baru: `argon2-cffi==23.1.0`. Tanpa perubahan skema
  (tetap v3). Test: pytest 158/158, vitest 38/38, build sukses.
  Verifikasi live: login/logout + 401/403/429 + CSRF + CORS
  preflight via curl (backend :8008, dimatikan + dibersihkan).
  Flake lama `test_scan_lists_tree_and_filters_by_mtime`
  diperbaiki (mtime eksplisit via `os.utime`).

## 0.7.0 — 2026-11-06 — Phase 7: Frontend (SELESAI)

- Frontend lengkap (React 19 + TS + Tailwind v4, tanpa library
  baru — shadcn/ui, TanStack Query, Zustand DIPUTUSKAN tidak
  dipakai, lihat di bawah): Dashboard (status backend + provider
  + ringkasan metadata + banner offline), File manager (browse
  folder + breadcrumb, upload otomatis/manual, download, rename,
  move/copy, delete dengan konfirmasi dua langkah, buat folder,
  pagination), Search (nama file + reindex dengan laporan scan),
  Provider management (detail + availability + health-check +
  reconcile, tanpa form tambah akun), Transfer manager (riwayat +
  filter + retry/cancel dengan error jujur), Settings (aturan
  routing + preview keputusan routing dengan tabel kandidat).
- API client bertipe penuh (`apps/web/src/lib/api.ts`): semua
  endpoint Phase 0–6 + `ApiError` (status HTTP + detail backend);
  util format (`lib/format.ts`): `formatBytes` (null = "tidak
  diketahui"), label + warna status konsisten (offline/missing/
  failed merah, stale kuning, fresh/online hijau — satu sumber
  kebenaran di `statusTone`).
- Indikator offline di semua halaman: provider offline =
  banner + tombol tulis/download dinonaktifkan + metadata
  ditandai stale; stale ≠ tersedia (ditulis eksplisit di UI).
  Backend mati = halaman "Backend offline" (perilaku Phase 0
  dipertahankan). Loading + error state di semua halaman; layout
  responsif (desktop + mobile).
- Keputusan library (dicatat, bukan diam-diam): shadcn/ui,
  TanStack Query, dan Zustand TIDAK ditambahkan — aplikasi
  single-user lokal dengan 6 halaman dan pola fetch +
  useState/useEffect sudah cukup; ketiganya menambah risiko
  peer-dep (npm install di VM ini sudah butuh
  `--legacy-peer-deps`) dan kompleksitas build tanpa manfaat
  yang jelas untuk scope ini. Bila halaman/state tumbuh
  (mis. polling, cache invalidasi), TanStack Query bisa
  diadopsi dan keputusan ini ditinjau ulang.
- Dua bug UI ketemu saat testing (diperbaiki, bukan
  disembunyikan): (1) `reload()` FileBrowser menghapus notice
  sukses sebelum sempat dibaca; (2) `loadDetail()` di
  ProvidersPanel menghapus hasil health-check/reconcile yang
  baru dipasang. Keduanya diperbaiki dengan mengubah urutan
  set state, bukan dengan menutupi.
- Backend: versi 0.6.0 → **0.7.0**, phase 6 → **7** (tanpa
  perubahan endpoint/skema). Test: pytest 136/136, vitest
  30/30, build sukses. Verifikasi live: Vite :5173 menyajikan
  halaman (200) + proxy `/api` ke backend :8000 mengembalikan
  data live (health 0.7.0/phase 7, reindex 2 file, files,
  upload 201, providers, metadata-status, routing decision,
  transfers). Catatan: Vite mengikat `[::1]:5173` di VM ini —
  curl harus ke `localhost`, bukan `127.0.0.1`.

## 0.6.0 — 2026-11-06 — Phase 6: Offline System (SELESAI)

- Availability service (`app/availability.py`, PRD §8): health
  refresh on-demand + periodik (asyncio task, interval
  `NEXCLOUD_HEALTH_CHECK_INTERVAL_SECONDS`, default 300 dtk, 0 =
  mati) + startup pass; status tersimpan (`status`,
  `last_health_check`, `last_seen_online` hanya maju saat ONLINE)
  adalah sumber kebenaran API; perubahan status = satu baris audit
  (transisi, bukan polling); transisi offline → baris OFFLINE +
  STALE; transisi online → rekonsiliasi incremental (scan Phase 3).
  First sighting bukan reconnect (tidak memicu scan di startup).
- Endpoint provider + availability (PRD §12): `GET /providers`,
  `GET /providers/{id}`, `GET /providers/{id}/availability`,
  `POST /providers/{id}/health-check` (reconcile saat reconnect),
  `POST /providers/{id}/reconcile` (503 bila masih offline),
  `GET /system/metadata-status` (agregat freshness/availability).
  `GET /files` / `GET /search` membawa ringkasan `providers`;
  `GET /files/{id}` membawa `provider_status`; health membawa
  status live provider. Capabilities: `offline_system` +
  `transfer_recovery` true.
- Pemulihan transfer terputus: startup menandai transfer
  `pending`/`in_progress` yang tertinggal sebagai `interrupted`
  (tidak pernah `completed`) + audit; download dicatat
  `in_progress` dan difinalisasi saat stream berakhir
  (completed) atau terputus (interrupted, bytes sebenarnya) —
  memperbaiki limitation Phase 4; resume download via HTTP Range.
  Retry (`POST /transfers/{id}/retry`) untuk rename/move/copy/
  delete/create_folder dari `retry_payload` (kolom baru, skema v3,
  migrasi non-destruktif); upload/download → 409 eksplisit (bytes
  tidak disimpan server-side). Cancel (`POST
  /transfers/{id}/cancel`) hanya untuk `pending`/`paused`.
- Skema v2 → v3 (satu kolom `transfers.retry_payload`); versi
  0.6.0, phase 6.
- Test: pytest backend 136/136 lolos (18 test baru Phase 6; suite
  Phase 0–5 tetap hijau, 2× run penuh); vitest frontend 2/2 lolos;
  build sukses; offline → reconnect terverifikasi live via curl
  (offline terdeteksi + stale, tulis → 503, reconcile → online
  dengan updated/missing/new yang benar). Nol dependency baru.
  Satu bug saat pengembangan diperbaiki: startup sempat men-scan
  karena transisi unknown → online dihitung reconnect.

## 0.5.0 — 2026-11-06 — Phase 5: Distributed Routing (SELESAI)

- Routing engine (`app/routing/engine.py`, PRD §5): automatic
  (default) + manual override; penilaian atas capability, health
  live, dan kapasitas `disk_usage()` — tanpa hardcode provider id,
  jadi provider Drive/MEGA (Phase 2) dinilai kode yang sama.
  Skor deterministik `priority * 1000 + free_ratio * 100 - penalti`
  (DEGRADED −100, free < 10% −50); rule default provider menang
  bila eligible, bila tidak → fallback ke scoring. Kapasitas
  unknown = unknown (bukan unlimited): mode otomatis melewati
  provider itu, manual override mengizinkan dengan catatan di
  audit log. Satu file = satu provider, tanpa replikasi otomatis.
  Tiap keputusan (termasuk kegagalan) dicatat di `audit_logs`
  (`routing_decision`, commit segera).
- Aturan routing dapat dikonfigurasi (`settings` +
  `providers.priority`, tanpa migrasi — schema tetap v2): default
  provider, `min_free_bytes` (reserve), prioritas per provider.
- Endpoint: `GET /routing/decision` (preview, tercatat di audit
  dengan `preview: true`), `GET /routing/rules`,
  `POST /routing/rules` (provider tak dikenal → 404, min free
  negatif → 422). `POST /files/upload` tanpa `provider_id` kini
  201 via routing (sebelumnya 422); eksplisit = manual override
  (unknown → 404, offline → 503, tanpa fallback diam-diam).
- Capabilities: `routing` true; `routing` keluar dari
  `not_implemented` (tersisa `auth`).
- Test: pytest backend 118/118 lolos (24 test baru Phase 5, engine
  + API, termasuk adapter palsu multi-provider; suite Phase 0–4
  tetap hijau); vitest frontend 2/2 lolos; build sukses; routing
  + upload tanpa provider terverifikasi live via curl (decision
  otomatis → local-hdd, upload 201, rules tersimpan, unknown
  provider → 404). Nol dependency baru. Satu bug saat pengembangan
  diperbaiki: `_now_iso` tidak diekspor `app.storage` (impor dari
  `app.storage.base`).

## 0.4.0 — 2026-11-06 — Phase 4: File Management, local only (SELESAI)

- Endpoint file HTTP di atas LocalAdapter (PRD §12.2): `GET /files`
  (filter provider/folder/search + pagination + folders dalam
  listing), `GET /files/{id}`, `POST /files/upload` (multipart,
  provider_id wajib, duplikat → 409, checksum ekspektasi opsional),
  `GET /files/{id}/download` (streaming + Range → 206/416),
  `POST /files/folders`, `POST /files/{id}/rename` + `PATCH
  /files/{id}` (alias PRD), `POST /files/{id}/copy` (UUID baru),
  `POST /files/{id}/move` (UUID stabil), `DELETE /files/{id}`
  (konfirmasi wajib, tombstone di indeks).
- Service layer (`app/files_service.py`): tiap operasi = adapter +
  update indeks + baris transfer + baris audit. Verifikasi tujuan
  (size + SHA-256) sebelum sumber dihapus — gagal → rollback
  rename / hapus salinan. Copy/move cross-provider ditolak 400
  (Phase 2). Error mapping eksplisit 404/409/400/503/501/502.
- Riwayat transfer read-only: `GET /transfers` +
  `GET /transfers/{id}` (filter status/tipe).
- Capabilities: `file_management` + `transfers` true; CORS
  diperluas ke GET/POST/PATCH/DELETE (PUT tidak dibuka).
- Test: pytest backend 94/94 lolos (32 test baru Phase 4; suite
  Phase 0–3 tetap hijau); vitest frontend 2/2 lolos; build sukses;
  upload/download Range/rename/copy/move/delete terverifikasi live
  via curl. Schema tetap v2 (tanpa migrasi).
- Dependency baru: `python-multipart==0.0.20` (dibutuhkan FastAPI
  untuk Form/UploadFile). Dua bug saat pengembangan diperbaiki:
  `UploadFile` harus diimpor dari `fastapi` (bukan
  `starlette.datastructures`) di FastAPI 0.162; httpx 0.28
  `Client.delete()` tidak menerima kwarg `json` (test memakai
  `request()`).

## 0.3.0 — 2026-11-06 — Phase 3: Metadata & Indexing (SELESAI)

- Model metadata SQLite lengkap (SQLAlchemy 2.0.44): 8 tabel sesuai
  PRD §7.1 — `providers`, `files`, `folders`, `transfers`, `jobs`,
  `audit_logs`, `settings`, `sessions` — termasuk field
  freshness/availability. `providers.id` = slug registry;
  file identity = UUID NexCloud + provider ID + provider object ID
  + parent + path; nama file bukan identitas unik.
- Migrasi non-destruktif berversi v1 → v2 (DB lama `schema_version=1`
  tetap bisa dibuka, data dipertahankan; `create_all` idempotent).
  Alembic sengaja TIDAK dipakai — alasan didokumentasikan di
  `app/db/migrations.py`.
- Full + incremental scan (`app/indexer.py`) di atas LocalAdapter:
  SHA-256 untuk file baru/berubah (full scan re-hash semua); file
  hilang ditandai Missing (tidak dihapus diam-diam); provider
  offline → cache dipertahankan OFFLINE + STALE; konten tak terbaca
  → UNVERIFIED; tiap scan menulis `audit_logs`.
- Endpoint read-only: `GET /api/v1/search` (nama file, LIKE dengan
  escape, filter provider) + `POST /api/v1/search/reindex`
  (sinkron, per provider atau semua). Bukan operasi file (Phase 4).
- Capabilities: `metadata_indexing` + `search` true; `search` keluar
  dari `not_implemented`.
- Test: pytest backend 62/62 lolos (18 test baru Phase 3; suite
  Phase 0–1 tetap hijau); vitest frontend 2/2 lolos; build sukses;
  search + reindex terverifikasi live via curl (reindex 3 file →
  search menemukan 2).
- Tiga bug saat pengembangan diperbaiki: `AvailabilityStatus`
  tanpa member UNKNOWN; `Field(default_factory=…)` ditolak FastAPI
  untuk body; `registry.get` melempar KeyError (diterjemahkan ke 404).

## 0.2.0 — 2026-11-06 — Phase 1: Storage Abstraction (SELESAI)

- Kontrak `StorageAdapter` (ABC sync) + capability model + provider
  registry; `LocalAdapter` dengan root terkonfigurasi
  (`NEXCLOUD_LOCAL_ROOT`, default `D:/NexCloudStorage`).
- Proteksi path traversal + symlink escape; operasi filesystem
  dibatasi pada root; root tidak pernah dibuat diam-diam (butuh
  persetujuan eksplisit). Upload atomik (temp + rename), download
  streaming 1 MiB, delete menolak folder tidak kosong.
- `RcloneAdapter` sebagai skeleton yang jujur (Phase 2) — tanpa
  Rclone RC, tanpa shell command.
- `GET /system/capabilities` kini menampilkan provider local-hdd
  dengan status live + capability flags. Belum ada endpoint
  `/providers` atau `/files` (Phase 2/4).
- Keputusan owner 6 Nov: storage zones TIDAK dipakai; enkripsi
  DITUNDA (tanpa AES-256-GCM+BLAKE3 maupun Rclone Crypt di fase ini);
  root `D:/NexCloudStorage`.
- Test: pytest backend 44/44 lolos (5 sistem + 39 storage baru);
  vitest frontend 2/2 lolos; build sukses; health + capabilities
  terverifikasi live via curl. Nol dependency baru.
- Bug nyata yang ketemu & diperbaiki saat testing: rename/delete
  symlink sempat mengenai TARGET, bukan link-nya — diperbaiki
  dengan pemisahan `_resolve` vs `_lexical` + test regresi.

## 0.1.0 — 2026-11-06 — Phase 0: Foundation (SELESAI)

- Audit workspace (kosong kecuali dokumen PRD/Handover) + gap analysis.
- Backend scaffold FastAPI 0.162 + SQLite (stdlib): endpoint
  `GET /api/v1/system/health`, `/version`, `/capabilities`; DB
  `data/nexcloud.db` dengan tabel `meta` (`schema_version=1`).
- Frontend scaffold Vite 7 + React 19 + TypeScript + Tailwind v4:
  starter page menampilkan status backend asli (online/offline).
- Test: pytest backend 5/5 lolos; vitest frontend 2/2 lolos;
  `npm run build` sukses; health endpoint terverifikasi live via curl;
  proxy Vite ke backend live terverifikasi.
- Dokumen: `docs/implementation-status.md`, `docs/architecture.md`,
  `docs/security.md`; `.env.example` (api + web); `.gitignore`;
  script startup Linux + Windows; `scripts/dev.sh`.
- Keputusan: stack FastAPI (bukan Go v1.0.0); SQLite stdlib dulu,
  SQLAlchemy/Alembic ditunda ke Phase 3.
