# Provider Setup — Rclone Configuration Design (Phase 2 Prep)

- **Tanggal:** 6 November 2026
- **Status:** PERSIAPAN — desain dan prosedur saja. **Belum ada akun yang dihubungkan.**
- **Rclone terverifikasi:** v1.75.2 di `/usr/bin/rclone` (lihat `docs/rclone-verification.md`).
- **Aturan yang mengikat dokumen ini:** jangan menghubungkan akun apa pun sebelum acc Akmal; jangan meminta/menampilkan password, OAuth token, atau secret di chat maupun log; jangan mengubah konfigurasi provider utama.

## 1. Prinsip

1. **Satu remote Rclone = satu akun provider.** NexCloud tidak pernah menggabungkan akun menjadi satu volume fisik; setiap akun punya identitas provider sendiri (PRD v1.1.0 §4.3, §6.1).
2. **Rclone adalah mesin integrasi, bukan database metadata.** Identitas file, routing, dan audit log tetap dikelola NexCloud (SQLite). Rclone Union tidak dipakai sebagai fondasi identitas file.
3. **Kredensial tidak pernah masuk Git, log, atau frontend.** Hanya di `rclone.conf` + OS-protected storage (lihat §6).
4. **Semua pengujian memakai akun disposable + folder `NexCloud-Test`.** Tidak ada operasi terhadap akun/file pribadi (lihat `docs/testing.md`).
5. **Rclone RC tidak pernah diekspos.** Bind localhost saja, tidak ada port publik (lihat §7).

## 2. Penamaan Remote (multi-akun harus bisa dibedakan)

Nama remote adalah identitas provider di NexCloud. Format: `<provider>_<akun>`, huruf kecil, tanpa spasi.

| Remote | Provider | Akun | Keterangan |
|---|---|---|---|
| `gdrive_personal` | Google Drive | Akun disposable #1 (personal) | Akun pengujian utama |
| `gdrive_academic` | Google Drive | Akun disposable #2 (akademik) | Menguji multi-akun independen |
| `gdrive_archive` | Google Drive | Akun disposable #3 (arsip, opsional) | Hanya ditambahkan bila diperlukan |
| `mega_primary` | MEGA | Akun disposable MEGA | Akun pengujian MEGA |

Aturan:
- Nama remote **tidak boleh** mengandung nama asli, email, atau identitas pribadi Akmal.
- Setiap remote Google Drive harus punya identitas provider tersendiri di database NexCloud (provider_id berbeda, `remote_name` = nama remote di atas).
- Jangan memakai nama generik seperti `drive`, `mega`, `test`, `remote1` — tidak bisa dibedakan di dashboard, log, dan audit trail.
- Remote baru hanya ditambahkan setelah acc Akmal dan dicatat di `docs/implementation-status.md`.

## 3. Desain Konfigurasi Rclone

### 3.1 Lokasi file konfigurasi

- Default Rclone: `~/.config/rclone/rclone.conf` (Linux VM ini: `/home/hatch/.config/rclone/rclone.conf`; di laptop Windows Akmal: `%APPDATA%\rclone\rclone.conf`).
- File ini **belum ada** — dibuat saat remote pertama dihubungkan (setelah acc).
- NexCloud backend **tidak pernah** menulis `rclone.conf` sendiri; konfigurasi dibuat lewat `rclone config` (interaktif) atau lewat file yang disiapkan manual oleh owner. Backend hanya membaca remote yang sudah ada.
- Jangan pernah menyalin isi `rclone.conf` ke chat, log, issue, atau file di repo.

### 3.2 Struktur konfigurasi (skema, BUKAN nilai nyata)

```ini
[gdrive_personal]
type = drive
scope = drive
token = {"access_token":"...","token_type":"Bearer","refresh_token":"...","expiry":"..."}
team_drive =

[gdrive_academic]
type = drive
scope = drive
token = {"access_token":"...","token_type":"Bearer","refresh_token":"...","expiry":"..."}

[mega_primary]
type = mega
user = <email akun disposable MEGA>
pass = <obscured — lihat §6.2>
```

