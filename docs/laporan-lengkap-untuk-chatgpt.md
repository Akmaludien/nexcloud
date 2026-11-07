# NexCloud Personal — Laporan Lengkap (untuk diteruskan ke ChatGPT)

> Dokumen ini dibuat 6 November 2026 oleh Muse (asisten Akmal) sebagai laporan lengkap status proyek NexCloud Personal, untuk diteruskan ke ChatGPT. Semua angka test adalah hasil run nyata yang diverifikasi independen, bukan klaim. Tidak ada kredensial/password di dokumen ini.

## 1. Ringkasan eksekutif

**NexCloud Personal** adalah personal distributed storage aggregator: satu dashboard untuk HDD laptop + beberapa akun Google Drive + MEGA, single-user, biaya **Rp0 mutlak**, tanpa replikasi otomatis (satu file = satu provider). Backend Python FastAPI + SQLite, frontend React + TypeScript (Vite, Tailwind v4), storage engine Rclone, remote access Tailscale.

**Status per 6 Nov 2026, 19:39 WIB: Phase 0 → 1 → 3 → 4 → 5 → 6 → 7 → 8 → 9 SELESAI.** Versi akhir **0.8.0 / phase 8 / schema DB v3**. Test akhir: **158/158 pytest backend, 38/38 vitest frontend, build sukses**. Aplikasi sudah bisa dipakai di laptop (local-only, HDD saja).

**Yang belum selesai: Phase 2 (integrasi Google Drive + MEGA via Rclone)** — menunggu pemilik menyiapkan akun disposable (2 akun Google + 1 akun MEGA) dan memberi acc untuk menghubungkan akun + implementasi. RcloneAdapter masih skeleton jujur (NotImplemented, tanpa Rclone RC/shell). Semua tes di laptop pemilik (script Windows, Tailscale end-to-end, performa Argon2 di laptop target) juga belum dilakukan.

## 2. Latar belakang

- Proyek dirancang dalam percakapan ChatGPT 11 prompt ("Rekomendasi Cloud Gratis", share link `chatgpt.com/share/6aeda6c8-89f4-83ec-a790-ca66175e382b`). Isi lengkap percakapan itu diambil via browser dan direkonstruksi menjadi PRD + Handover Brief (lihat §11).
- Dua celah dari sumber yang dicatat jujur: (1) file .md yang diminta di Prompt 11 TIDAK PERNAH dibuat ChatGPT (alat pembuat file-nya tidak tersedia — tidak ada yang hilang kecuali pembungkus file); (2) Prompt 8 tidak terbaca penuh (virtualisasi halaman), tapi kesimpulannya terkode di PRD v1.1.0 §2.2, §2.3, §8.
- Oracle Cloud dicoret: pendaftaran ditolak bank pemilik. Jangan usulkan jalur yang butuh kartu.
- Angka gratis per ChatGPT (6 Nov 2026, verifikasi ulang sebelum implementasi): Google Drive 15 GB/akun, MEGA 20 GB, Backblaze B2 10 GB gratis lalu US$6,95/TB/bln, Cloudflare R2 10 GB gratis, Cloudflare Workers 100.000 req/hari.
- Pemilik: Akmaludien Ramadhan, fresh graduate STMKG D-IV Instrumentasi-MKG. Laptop target: Asus X441BA (AMD A9-9425 dual-core ~3,1 GHz, 8 GB RAM, HDD 1 TB, Windows). Zona waktu WIB.

## 3. Keputusan final (sudah diputus pemilik, jangan dibuka ulang tanpa diminta)

