# NexCloud Personal — Security Notes (Phase 0)

Acuan: PRD v1.1.0 §10, Handover Part 12. Dokumen ini mencatat postur
keamanan yang SUDAH berlaku di Phase 0 — bukan yang direncanakan.

## Yang sudah berlaku

- **Bind loopback saja.** Backend default `127.0.0.1:8000`, frontend dev
  `127.0.0.1:5173`. Tidak ada layanan yang terekspos ke LAN/internet.
- **CORS terbatas.** Hanya `http://localhost:5173` dan
  `http://127.0.0.1:5173` (dapat diubah via env `NEXCLOUD_CORS_ORIGINS`),
  `allow_credentials=False`, metode hanya `GET` di Phase 0.
- **Tidak ada secrets.** Tidak ada password, token, OAuth credential, atau
  encryption key di repo, log, atau frontend. `.env.example` hanya berisi
  setting operasional non-secret. `.gitignore` mencakup `.env` dan `*.db`.
- **Tidak ada Rclone RC.** Rclone belum diinstal dan belum dipakai.
  Aturan Handover berlaku ke depan: RC hanya bind localhost, tidak
  diekspos, frontend tidak pernah terhubung langsung.
- **Tidak ada auth — dan tidak ada auth palsu.** Endpoint Phase 0
  (`/system/*`) bersifat informatif dan hanya dapat diakses dari mesin
  yang sama (loopback). Single-user auth (Argon2id, session, CSRF, rate
  limiting) adalah Phase 8 — sebelum itu, JANGAN mengekspos backend ke
  jaringan apa pun (termasuk Tailscale) tanpa auth.
- **Tidak ada arbitrary shell command.** Backend tidak menjalankan perintah
  shell dari input apa pun; tidak ada endpoint yang menerima perintah.

## Yang ditambahkan di Phase 1 (6 Nov 2026)

- **Path traversal protection.** `app/storage/paths.py`: hanya relative
  path yang diterima (absolute, drive `C:`, backslash, NUL ditolak);
  komponen `..` ditolak mentah-mentah; kandidat di-`resolve()` penuh
  dan harus tetap di dalam root. Ter-cover 39 test storage baru.
- **Symlink escape protection.** Symlink di dalam root yang menunjuk
  ke luar root ditolak saat stat/download/list (`SymlinkEscapeError`).
  Symlink yang targetnya di dalam root diizinkan. Rename/delete
  symlink bekerja pada link-nya, bukan target-nya (diuji regresi).
- **Pembatasan root.** Semua operasi filesystem LocalAdapter dibatasi
  pada root terkonfigurasi (`NEXCLOUD_LOCAL_ROOT`, default
  `D:/NexCloudStorage`). Root tidak pernah dibuat diam-diam; tidak ada
  pengindeksan di luar root (tidak pernah menyentuh seluruh drive D:).
  Upload atomik (temp file + rename) — tidak ada file parsial yang
  tertinggal sebagai file final.
- **Tidak ada Rclone RC.** RcloneAdapter masih skeleton; tidak ada
  proses Rclone, tidak ada shell command dari input apa pun.

## Yang ditambahkan di Phase 8 (6 Nov 2026)

- **Autentikasi single-user (Argon2id).** Satu password; hash
  Argon2id (`argon2-cffi`, parameter default OWASP) disimpan di
  tabel `settings` (`auth.password_hash`) — tidak pernah plaintext,
  tidak pernah di-log, tidak pernah dikembalikan endpoint mana pun.
  Password minimal 12 karakter (ditegakkan API + UI). Setup
  sekali pakai (`POST /auth/setup` → 409 setelahnya); tidak ada
  password default, tidak ada password di env, tidak ada endpoint
  reset (reset password yang lupa = prosedur manual Phase 9: hapus
  baris `auth.password_hash` dari DB lokal, lalu setup lagi).
