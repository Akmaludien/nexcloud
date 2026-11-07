# Deployment — NexCloud Personal

- **Tanggal:** 6 November 2026
- **Status:** Panduan Phase 9. Versi aplikasi: **0.8.0 / phase 8**
  (schema v3). Phase 9 tidak mengubah versi — ini fase dokumentasi
  + script, bukan fitur baru.
- **Dokumen terkait:** `docs/setup-windows.md` (instalasi Windows
  langkah demi langkah), `docs/backup-restore.md` (backup, restore,
  reset password), `docs/security.md` (postur keamanan),
  `docs/provider-setup.md` (Phase 2, bila akun cloud sudah siap).

## 1. Arsitektur deployment (MVP)

```
HP / laptop lain --(Tailscale, privat)--> Laptop owner (Windows)
                                             ├─ Backend FastAPI :8000
                                             │   (uvicorn, SQLite data/nexcloud.db)
                                             ├─ Frontend hasil build :5173
                                             │   (vite preview, proxy /api -> :8000)
                                             └─ D:\NexCloudStorage (provider local-hdd)
                                                          |
                                              (Phase 2, nanti) Rclone -> Drive / MEGA
```

Aturan yang mengikat (PRD v1.1.0 §9, Handover Part 12.5):

- Backend **hanya** bind loopback (`127.0.0.1`) atau IP Tailscale
  laptop. **Jangan pernah** bind `0.0.0.0` dan **jangan pernah**
  membuka port di router — akses dari luar hanya lewat Tailscale.
- Autentikasi NexCloud tetap wajib meski di dalam Tailscale.
- **Laptop mati = NexCloud tidak bisa diakses.** Ini batasan PRD,
  bukan bug. Frontend yang di-host di tempat lain tetap bisa dibuka,
  tapi operasi file butuh backend yang hidup.
- Biaya wajib: Rp0. Tidak ada VPS, domain berbayar, atau layanan
  yang bisa menagih otomatis.

## 2. Cara menjalankan di laptop

### 2.1 Start harian (cara yang disarankan)

```cmd
scripts\start-nexcloud.bat
```

atau PowerShell:

```powershell
.\scripts\start-nexcloud.ps1
```

Script ini mengurus setup pertama kali (venv, `pip install`,
`npm install`, `npm run build`) bila belum ada, menanyakan
persetujuan sebelum membuat `D:\NexCloudStorage`, lalu menjalankan
backend + frontend di dua jendela terpisah. Tutup kedua jendela
untuk berhenti. Detail lengkap: `docs/setup-windows.md` §5.

### 2.2 Start manual (bila script tidak jalan)

Backend (jendela terminal 1, dari folder `apps\api`):

```cmd
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

Frontend (jendela terminal 2, dari folder `apps\web`):

```cmd
node node_modules\vite\bin\vite.js preview --port 5173 --strictPort
```

`vite preview` menyajikan hasil build (`dist/`) dan mem-proxy
`/api` ke backend `:8000` — ditambahkan di Phase 9
(`apps/web/vite.config.ts`, bagian `preview`). Untuk development,
pakai `npm run dev` seperti biasa (lihat `apps/web/README.md`).

### 2.3 Lingkungan (environment)

Salin `apps\api\.env.example` menjadi `apps\api\.env` bila ingin
mengubah default. Variabel yang relevan untuk deployment:

| Variabel | Default | Keterangan |
|---|---|---|
| `NEXCLOUD_HOST` / `NEXCLOUD_PORT` | `127.0.0.1` / `8000` | Bind backend. Isi IP Tailscale untuk akses HP; jangan `0.0.0.0` |
| `NEXCLOUD_LOCAL_ROOT` | `D:/NexCloudStorage` | Folder penyimpanan lokal |
| `NEXCLOUD_DB_PATH` | `apps/api/data/nexcloud.db` | File database SQLite |
| `NEXCLOUD_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Tambahkan origin Tailscale (`http://<IP-Tailscale>:5173`) bila dipakai |
| `NEXCLOUD_SESSION_DAYS` | `7` | Masa berlaku sesi login |
| `NEXCLOUD_COOKIE_SECURE` | `0` | Set `1` bila backend di belakang HTTPS |
| `NEXCLOUD_HEALTH_CHECK_INTERVAL_SECONDS` | `300` | Monitor kesehatan provider (0 = mati) |