1. **Backend: Python FastAPI** (bukan Go dari PRD v1.0.0). PRD v1.1.0 adalah spesifikasi yang berlaku; v1.0.0 hanya arsip.
2. **Storage Zones (Safe Deposit Box / Frequent / Quick View dari v1.0.0) TIDAK dipakai.** Arsitektur v1.1.0 murni; routing hybrid (automatic default + manual override).
3. **Enkripsi DITUNDA.** Tidak ada AES-256-GCM+BLAKE3 maupun Rclone Crypt. Jangan pernah klaim file terenkripsi oleh NexCloud. Rclone Crypt dievaluasi sebagai fitur opsional nanti.
4. **Local Storage Root: `D:\NexCloudStorage`** (via env `NEXCLOUD_LOCAL_ROOT`). Backend tidak pernah membuat root diam-diam dan tidak pernah mengakses/mengindeks seluruh drive D:.
5. **Arsitektur: modular monolith, distributed** (satu file = satu provider, tanpa replikasi otomatis). Laptop HDD = first-class provider, on-demand. Offline = metadata cache + provider monitoring.
6. **Provider MVP:** Local HDD, Google Drive (multi-akun), MEGA. Telegram opsional/nanti, di luar MVP.
7. **Biaya Rp0 mutlak.** Tidak ada layanan berbayar, kartu, atau trial yang bisa menagih otomatis. Unknown quota = unknown, jangan pernah dianggap unlimited.
8. **Backend mati = cloud mati.** Backend jalan di laptop; kalau laptop mati, frontend tetap bisa dibuka tapi operasi file tidak bisa (batasan PRD yang diakui, bukan bug).
9. **Domain publik proyek tidak memakai nama pemilik** (aturan keras). Alias default Vercel menyertakan nama — jangan dipakai.
10. **Sebelum eksekusi build/produksi: paparkan rencana dulu, tunggu acc/gas eksplisit pemilik.** Namun pada 6 Nov 18:09 WIB pemilik memberi arahan baru: "lanjut sampe selesai, lewati akun, lokal tes, dan lainnya yg perlu manual dari aku" — atas arahan itu Phase 3→9 dikerjakan berurutan tanpa acc per fase, dengan akun dan tes manual dilewati.

## 4. Arsitektur & stack

- **Backend:** FastAPI 0.162.0, SQLite (stdlib di Phase 0 → SQLAlchemy 2.0.44 sejak Phase 3; Alembic TIDAK dipakai — migrasi berversi eksplisit per fase, didokumentasikan alasannya), uvicorn, python-multipart 0.0.20 (sejak Phase 4), argon2-cffi 23.1.0 (sejak Phase 8). Bind loopback saja.
- **Frontend:** Vite + React 19 + TypeScript + Tailwind v4. shadcn/ui, TanStack Query, Zustand TIDAK dipakai (fetch + useState/useEffect cukup untuk aplikasi single-user lokal — didokumentasikan).
- **Storage engine:** Rclone v1.75.2 (terverifikasi, lihat §6). LocalAdapter penuh; RcloneAdapter skeleton.
- **Remote access:** Tailscale (privat). Frontend statis opsional Cloudflare Pages Free — backend tetap di laptop.
- **Struktur repo:** `apps/api/` (backend), `apps/web/` (frontend), `docs/` (PRD, Handover, implementation-status, architecture, security, deployment, setup-windows, backup-restore, provider-setup, testing, rclone-verification), `scripts/` (dev.sh, start-nexcloud.bat/.ps1).
- **Menjalankan dev:** `./scripts/dev.sh` dari root proyek (backend :8000 + frontend :5173). Di laptop Windows: `scripts\start-nexcloud.bat`.

## 5. Status per fase (semua terverifikasi independen)

### Phase 0 — Foundation — SELESAI (6 Nov 2026)
Scaffold backend FastAPI + SQLite (stdlib, tabel `meta` schema_version=1) + frontend Vite/React/TS/Tailwind. Health endpoint live. **5 test pytest + 2 test vitest lolos, build OK.** Keputusan: SQLite stdlib dulu, SQLAlchemy/Alembic ditunda ke Phase 3.

### Phase 1 — Storage Abstraction — SELESAI (6 Nov 2026)
Kontrak `StorageAdapter` (ABC), capability flags (LocalAdapter semua True; `max_file_size_bytes=None` = limit unknown, bukan unlimited), provider registry (local HDD saja), path safety (relative path saja; absolute/drive/backslash/NUL/`..` ditolak; symlink escape keluar root ditolak), LocalAdapter (upload atomik, download streaming 1 MiB, scan dengan `since`), RcloneAdapter skeleton jujur. **44 test pytest lolos (5 sistem + 39 storage).** Bug nyata ditemukan & diperbaiki: rename/delete awalnya mengenai target symlink, bukan link-nya. Nol dependency baru. Versi 0.2.0.

### Phase 2 — Cloud Providers (Google Drive + MEGA) — BELUM DIMULAI
Menunggu: (a) pemilik menyiapkan akun disposable, (b) acc menghubungkan akun (prosedur `docs/provider-setup.md` §8), (c) acc implementasi integrasi. **Persiapan dokumentasi SELESAI** (lihat §7). Keputusan yang masih terbuka: Drive client_id — pakai shared client_id rclone (sedang dihentikan selama 2026) atau buat Google Cloud OAuth client sendiri sebelum koneksi pertama.