Keterangan:
- `token` Google Drive berisi `access_token` (berumur pendek) + `refresh_token` (untuk mendapatkan access token baru). Rclone me-refresh otomatis.
- `team_drive` dikosongkan — tidak memakai Shared Drive di MVP.
- `root_folder_id` dikosongkan — remote mengarah ke root Drive akun tersebut; pembatasan ke folder `NexCloud-Test` dilakukan di level aplikasi NexCloud (semua operasi pengujian dibatasi ke folder itu), bukan di level remote.
- Nilai `...` di atas adalah placeholder. **Jangan isi dengan nilai nyata di dokumen ini.**

### 3.3 Google Drive — pilihan konfigurasi

| Opsi | Nilai untuk pengujian | Catatan |
|---|---|---|
| `client_id` / `client_secret` | Kosong (pakai shared client_id Rclone) untuk pengujian awal | **Peringatan dari Rclone v1.75.2:** shared client_id sedang dihentikan dan akan berhenti bekerja selama 2026 — membuat OAuth client sendiri di Google Cloud Console **sangat disarankan** untuk pemakaian jangka panjang. Keputusan (pakai shared dulu vs buat client sendiri) diambil sebelum menghubungkan akun pertama. |
| `scope` | `drive` (akses penuh) | Diperlukan untuk upload/download/rename/move/delete. Scope lain yang tersedia: `drive.readonly`, `drive.file`, `drive.appfolder`, `drive.metadata.readonly` — tidak dipakai di MVP karena tidak mengizinkan operasi tulis penuh. |
| `root_folder_id` | Kosong | Remote mengarah ke root Drive. |
| `service_account_file` | Kosong | Tidak memakai service account di MVP — akun pengujian adalah akun pengguna biasa dengan OAuth. |
| `chunk_size` | Default | Tidak diubah kecuali terbukti bermasalah saat pengujian upload besar. |

## 4. Google Drive — OAuth Flow (prosedur, belum dijalankan)

Alur ini dijalankan **hanya setelah acc Akmal dan akun disposable siap**. Dilakukan oleh owner (atau oleh asisten atas instruksi eksplisit owner) di perangkat yang sudah login ke akun disposable tersebut — bukan akun pribadi utama.

### 4.1 Alur interaktif (standar)

1. Jalankan `rclone config`.
2. Pilih `n` (New remote), beri nama remote sesuai §2 (mis. `gdrive_personal`).
3. Pilih storage type `drive` (Google Drive).
4. `client_id`: kosongkan (atau isi client_id sendiri bila sudah dibuat — lihat §3.3).
5. `client_secret`: kosongkan (atau isi bila memakai client sendiri).
6. `scope`: pilih `1` (Full access all files, excluding Application Data Folder) — scope `drive`.
7. `root_folder_id`: kosongkan.
8. `service_account_file`: kosongkan.
9. `Edit advanced config?`: `n`.
10. `Use auto config?`: `y` — Rclone membuka browser ke halaman persetujuan Google. Login dengan **akun disposable**, periksa nama akun yang tampil, lalu izinkan akses.
11. Rclone menerima token dan menyimpannya ke `rclone.conf`. Verifikasi dengan `rclone lsd gdrive_personal:` (harus menampilkan isi root Drive akun disposable — kosong bila akun baru).
12. Catat di `docs/implementation-status.md`: nama remote, tanggal, scope, dan hasil `lsd` — **tanpa menyalin token**.

### 4.2 Alur headless (bila browser tidak tersedia di perangkat yang menjalankan Rclone)

1. Langkah 1–9 sama seperti §4.1.
2. `Use auto config?`: `n` — Rclone menampilkan URL otorisasi.
3. Buka URL tersebut di browser perangkat lain yang sudah login ke akun disposable, izinkan akses, salin kode verifikasi.
4. Tempel kode ke terminal Rclone. Token tersimpan seperti biasa.
5. Kode verifikasi adalah secret sekali pakai: jangan ditempel di chat/log, jangan dipakai ulang.

### 4.3 Refresh token & kedaluwarsa

- `access_token` kedaluwarsa (~1 jam); Rclone memakai `refresh_token` untuk mendapatkan yang baru secara otomatis saat operasi berikutnya.
- Bila operasi gagal dengan error auth/token expired, langkah pertama adalah `rclone lsd <remote>:` untuk memicu refresh — bukan membuat remote baru.
- Bila `refresh_token` dicabut/dikedaluwarsa (mis. akun diubah password-nya atau akses dicabut di Google Account), remote harus diotorisasi ulang lewat `rclone config` → `e` (Edit remote) → reconnect. Jangan menghapus remote tanpa acc owner.
- Gejala token bermasalah masuk ke test plan (`docs/testing.md` §3, error handling).