**Jangan pernah menulis password di `.env`.** Password hanya lewat
layar setup / `POST /auth/setup` (lihat `docs/setup-windows.md` §6).

### 2.4 Verifikasi setelah start

1. `http://127.0.0.1:8000/api/v1/system/health` →
   `{"status":"ok","version":"0.8.0","phase":8, ...}`.
2. Buka http://127.0.0.1:5173 → login → dashboard menampilkan status
   backend + provider + ringkasan metadata.
3. Upload satu file test → muncul di daftar **dan** di
   `D:\NexCloudStorage`.

## 3. Menjalankan di latar belakang (opsional)

MVP tidak menyediakan service/daemon resmi. Dua opsi yang masuk
akal untuk pemakaian sehari-hari:

- **Tetap pakai script start** (dua jendela terminal terbuka) —
  cara paling sederhana dan transparan; log terlihat langsung.
- **Jadwalkan saat login Windows** (Task Scheduler → jalankan
  `scripts\start-nexcloud.bat` saat logon) — belum dites dari sini;
  bila dipakai, pastikan jendela terminal tetap terlihat agar log
  dan error tidak hilang diam-diam.

Jangan menjalankan dua instance backend sekaligus — database
SQLite akan terkunci (`database is locked`) dan instance kedua
gagal start. Periksa dengan `netstat -ano | findstr :8000` sebelum
menyalakan ulang (lihat §8).

## 4. Backup & restore (ringkas)

Detail lengkap: `docs/backup-restore.md`.

- **Yang di-backup:** file database `apps\api\data\nexcloud.db`
  (metadata + hash password + sesi) **dan** isi
  `D:\NexCloudStorage` (file aslinya). Keduanya harus dibackup —
  database saja tanpa file = metadata tanpa isi; file saja tanpa
  database = isi tanpa identitas/routing/audit.
- **Cara aman:** hentikan backend dulu, lalu salin file database.
  Backup saat backend berjalan hanya lewat `sqlite3 .backup`
  (lihat `docs/backup-restore.md` §2).
- **Restore:** hentikan backend, ganti file database dengan salinan
  backup, jalankan backend lagi, reindex bila perlu.
- **Password lupa:** hapus baris `auth.password_hash` (+ semua
  baris `sessions`) dari database lokal, lalu setup lagi — prosedur
  lengkap di `docs/backup-restore.md` §4.
- **`rclone.conf`** (Phase 2 nanti) dibackup terpisah, permission
  ketat, tidak pernah masuk Git.

## 5. Akses dari HP via Tailscale

### 5.1 Prinsip

Tailscale membuat jaringan privat antara laptop dan HP — tanpa
membuka port ke internet publik. Backend tetap berjalan di laptop;
HP hanya bisa mengaksesnya selama laptop hidup dan Tailscale
terhubung.

### 5.2 Langkah

1. Instal Tailscale di laptop (https://tailscale.com/download →
   Windows) dan di HP (Play Store / App Store). Login dengan akun
   yang sama di kedua perangkat.
2. Di laptop, jalankan `tailscale up` (bila belum terhubung) dan
   catat IP Tailscale laptop:
   `tailscale ip -4` → mis. `100.64.1.23`.
3. Di script start (`scripts\start-nexcloud.bat` / `.ps1`), isi
   `TAILSCALE_IP` / `$TailscaleIp` dengan IP tersebut, lalu jalankan
   script. Script akan:
   - bind backend ke IP Tailscale (`NEXCLOUD_HOST`),
   - menyajikan frontend di IP yang sama (`--host`),
   - menambahkan `http://<IP-Tailscale>:5173` ke
     `NEXCLOUD_CORS_ORIGINS`.
4. Di HP (yang sudah login Tailscale), buka
   `http://100.64.1.23:5173` di browser. Login seperti biasa.
5. Bila Windows Firewall bertanya saat backend/frontend pertama
   kali bind ke IP Tailscale, izinkan **hanya untuk jaringan
   Privat** — jangan centang Publik.

### 5.3 Batasan (jujur)

