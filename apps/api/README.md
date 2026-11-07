# NexCloud Personal — API

Backend FastAPI + SQLite (SQLAlchemy sejak Phase 3). Phase 8
(auth & security hardening, v0.8.0): seluruh endpoint di bawah
dipakai UI di `apps/web/` — dashboard, file manager, search,
provider, transfer, dan settings routing — dan semua endpoint
data membutuhkan sesi login (401 tanpa sesi). Phase 6: offline
system (local only) — provider offline terdeteksi via health
check (periodik + on-demand + startup), metadata tetap dibaca
dengan penanda stale, tulis ke provider offline ditolak 503,
reconnect menjalankan rekonsiliasi incremental, transfer terputus
dicatat interrupted dan bisa di-retry. Routing Phase 5 tetap
berlaku (upload tanpa `provider_id` dipilihkan providernya oleh
routing engine; eksplisit = manual override).

## Endpoints

| Method | Path | Keterangan |
| GET | `/api/v1/auth/session` | Status sesi + apakah setup password masih diperlukan (publik) |
| POST | `/api/v1/auth/setup` | Setup password pertama kali, sekali pakai (201; sudah ada → 409; <12 karakter → 422) |
| POST | `/api/v1/auth/login` | Login → cookie sesi HttpOnly + cookie CSRF (salah → 401; 5 gagal → 429 lockout) |
| POST | `/api/v1/auth/logout` | Hapus sesi + hapus cookie (butuh sesi + CSRF) |
| POST | `/api/v1/auth/change-password` | Ganti password (butuh password lama; mencabut SEMUA sesi) |
| GET | `/api/v1/system/health` | Liveness + status database asli + status live provider (publik) |
| GET | `/api/v1/system/version` | Versi service, fase, PRD (publik) |
| GET | `/api/v1/system/capabilities` | Kemampuan nyata + provider local-hdd terdaftar (status live + capability flags) (publik) |
| GET | `/api/v1/system/metadata-status` | Agregat freshness + availability metadata (butuh sesi) |
| GET | `/api/v1/search` | Filename search di indeks (+ ringkasan provider) |
| POST | `/api/v1/search/reindex` | Memicu scan provider |
| GET | `/api/v1/files` | Daftar file terindeks (filter provider/folder/search + pagination; + ringkasan provider) |
| GET | `/api/v1/files/{id}` | Metadata satu file (+ provider_status) |
| POST | `/api/v1/files/upload` | Upload multipart (tanpa provider_id = routing otomatis; eksplisit = manual override; duplikat → 409) |
| GET | `/api/v1/routing/decision` | Preview keputusan routing (otomatis / manual override) |
| GET | `/api/v1/routing/rules` | Aturan routing saat ini |
| POST | `/api/v1/routing/rules` | Ubah aturan routing (default provider, min free, prioritas) |
| GET | `/api/v1/files/{id}/download` | Download streaming (+ Range → 206/416; resume via `Range: bytes=N-`) |
| POST | `/api/v1/files/folders` | Buat folder |
| POST | `/api/v1/files/{id}/rename` | Rename (UUID stabil) |
| PATCH | `/api/v1/files/{id}` | Alias rename (PRD §12.2) |
| POST | `/api/v1/files/{id}/copy` | Copy dalam provider (UUID baru) |
| POST | `/api/v1/files/{id}/move` | Move dalam provider (UUID stabil) |
| DELETE | `/api/v1/files/{id}` | Hapus (butuh `?confirm=true`, tombstone di indeks) |
| GET | `/api/v1/transfers` | Riwayat transfer |
| GET | `/api/v1/transfers/{id}` | Satu transfer |
| POST | `/api/v1/transfers/{id}/cancel` | Batalkan transfer pending/paused |
| POST | `/api/v1/transfers/{id}/retry` | Ulangi transfer gagal (rename/move/copy/delete/create_folder; upload/download → 409) |
| GET | `/api/v1/providers` | Daftar provider + status live |
| GET | `/api/v1/providers/{id}` | Satu provider + status live |
| GET | `/api/v1/providers/{id}/availability` | Status tersimpan + hitungan freshness |
| POST | `/api/v1/providers/{id}/health-check` | Refresh health on-demand (+ reconcile saat reconnect) |
| POST | `/api/v1/providers/{id}/reconcile` | Reconnect + rekonsiliasi incremental (503 bila masih offline) |