## 5. MEGA — Autentikasi (prosedur, belum dijalankan)

MEGA tidak memakai OAuth — autentikasi memakai email + password akun.

### 5.1 Alur

1. Jalankan `rclone config`.
2. Pilih `n` (New remote), beri nama remote sesuai §2 (mis. `mega_primary`).
3. Pilih storage type `mega`.
4. `user`: email akun disposable MEGA.
5. `pass`: password akun disposable MEGA. Rclone menyimpannya dalam bentuk **obscured** (lihat §6.2 — obscured bukan enkripsi).
6. `2fa`: isi kode 2FA bila akun mengaktifkan 2FA; kosongkan bila tidak. (Rekomendasi: aktifkan 2FA di akun disposable bila memungkinkan — kode dimasukkan tiap kali konfigurasi dibuat ulang, bukan tiap operasi.)
7. `use_https`: default (MEGA memakai HTTP biasa secara default; HTTPS dapat diaktifkan — keputusan dicatat saat pengujian bila relevan).
8. `hard_delete`: default (tidak aktif) — file yang dihapus masuk trash MEGA dulu, bukan terhapus permanen. **Jangan aktifkan tanpa acc owner.**
9. Verifikasi dengan `rclone lsd mega_primary:` (harus menampilkan isi akun disposable — kosong bila akun baru).
10. Catat di `docs/implementation-status.md`: nama remote, tanggal, hasil `lsd` — **tanpa menyalin password/token**.

### 5.2 Catatan perilaku MEGA

- MEGA bukan filesystem universal: ada batasan (mis. tidak ada konsep trash yang sama dengan Drive, struktur folder, dan perilaku rename/move mengikuti backend Rclone yang dipakai saat pengembangan — verifikasi saat pengujian, jangan diasumsikan).
- Semua batasan yang ditemukan saat pengujian didokumentasikan di `docs/implementation-status.md` dan `docs/testing.md`.

## 6. Penyimpanan Kredensial yang Aman

### 6.1 Prinsip

- **Tidak ada kredensial di Git.** File `.env` nyata, `rclone.conf`, dan file apa pun berisi token/password tidak pernah di-commit. Root `.gitignore` sudah mencakup `.env` dan `*.db`; entri `rclone.conf` ditambahkan sebagai pengaman (lihat §6.4).
- **Tidak ada kredensial di log.** Log aplikasi, log test, dan output terminal yang dibagikan harus dibersihkan dari token/password. Bila sebuah perintah gagal dan output-nya mengandung token, jangan ditempel mentah-mentah — ringkas kesalahannya.
- **Tidak ada kredensial di frontend.** Token OAuth dan password provider tidak pernah dikirim ke frontend. Frontend hanya memanggil API backend NexCloud; backend yang berbicara ke Rclone.
- **Tidak ada kredensial di chat.** Jangan pernah menempel token/password/secret ke percakapan — termasuk saat diminta "untuk debugging". Autentikasi dilakukan lewat `rclone config` / konfigurasi Rclone yang aman, bukan lewat chat.

### 6.2 Fakta penting: password Rclone bersifat obscured, bukan terenkripsi

- Password MEGA di `rclone.conf` disimpan dalam bentuk **obscured** (penyamaran reversibel bawaan Rclone), **bukan enkripsi**. Siapa pun yang bisa membaca file `rclone.conf` dapat mengembalikan password-nya.
- Token Google Drive di `rclone.conf` disimpan sebagai JSON plaintext (access + refresh token).
- Konsekuensi: **keamanan kredensial = keamanan file `rclone.conf` itu sendiri.** Perlindungan yang diterapkan:
  1. Permission file ketat: `chmod 600 ~/.config/rclone/rclone.conf` (hanya pemilik yang bisa baca/tulis). Verifikasi dengan `ls -l`.
  2. Jangan menyalin `rclone.conf` ke lokasi bersama (shared folder, repo, cloud drive lain).
  3. Di laptop Windows, file berada di profil pengguna (`%APPDATA%`) yang secara default tidak dibagikan; jangan memindahkannya ke folder yang disinkronkan.
  4. Opsi penguat (dievaluasi di Phase 8, bukan sekarang): enkripsi file konfigurasi Rclone dengan password konfigurasi (`rclone config` → `s` Set configuration password) — bila dipakai, password konfigurasi itu sendiri harus disimpan aman oleh owner dan tidak pernah masuk repo/chat.