- Laptop sleep/shutdown → HP tidak bisa mengakses apa pun
  (backend mati). Ini batasan PRD.
- Akses HP memakai HTTP di dalam jaringan Tailscale (terenkripsi
  oleh WireGuard Tailscale itu sendiri); cookie `Secure` tetap mati
  (`NEXCLOUD_COOKIE_SECURE=0`) karena transportnya HTTP lokal.
  Bila backend disajikan via HTTPS (mis. Tailscale Serve — belum
  dites dari sini), set `NEXCLOUD_COOKIE_SECURE=1`.
- Panduan ini **belum dites end-to-end dari sini** (VM tidak
  terhubung ke akun Tailscale owner). Langkah 1–4 adalah prosedur
  standar Tailscale; verifikasi di perangkat owner saat setup.

## 6. Cloudflare Pages (frontend statis, opsional)

Frontend adalah hasil build statis (`apps/web/dist/`) dan **bisa**
di-host di Cloudflare Pages Free — tetapi **hanya panduan manual**
yang diberikan di sini. **Tidak ada deploy yang dilakukan di
Phase 9** (tidak ada kredensial yang dipakai, tidak ada koneksi
yang dibuat).

### 6.1 Langkah manual

1. Di laptop, build dengan alamat backend yang akan dipakai
   (alamat ini **dibakar saat build** — ganti alamat = build ulang):
   ```cmd
   cd apps\web
   set VITE_API_BASE_URL=https://<alamat-backend>
   npm run build
   ```
   (PowerShell: `$env:VITE_API_BASE_URL="https://<alamat-backend>"; npm run build`.)
2. Deploy salah satu cara:
   - **Dashboard Cloudflare:** Pages → Create → Upload assets →
     seret folder `dist/`.
   - **Wrangler CLI:** `npx wrangler pages deploy dist --project-name <nama-proyek>`
     (butuh login Cloudflare — login owner tersimpan di Secure Vault;
     jalankan sendiri, jangan tempel token ke chat).
3. Buka URL Pages yang diberikan Cloudflare.

### 6.2 Batasan PENTING — baca sebelum memakai Pages

1. **Login dari Pages tidak akan bekerja dengan implementasi saat
   ini.** Autentikasi NexCloud memakai cookie sesi
   (`SameSite=Lax`). Cookie itu tidak dikirim browser pada
   fetch lintas situs (dari `*.pages.dev` ke backend di alamat
   lain), sehingga login dari Pages akan selalu gagal (401).
   Token Bearer didukung API, tetapi frontend saat ini memakai
   cookie — memakai Pages butuh mode Bearer di frontend (pekerjaan
   masa depan, bukan Phase 9).
2. **Mixed content.** Pages disajikan via HTTPS; backend di
   Tailscale IP adalah HTTP biasa — browser memblokir fetch
   HTTP dari halaman HTTPS. Backend harus disajikan via HTTPS
   (mis. Tailscale Serve — belum dites dari sini) agar bisa
   dipanggil dari Pages.
3. **Backend tetap di laptop.** Pages hanya menyajikan file
   statis; tidak menjalankan Rclone, tidak menyimpan SQLite.
   Laptop mati → Pages bisa dibuka, tapi semua operasi file gagal
   (dashboard menampilkan "Backend offline" — by design).

**Rekomendasi:** untuk akses jarak jauh, pakai Tailscale +
frontend yang disajikan dari laptop (§5) — jalur itu bekerja
dengan autentikasi yang ada sekarang, tanpa perubahan kode.
Pages hanya berguna sebagai cermin statis bila batasan di atas
sudah dipahami dan diterima.

## 7. Checklist produksi (sebelum dipakai sehari-hari)

- [ ] Python 3.12+ dan Node.js 24 terinstal di laptop.
- [ ] Proyek tersalin ke lokasi tetap; `.env` (bila ada) dan
      `*.db` tidak ikut ter-commit ke repo mana pun.
- [ ] `D:\NexCloudStorage` sudah dibuat (dengan persetujuan owner).
- [ ] Password sudah diatur lewat layar setup (≥12 karakter, kuat,
      hanya owner yang tahu).
- [ ] Login berhasil; dashboard menampilkan provider `local-hdd`
      `online`.