### Phase 3 — Metadata & Indexing — SELESAI (6 Nov 2026)
Dikerjakan SEBELUM Phase 2 (tidak butuh akun cloud). 8 tabel metadata (providers, files, folders, transfers, jobs, audit_logs, settings, sessions) + field freshness/availability. Migrasi non-destruktif v1→v2 (Alembic TIDAK dipakai). File identity = UUID NexCloud + Provider ID + Provider object ID + Parent + path + metadata; nama file BUKAN identitas (3 file `report.pdf` = 3 objek berbeda, dibuktikan test). Full + incremental scan (SHA-256 streaming), freshness Fresh/Stale/Unknown, availability Available/Offline/Unverified/Missing/Pending transfer, filename search + `GET /search` & `POST /search/reindex`. **62 test pytest lolos.** Live: health 0.3.0/phase 3/schema v2. Dependency baru: SQLAlchemy 2.0.44.

### Phase 4 — File Management (LOCAL ONLY) — SELESAI (6 Nov 2026)
Endpoint file lengkap: `GET /files` (filter + pagination), upload multipart 201, download streaming + Range 206/416, rename (UUID stabil), move/copy dalam provider + verifikasi tujuan (size + SHA-256) SEBELUM sumber dihapus, delete butuh konfirmasi + tombstone, buat folder, `GET /transfers`. Duplikat → 409, cross-provider → 400. **94 test pytest lolos.** Live: upload/list/Range/rename/copy/move-400/delete terverifikasi via curl. Dependency baru: python-multipart 0.0.20. Versi 0.4.0, schema tetap v2.

### Phase 5 — Distributed Routing — SELESAI (6 Nov 2026)
Routing engine hybrid: otomatis (skor `priority*1000 + free_ratio*100 − penalti`; DEGRADED −100, free <10% −50; seri → provider id terkecil; rule default provider menang bila eligible) + manual override yang divalidasi penuh (unknown 404 / offline 503 / disabled 400 / read-only 501). Kapasitas unknown = unknown (otomatis melewati; manual mengizinkan dengan catatan audit). Satu file = satu provider, tanpa replikasi. Tiap keputusan (termasuk kegagalan) tercatat di audit_logs. Endpoint `GET /routing/decision` + `GET/POST /routing/rules`; upload tanpa provider_id kini 201 via routing. **118 test pytest lolos.** Live: decision automatic → local-hdd skor 91,3; upload tanpa provider → 201. Nol dependency baru. Versi 0.5.0.

### Phase 6 — Offline System — SELESAI (6 Nov 2026)
Deteksi ketersediaan (health refresh on-demand + periodik 300 dtk, `last_seen_online`, transisi status di audit log), metadata cache offline (`GET /files` & `/search` tetap bisa dibaca dengan penanda stale; tulis ke provider offline ditolak 503), rekoneksi + rekonsiliasi incremental otomatis, pemulihan transfer (startup menandai pending/in_progress jadi interrupted; retry/cancel; download finalize + resume via Range). Migrasi non-destruktif v2→v3 (kolom `transfers.retry_payload`). Endpoint baru: `GET /providers`, availability, health-check, reconcile, `GET /system/metadata-status`. **136 test pytest lolos.** Live: offline/online terverifikasi (root dihapus → offline + stale; root kembali → reconcile updated 1/missing 1/new 1). Nol dependency baru. Versi 0.6.0, schema v3.

### Phase 7 — Frontend — SELESAI (6 Nov 2026)
Dashboard (status backend/provider + ringkasan metadata + banner offline), file manager (browse, upload via routing/manual, download, rename, move/copy, delete dua langkah, buat folder), search + reindex, provider management (health-check + reconcile), transfer manager (retry/cancel), settings routing rules + preview keputusan. Semua dari API live, tanpa data palsu. **136 test backend + 30 test frontend lolos**, build OK (JS 271,64 kB / gzip 81,15 kB). Live: halaman 200 + health via proxy Vite 0.7.0/phase 7. Catatan: Vite mengikat `[::1]:5173` (curl pakai localhost); pkill dengan pola yang cocok dengan shell sendiri sempat membunuh shell — matikan server dengan PID eksplisit.

### Phase 8 — Authentication & Security Hardening — SELESAI (6 Nov 2026)
Auth single-user Argon2id (hash di settings, min 12 karakter, setup sekali pakai 201/kedua 409, tanpa password default), sesi (token acak, hanya SHA-256 disimpan, 7 hari, cookie HttpOnly + SameSite=Lax, Bearer juga diterima, logout + ganti password mencabut semua sesi), CSRF double-submit, rate limit (login 5 gagal/IP/15 mnt → 429, umum 600/mnt), semua endpoint data dilindungi (tanpa sesi → 401; publik hanya health/version/capabilities + login/setup), UI login/setup + ganti password. Audit keamanan: path traversal tetap ditolak, Rclone RC tidak aktif, grep secrets bersih, bind loopback saja. **158 test backend + 38 test frontend lolos.** Live: 401 tanpa sesi, login benar 200, logout + CSRF 200 lalu 401. Catatan: logout butuh header `X-CSRF-Token` — tanpa itu 403 (perilaku benar, bukan bug). Dependency baru: argon2-cffi 23.1.0. Versi 0.8.0, schema tetap v3.