- **Sesi.** Token acak (`secrets.token_urlsafe(32)`, 7 hari
  default, `NEXCLOUD_SESSION_DAYS`); yang disimpan di tabel
  `sessions` hanya SHA-256 dari token — DB yang bocor tidak
  menghasilkan sesi yang bisa dipakai. Token dikirim sebagai
  cookie HttpOnly + SameSite=Lax (`nexcloud_session`), juga
  diterima sebagai `Authorization: Bearer` untuk API client /
  curl. Sesi kedaluwarsa → 401 + baris di-purge; logout menghapus
  sesi; ganti password mencabut SEMUA sesi.
- **CSRF double-submit.** Login menyetel cookie `nexcloud_csrf`
  (bisa dibaca JS); request state-changing dengan auth cookie
  wajib mengirim nilai yang sama di header `X-CSRF-Token`
  (perbandingan `hmac.compare_digest`). GET tidak butuh CSRF;
  Bearer dikecualikan (bukan ambient credential); login/setup
  dikecualikan (belum ada sesi).
- **Rate limiting.** Login: 5 gagal/IP/15 menit → 429 +
  `Retry-After`; sukses mereset hitungan. Umum: 600 req/menit/IP;
  health/version + preflight OPTIONS dikecualikan. In-memory per
  proses (restart mereset hitungan — dapat diterima untuk app
  lokal single-user).
- **Endpoint publik minimal.** Tanpa sesi hanya: `GET
  /system/health`, `/version`, `/capabilities` (deteksi backend —
  versi/fase/fitur saja, tanpa data), `GET /auth/session`,
  `POST /auth/login`, `POST /auth/setup`. Semua endpoint data
  (files, search, transfers, routing, providers,
  `GET /system/metadata-status`) butuh sesi → 401.
- **CORS ketat + credentials.** `allow_credentials=True` (cookie
  auth) dengan origin allowlist eksplisit (tidak pernah `"*"`) dan
  header eksplisit (`Content-Type`, `Authorization`,
  `X-CSRF-Token`). Preflight dari origin asing tidak mendapat
  `access-control-allow-origin`.
- **Cookie `Secure` mati default, hidup di belakang HTTPS.**
  Loopback HTTP adalah transport default; set
  `NEXCLOUD_COOKIE_SECURE=1` bila backend disajikan via HTTPS
  (Phase 9 / Tailscale + TLS).
- **Audit auth.** Login sukses/gagal, logout, setup, ganti
  password tercatat di `audit_logs` tanpa password/hash/token.
  Pesan login gagal generik ("password salah").
- **Audit keamanan Phase 8 (diverifikasi ulang, bukan klaim):**
  path traversal tetap ditolak 400 saat terotentikasi (test);
  Rclone RC tidak pernah aktif — tidak ada proses Rclone, tidak
  ada listener (RC hanya aktif via `rclone rcd`/`--rc`, tidak
  pernah dipakai); grep tanpa secrets di repo/log/frontend;
  CORS hanya origin yang dikenal; bind loopback saja.
- **BUKAN enkripsi file.** Yang di sini adalah hashing password
  + keamanan sesi/transport. File di disk tetap tersimpan apa
  adanya (enkripsi ditunda, keputusan owner 6 Nov 2026) — jangan
  klaim file terenkripsi.

## Yang BELUM ada (jangan diasumsikan ada)

Enkripsi konten (DITUNDA — keputusan owner 6 Nov 2026; jangan
klaim file terenkripsi), credential storage OS (DPAPI — Phase 2
memakai rclone.conf chmod 600), 2FA/passkey (di luar MVP),
daftar sesi aktif di UI (revoke hanya via logout/ganti
password), reset password via endpoint (sengaja tidak ada —
prosedur manual Phase 9). File `data/nexcloud.db` kini berisi
hash password di `settings` + baris sesi — keduanya tidak pernah
keluar lewat API.

## Aturan non-negotiable (berlaku setiap fase)

Jangan pakai layanan berbayar; jangan minta kartu; jangan expose Rclone RC;
jangan taruh credentials di frontend; jangan jalankan arbitrary shell
commands; jangan hapus sumber sebelum verifikasi; jangan anggap unknown
quota sebagai unlimited; jangan replikasi otomatis; jangan anggap file
lokal tersedia saat laptop offline; jangan anggap cache metadata sebagai
backup; jangan klaim operasi sukses sebelum provider mengonfirmasi.