- [ ] Upload satu file test berhasil dan file terlihat di
      `D:\NexCloudStorage` lewat File Explorer.
- [ ] Backup pertama database sudah dibuat (lihat
      `docs/backup-restore.md`).
- [ ] Tailscale sudah dites dari HP (bila akses jarak jauh dipakai).
- [ ] Backend bind hanya loopback atau IP Tailscale (bukan
      `0.0.0.0`); tidak ada port forwarding di router.
- [ ] `rclone.conf` belum ada / belum berisi kredensial (Phase 2
      belum dimulai — jangan hubungkan akun sebelum acc dan
      prosedur `docs/provider-setup.md` §8).

## 8. Troubleshooting

| Gejala | Penyebab yang paling mungkin | Perbaikan |
|---|---|---|
| `port 8000 sudah dipakai` / backend gagal start | Instance backend lain masih jalan (lupa dimatikan) | `netstat -ano \| findstr :8000` → `taskkill /PID <pid> /F`; pastikan hanya satu instance |
| `database is locked` | Dua backend jalan bersamaan, atau backend lama belum mati | Matikan semua instance, jalankan satu saja |
| Provider `local-hdd` offline | Folder `D:\NexCloudStorage` belum ada / path salah | Buat folder (atau perbaiki `NEXCLOUD_LOCAL_ROOT`), lalu health-check / reconcile dari UI Provider |
| `GET /files` kosong padahal file ada di disk | Indeks belum di-scan | Tab Cari → Reindex (atau `POST /search/reindex`) |
| Halaman "Backend offline" | Backend tidak jalan / port salah | Nyalakan backend; periksa `NEXCLOUD_PORT`; Vite proxy menarget `:8000` |
| Proxy Vite 500 `ECONNREFUSED` | Backend mati atau di port lain | Nyalakan backend di `:8000` (atau samakan port proxy) |
| Login 429 / "terlalu banyak percobaan" | Lockout 5 gagal / 15 menit | Tunggu 15 menit, atau restart backend (rate limiter in-memory, restart mereset hitungan) |
| Login 401 terus padahal password benar | Sesi kedaluwarsa / cookie terblokir / CORS | Periksa `NEXCLOUD_CORS_ORIGINS` memuat origin frontend; coba browser lain / hapus cookie situs |
| Setup 409 "password sudah diatur" | Password memang sudah diatur | Pakai layar login; bila lupa, prosedur reset di `docs/backup-restore.md` §4 |
| CORS error di console browser | Origin frontend tidak ada di allowlist | Tambahkan origin ke `NEXCLOUD_CORS_ORIGINS` (tanpa `"*"`) lalu restart backend |
| File upload 409 | Nama file sudah ada di folder itu | Ganti nama file atau hapus/rename yang lama (duplikat tidak pernah ditimpa diam-diam) |
| File upload 503 | Provider offline saat upload | Periksa status provider; reconcile; coba lagi setelah online |
| `npm install` gagal (arborist `edgesOut`) | Bug npm 10.9.4 | Pakai `npm install --legacy-peer-deps` |
| PowerShell menolak menjalankan `.ps1` | Execution policy | Jalankan sekali: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (atau pakai `.bat`) |

### Membaca log

- Backend (uvicorn): log tampil di jendela "NexCloud API" —
  request, error startup, dan monitor kesehatan (stderr).
- Frontend (vite preview): log di jendela "NexCloud Web".
- Bila backend gagal start, baca baris error pertama di jendela
  API — biasanya port dipakai, venv belum dibuat, atau
  `NEXCLOUD_LOCAL_ROOT` tidak valid.
- Jangan pernah menempel token/password ke log/chat saat meminta
  bantuan — yang dibutuhkan hanya baris errornya.

## 9. Yang belum teruji (jujur)

- Script Windows (`start-nexcloud.bat`, `start-nexcloud.ps1`,
  `run-dev.bat`, `run-dev.ps1`) belum pernah dijalankan di Windows.
- Tailscale end-to-end (laptop + HP owner) belum dites dari sini.
- Deploy Cloudflare Pages sungguhan belum dilakukan (hanya panduan).
- Performa Argon2 di A9-9425 belum diukur.
- Rclone Windows belum diinstal/diuji (baru dibutuhkan Phase 2).