### Phase 9 — Deployment — SELESAI (6 Nov 2026, fase terakhir jalur ini)
Dokumen baru: `docs/deployment.md` (panduan lengkap + troubleshooting 12 gejala), `docs/setup-windows.md` (instalasi Windows langkah demi langkah), `docs/backup-restore.md` (backup SQLite + file, restore, reset password lupa). Script Windows baru `scripts/start-nexcloud.bat/.ps1` (setup pertama kali + tanya persetujuan sebelum membuat `D:\NexCloudStorage` + jalankan backend :8000 dan frontend preview :5173). Dua perbaikan kecil: `vite.config.ts` bagian `preview` (proxy /api → 127.0.0.1:8000) dan `scripts/dev.sh` memanggil binary vite langsung (bug: kill wrapper npm tidak mematikan proses vite anak — server tertinggal di :5173; sudah diperbaiki + diverifikasi). **158 test backend + 38 test frontend lolos, build OK, tidak ada server tertinggal, grep secrets bersih.** Nol dependency baru. Versi tetap 0.8.0/phase 8/schema v3.

## 6. Rclone — terverifikasi (6 Nov 2026, laporan di-ACC pemilik untuk lingkungan dev)

- Rclone **v1.75.2** di `/usr/bin/rclone` (Ubuntu 24.04, amd64, Go 1.26.9, static), diinstal dari script resmi rclone.org (diperiksa dulu sebelum dijalankan).
- Backend `drive` dan `mega` ada di binary. Peringatan: shared client_id rclone sedang dihentikan selama 2026 — pembuatan OAuth client sendiri sangat disarankan (keputusan tertunda sampai koneksi pertama).
- Config belum ada (`rclone listremotes` kosong — tidak ada akun terhubung). Rclone RC TIDAK aktif (tidak ada proses/listener port 5572). Aturan: RC localhost-only bila pernah dipakai, jangan pernah publik.
- Laporan lengkap: `docs/rclone-verification.md`.

## 7. Phase 2 prep — dokumentasi (SELESAI 6 Nov 2026)

- `docs/provider-setup.md`: penamaan remote `gdrive_personal`, `gdrive_academic`, `gdrive_archive`, `mega_primary`; OAuth flow Drive (interaktif + headless) + auth MEGA; kredensial aman (`rclone.conf` chmod 600, password Rclone obscured BUKAN terenkripsi, tanpa kredensial di Git/log/frontend); aturan RC; checklist §8 untuk menghubungkan akun (hanya dijalankan setelah acc).
- `docs/testing.md`: test plan Phase 2 (AUTH-01–06, HC-01–04, LIST-01–05, UP-01–06, DL-01–05, RN-01–04, CP-01–05, MV-01–05, DEL-01–05, ERR-01–08); semua tes di akun disposable + folder `NexCloud-Test`; tanpa tes destruktif pada data nyata.
- `rclone.conf` ditambahkan ke root `.gitignore`.

## 8. Akun disposable — status

- **Google (2 akun):** TIDAK bisa dibuat asisten — pembuatan akun Google butuh verifikasi nomor HP + CAPTCHA; Google aktif memblokir signup otomatis. Pemilik harus membuat sendiri di HP (~2 menit per akun, tanpa kartu): buka halaman signup akun Google, verifikasi via SMS. Satu akun = `gdrive_personal`, satu lagi = `gdrive_academic`. Belum terkonfirmasi dibuat.
- **MEGA (1 akun):** percobaan asisten membuat akun disposable **GAGAL 6 Nov 2026** — situs MEGA tidak bisa diakses dari lingkungan VM/browser (connection reset, dikonfirmasi dari VM juga, setelah reload + tunggu 60 detik). Email sementara sempat didapat (Guerrilla Mail) tapi tidak terpakai — tidak ada akun yang dibuat, tidak ada password yang dibuat. Pemilik harus membuat sendiri dari HP/laptop (buka situs MEGA, daftar + klik verifikasi).
- Saat akun siap, pemilik cukup bilang "akun udah siap" (JANGAN kirim password/token di chat). Langkah berikutnya: hubungkan via `rclone config` sesuai checklist provider-setup §8, lalu implementasi Phase 2.