- Di NexCloud, bila memungkinkan: gunakan OS-protected credential storage (Windows DPAPI) untuk melindungi secrets — sesuai PRD v1.1.0 §10.2. Implementasi detailnya bagian dari Phase 2/8, bukan dokumen ini.

### 6.3 Variabel environment

- Nama remote dan pengaturan non-secret boleh lewat environment (contoh yang akan dipakai saat implementasi Phase 2 — **belum ditambahkan ke `.env.example` sebelum implementasi dimulai**):
  - `NEXCLOUD_RCLONE_CONFIG` — path file konfigurasi Rclone (bila tidak memakai default).
  - `NEXCLOUD_RCLONE_REMOTE_DRIVE_<N>` / nama remote per akun — bila diperlukan.
- Nilai secret (token, password, client_secret) **tidak boleh** dimasukkan lewat environment di file `.env` yang di-commit, dan tidak boleh di-echo di log startup.

### 6.4 Pengaman Git

- Root `.gitignore` mencakup `.env`, `*.db`, `data/`, dan kini `rclone.conf` (ditambahkan saat persiapan ini sebagai pengaman — file config Rclone tidak boleh masuk repo dalam kondisi apa pun).
- Sebelum commit apa pun yang menyentuh konfigurasi, jalankan `git status` dan pastikan tidak ada file kredensial yang ikut.

## 7. Rclone RC — Aturan Keamanan

- RC **tidak aktif** secara default dan **tidak dipakai** selama persiapan maupun pengujian Phase 2, kecuali diputuskan lain secara eksplisit.
- Bila di masa depan RC diperlukan (mis. operasi Rclone terprogram), aturan yang mengikat:
  - Bind ke `127.0.0.1` saja (`--rc-addr 127.0.0.1:5572`).
  - Aktifkan autentikasi RC (`--rc-user` + `--rc-pass`, atau `--rc-htpasswd`).
  - Jangan pernah bind ke `0.0.0.0` atau membuka port RC di firewall/router.
  - Frontend tidak pernah terhubung langsung ke RC; backend hanya mengekspos operasi allowlist.
- Verifikasi berkala: tidak ada proses `rclone rcd` berjalan dan tidak ada listener di port 5572 kecuali sedang dalam pengujian RC yang disetujui.

## 8. Prosedur Menghubungkan Akun (checklist — dijalankan hanya setelah acc)

- [ ] Akun disposable Google Drive #1 dan #2 serta MEGA sudah disiapkan owner.
- [ ] Perangkat yang dipakai sudah login ke akun disposable (bukan akun pribadi utama).
- [ ] Keputusan client_id: pakai shared Rclone atau OAuth client sendiri (lihat §3.3).
- [ ] Buat remote `gdrive_personal` lewat §4, verifikasi `rclone lsd gdrive_personal:`.
- [ ] Buat remote `gdrive_academic` lewat §4, verifikasi `rclone lsd gdrive_academic:`.
- [ ] Buat remote `mega_primary` lewat §5, verifikasi `rclone lsd mega_primary:`.
- [ ] `chmod 600` pada `rclone.conf`, verifikasi dengan `ls -l`.
- [ ] Buat folder `NexCloud-Test` di tiap remote (dipakai semua pengujian — lihat `docs/testing.md` §2).
- [ ] Catat hasil di `docs/implementation-status.md` (nama remote, tanggal, hasil verifikasi — tanpa token/password).
- [ ] Minta acc Akmal berdasarkan laporan tersebut sebelum implementasi integrasi Phase 2 dimulai.

## 9. Yang TIDAK dilakukan dalam persiapan ini

- Tidak menghubungkan akun apa pun (tidak ada remote baru, `rclone.conf` tetap belum ada).
- Tidak mengubah konfigurasi provider utama (tidak ada konfigurasi provider yang diubah).
- Tidak memulai implementasi integrasi Phase 2 (tidak ada kode adapter Rclone, tidak ada endpoint provider/files baru).
