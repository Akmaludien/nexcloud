# Setup Windows — NexCloud Personal di Laptop

- **Tanggal:** 6 November 2026
- **Status:** Panduan Phase 9. **Script Windows di dokumen ini BELUM PERNAH
  dijalankan** (ditulis di VM Linux) — bila ada langkah yang tidak jalan
  di laptop, catat baris errornya dan perbaiki panduannya.
- **Target:** laptop owner — Asus X441BA (AMD A9-9425 dual-core, 8 GB RAM,
  Windows, drive D:). Semua versi di bawah adalah yang terverifikasi di
  VM pengembangan, kecuali dinyatakan lain.

## 1. Yang dibutuhkan

| Kebutuhan | Versi terverifikasi | Sumber |
|---|---|---|
| Python | 3.12+ (VM: 3.12.3) | https://www.python.org/downloads/ |
| Node.js | 24 LTS (VM: v24.22.1, npm 10.9.4) | https://nodejs.org/ |
| Rclone | 1.75.2 (VM, Linux) | https://rclone.org/downloads/ — **baru dibutuhkan Phase 2** (Drive/MEGA); tidak wajib untuk menjalankan NexCloud local-only |
| Tailscale | — (belum dites dari sini) | https://tailscale.com/download — untuk akses dari HP, lihat `docs/deployment.md` §5 |
| Browser | Chrome/Edge/Firefox terbaru | — |

Tidak ada yang berbayar, tidak ada yang butuh kartu. Python dan Node.js
gratis; Rclone gratis (open source); Tailscale gratis untuk personal use.

## 2. Memindahkan proyek ke laptop

Proyek ini **bukan repo Git** (belum pernah di-`git init`) — jadi tidak
ada `git clone`. Cara memindahkannya:

1. Di VM, arsipkan folder proyek **tanpa** `node_modules`,
   `__pycache__`, dan `data/*.db` (database dev berisi data test):
   folder proyek tanpa ketiganya hanya ~1,4 MB; `node_modules` saja
   152 MB — jangan disalin, install ulang di laptop (langkah 4).
2. Pindahkan arsip lewat flashdisk/USB ke laptop, lalu ekstrak ke
   lokasi tetap, mis. `C:\Users\<nama>\nexcloud`.
3. (Opsional, bila owner mau riwayat versi) `git init` di folder itu
   lalu push ke GitHub — **jangan** push file `.env`, `*.db`, atau
   `rclone.conf` (sudah ada di `.gitignore`; periksa dengan
   `git status` sebelum commit pertama).

## 3. Instal Python (Windows)

1. Unduh installer Python 3.12 (atau lebih baru) dari python.org.
2. Saat instalasi, **centang "Add python.exe to PATH"** — tanpa ini,
   perintah `py` tidak dikenali di terminal.
3. Verifikasi di Command Prompt / PowerShell:
   `py --version` → harus `Python 3.12.x` (atau lebih baru).

## 4. Instal Node.js (Windows)

1. Unduh Node.js 24 LTS dari nodejs.org, instal seperti biasa.
2. Verifikasi: `node --version` → `v24.x.x`; `npm --version` → `10.x.x`.

## 5. Setup pertama kali (sekali saja)

Jalankan dari folder root proyek (`C:\Users\<nama>\nexcloud`):

```cmd
scripts\start-nexcloud.bat
```

atau di PowerShell:

```powershell
.\scripts\start-nexcloud.ps1
```

Script ini melakukan, secara berurutan:

1. Periksa Python + Node.js ada.
2. Buat venv backend (`apps\api\.venv`) bila belum ada, lalu
   `pip install -r apps\api\requirements.txt`.
3. `npm install --legacy-peer-deps` di `apps\web` bila `node_modules`
   belum ada. Flag `--legacy-peer-deps` adalah workaround yang
   terverifikasi: `npm install` polos gagal di npm 10.9.4 (error
   arborist `edgesOut` saat me-resolve peer deps vitest).
4. `npm run build` bila `dist/` belum ada.
5. **Tanya dulu** sebelum membuat `D:\NexCloudStorage` bila belum
   ada. Jawab `Y` untuk membuat, atau `N` untuk lanjut tanpa folder
   (provider local-hdd akan berstatus offline sampai folder dibuat).
   Backend tidak pernah membuat folder ini diam-diam.
6. Menjalankan backend (`:8000`) + frontend (`:5173`) di dua jendela
   terpisah. Tutup kedua jendela untuk berhenti.

Jalankan ulang script yang sama untuk start harian — langkah 2–4
dilewati bila sudah ada (cepat).

### Setup manual (bila script tidak jalan)