## 9. Temuan penting dari Phase 9 (untuk diperhatikan)

**Login dari Cloudflare Pages TIDAK akan bekerja:** cookie `SameSite=Lax` lintas situs selalu 401, dan backend HTTP kena mixed content di belakang halaman HTTPS. Jalur remote access yang disarankan: **Tailscale + frontend dari laptop (same-origin via proxy)**. Deploy Cloudflare Pages sungguhan belum dilakukan (hanya panduan); bila nanti mau dipakai, login dari Pages butuh mode Bearer di frontend — pekerjaan masa depan.

## 10. Cara menjalankan (laptop Windows pemilik)

Ikuti `docs/setup-windows.md`: instal Python 3.12+ + Node.js 24 LTS → salin proyek (arsip ZIP tanpa `node_modules`/`__pycache__`/`*.db`, ~1,4 MB) → jalankan `scripts\start-nexcloud.bat` (script bertanya persetujuan sebelum membuat `D:\NexCloudStorage`) → setup password via `POST /auth/setup` (sekali pakai) → verifikasi (health + login + upload satu file test). Lalu checklist produksi di `docs/deployment.md` §7. Dev di VM: `./scripts/dev.sh` (backend :8000 + frontend :5173).

## 11. Dokumen & file kunci

- `docs/PRD-v1.1.0.md` — PRD berlaku (arsitektur v1.1.0)
- `docs/PRD-v1.0.0.md` — PRD awal, arsip (stack Go + storage zones)
- `docs/HANDOFF-MASTER-BRIEF.md` — Master Handoff & Implementation Brief v1.0 (arsitektur v1.1.0, 20 bagian)
- `docs/implementation-status.md` — status implementasi per fase + bukti test asli (§0–21)
- `docs/architecture.md`, `docs/security.md`, `docs/deployment.md`, `docs/setup-windows.md`, `docs/backup-restore.md`, `docs/provider-setup.md`, `docs/testing.md`, `docs/rclone-verification.md`, `CHANGELOG.md`
- Kode: `apps/api/` (FastAPI; `app/storage/` adapter, `app/db/` model+migrasi, `app/indexer.py`, `app/files_service.py`, `app/routing/`, `app/availability.py`, `app/transfer_recovery.py`, `app/auth.py`, `app/rate_limit.py`, `app/api/routes/`), `apps/web/` (React; `src/components/` Dashboard, FileBrowser, SearchPanel, ProvidersPanel, TransfersPanel, SettingsPanel, LoginPage)

## 12. Limitasi yang diketahui (dicatat jujur)

- Belum ada provider cloud (Phase 2); copy/move antarprovider ditolak 400; RcloneAdapter skeleton.
- File tidak terenkripsi (keputusan pemilik — ditunda).
- Frontend tidak dites di browser sungguhan (hanya vitest + build + curl proxy ke backend live).
- Script Windows (`.bat`/`.ps1`) belum pernah dijalankan (VM Linux). Tailscale end-to-end belum dites. Performa Argon2 di laptop target (A9-9425) belum diukur. Tidak ada service/daemon resmi — jalan di latar belakang hanya lewat jendela terminal yang tetap terbuka (atau Task Scheduler, belum dites).
- Search hanya nama file (LIKE, case-insensitive ASCII), bukan isi/semantik. Tidak ada file watcher real-time (perubahan disk ketahuan saat health check/scan/reconcile berikutnya, monitor default 300 dtk). Tidak ada resume upload per-byte (restart = upload ulang, aman karena atomik + checksum). Tidak ada restore file terhapus (tombstone hanya penanda audit). Tidak ada 2FA/passkey (di luar MVP). Reset password lupa: hapus baris `auth.password_hash` + semua baris `sessions` dari DB lokal, lalu setup lagi (prosedur di `docs/backup-restore.md`).
- Upload stream tidak tahu ukuran sebelum dibaca — keputusan routing saat upload hanya memeriksa free space.

## 13. Yang bisa ditanyakan ke ChatGPT selanjutnya

- Review arsitektur/kode dan keamanan implementasi Phase 0–9 (berdasarkan dokumen di §11 + kode di `apps/`).
- Rencana implementasi Phase 2 (Drive multi-akun + MEGA via Rclone) setelah akun disposable siap, mengikuti `docs/provider-setup.md` + `docs/testing.md`.
- Solusi untuk akses remote: Tailscale vs Cloudflare Pages (dengan batasan cookie SameSite di §9) — atau mode Bearer untuk login lintas situs.
- Ide pengembangan lanjutan (mis. enkripsi Rclone Crypt sebagai fitur opsional, file watcher, chunked upload, Trash UI/restore).