Belum ada endpoint HTTP: provider connect/disconnect (Phase 2).
Auth (Phase 8): password Argon2id (hash di `settings`,
`auth.password_hash`; minimal 12 karakter; setup sekali pakai —
tanpa password default dan tanpa password di env); sesi token
acak (hanya SHA-256 disimpan, 7 hari default via
`NEXCLOUD_SESSION_DAYS`, cookie HttpOnly + SameSite=Lax, juga
Bearer); CSRF double-submit (`nexcloud_csrf` + header
`X-CSRF-Token`); rate limiting (login 5 gagal/IP/15 menit → 429,
umum 600 req/menit/IP — lihat env `NEXCLOUD_LOGIN_MAX_FAILURES`,
`NEXCLOUD_LOGIN_LOCKOUT_SECONDS`,
`NEXCLOUD_RATE_LIMIT_PER_MINUTE`); cookie `Secure` via
`NEXCLOUD_COOKIE_SECURE=1` bila di belakang HTTPS. Ini BUKAN
enkripsi file — file di disk tetap apa adanya (ditunda,
keputusan owner).
Routing (`app/routing/`): satu file = satu provider, tanpa replikasi
otomatis; kapasitas unknown tidak pernah dianggap unlimited (mode
otomatis melewati provider itu; manual override mengizinkan dengan
catatan di audit log); tiap keputusan routing dicatat di audit_logs.
Copy/move antarprovider ditolak 400 sampai Phase 2. Operasi file
melewati service layer (`app/files_service.py`): adapter + update
indeks + baris transfer + baris audit; tujuan diverifikasi (size +
SHA-256) sebelum sumber dihapus.
Offline (`app/availability.py` + `app/transfer_recovery.py`):
status tersimpan adalah sumber kebenaran API; audit mencatat
transisi status, bukan polling; transfer terputus tidak pernah
ditandai completed; retry membuat baris transfer baru (baris gagal
lama tetap sebagai riwayat).

## LocalAdapter (Phase 1)

Root terkonfigurasi via `NEXCLOUD_LOCAL_ROOT` (default Windows
`D:/NexCloudStorage`). Semua operasi dibatasi pada root; path
traversal dan symlink escape ditolak; root tidak pernah dibuat
diam-diam (butuh `ensure_root(create=True)` atau
`NEXCLOUD_LOCAL_AUTO_CREATE=1` — persetujuan owner). Upload atomik,
download streaming 1 MiB, delete menolak folder tidak kosong.
**Tanpa enkripsi di fase ini** (ditunda — jangan klaim file
terenkripsi). Batasan lengkap: `docs/implementation-status.md` §9
dan `docs/architecture.md` (bagian Phase 1).

## Jalankan (dev, Linux VM)

```bash
python3 -m venv ~/workspace/.venvs/nexcloud
~/workspace/.venvs/nexcloud/bin/pip install -r requirements.txt
./run-dev.sh
# atau: ~/workspace/.venvs/nexcloud/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Cek: `curl http://127.0.0.1:8000/api/v1/system/health`

## Windows (laptop target)

`run-dev.bat` (cmd) atau `run-dev.ps1` (PowerShell). Butuh Python 3.12+
terinstal, lalu `py -m venv .venv`, `.\.venv\Scripts\pip install -r requirements.txt`.

Untuk pemakaian sehari-hari (bukan dev), pakai script start di root
proyek — `scripts\start-nexcloud.bat` atau
`.\scripts\start-nexcloud.ps1` (setup pertama kali + jalankan backend
dan frontend hasil build). Panduan lengkap: `docs/deployment.md`,
`docs/setup-windows.md`, `docs/backup-restore.md`.

## Test

```bash
~/workspace/.venvs/nexcloud/bin/python -m pytest
```

Test memakai database SQLite sementara (tmp_path) — tidak menyentuh
`data/nexcloud.db` maupun data pengguna.

## Konfigurasi

Lihat `.env.example`. Database default: `apps/api/data/nexcloud.db`
(tabel `meta` berisi `schema_version` + model metadata lengkap
8 tabel sejak Phase 3, SQLAlchemy, migrasi manual berversi —
Alembic sengaja tidak dipakai, lihat `app/db/migrations.py`).