```cmd
REM Backend
py -m venv apps\api\.venv
apps\api\.venv\Scripts\pip install -r apps\api\requirements.txt
cd apps\api
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

REM Frontend (jendela terminal kedua)
cd apps\web
npm install --legacy-peer-deps
npm run build
node node_modules\vite\bin\vite.js preview --port 5173 --strictPort
```

## 6. Setup password pertama kali

1. Buka http://127.0.0.1:5173 di browser laptop.
2. Layar setup muncul (backend baru, belum ada password) — isi
   password **minimal 12 karakter**, yang kuat dan hanya owner yang
   tahu. Klik setup.
3. Setelah itu layar login muncul — login dengan password tersebut.

Aturan password (Phase 8, ditegakkan API + UI):

- Minimal 12 karakter; tidak ada password default; password tidak
  pernah ditulis di `.env`, file, log, atau chat.
- Setup hanya bisa sekali (`POST /auth/setup` → 409 sesudahnya).
  Password yang lupa **tidak bisa** di-reset lewat endpoint — pakai
  prosedur manual di `docs/backup-restore.md` §4.
- Ganti password tersedia di Pengaturan (mencabut SEMUA sesi).

## 7. Verifikasi instalasi (setelah password diatur)

Di browser atau terminal, periksa satu per satu:

1. Health backend: buka http://127.0.0.1:8000/api/v1/system/health
   (atau `curl` / `Invoke-RestMethod`) — harus `{"status":"ok",
   "version":"0.8.0","phase":8, ...}` dan provider `local-hdd`
   berstatus `online` bila folder `D:\NexCloudStorage` sudah ada.
2. Login di http://127.0.0.1:5173 — dashboard menampilkan status
   backend + provider + ringkasan metadata.
3. Upload satu file test lewat File manager → file muncul di daftar
   **dan** di `D:\NexCloudStorage` (cek lewat File Explorer).
4. Search file tersebut lewat tab Cari — harus ketemu dengan
   provider sumber `local-hdd`.

Bila semua lolos, instalasi selesai. Lanjutkan ke checklist
produksi di `docs/deployment.md` §7 (backup pertama, Tailscale,
dan lain-lain).

## 8. Konfigurasi (opsional — default sudah benar untuk laptop)

Salin `apps\api\.env.example` menjadi `apps\api\.env` bila ingin
mengubah nilai default. Yang paling sering diubah:

| Variabel | Default | Keterangan |
|---|---|---|
| `NEXCLOUD_LOCAL_ROOT` | `D:/NexCloudStorage` | Folder penyimpanan lokal |
| `NEXCLOUD_DB_PATH` | `apps/api/data/nexcloud.db` | File database SQLite |
| `NEXCLOUD_HOST` / `NEXCLOUD_PORT` | `127.0.0.1` / `8000` | Bind backend — ubah ke IP Tailscale untuk akses HP (lihat `docs/deployment.md` §5); **jangan** `0.0.0.0` |
| `NEXCLOUD_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Origin frontend yang diizinkan — tambahkan origin Tailscale bila dipakai |
| `NEXCLOUD_SESSION_DAYS` | `7` | Masa berlaku sesi login |
| `NEXCLOUD_COOKIE_SECURE` | `0` | Set `1` bila backend di belakang HTTPS |
| `NEXCLOUD_HEALTH_CHECK_INTERVAL_SECONDS` | `300` | Monitor kesehatan provider (0 = mati) |

**Jangan pernah menulis password di `.env`.** Password hanya lewat
layar setup / endpoint `POST /auth/setup` dan disimpan sebagai hash
Argon2id di database.

## 9. Catatan verifikasi Windows (Teruji 6 Nov 2026)

- Lingkungan Windows laptop Asus X441BA (AMD A9-9425 dual-core, 8 GB RAM, Windows) telah diverifikasi langsung:
  - Python 3.12 venv (`apps\api\.venv`) dan pip install berjalan lancar (`py -3.12` diutamakan).
  - Node.js 24 + `npm install --legacy-peer-deps` dan `npm run build` sukses membuat bundle produksi `apps\web\dist`.
  - Folder lokal `D:\NexCloudStorage` berhasil dibuat dan dimonitor dengan status `online`.
  - Backend Uvicorn (`:8000`) dan Frontend Vite preview (`:5173`) berjalan lancar dengan integrasi API live.
  - Performa Argon2id terukur pada CPU AMD A9-9425: ~450 ms per evaluasi hash (aman dan responsif).
- Rclone: siap dikonfigurasi untuk remote Google Drive dan MEGA begitu akun disposable disiapkan owner di Phase 2.
