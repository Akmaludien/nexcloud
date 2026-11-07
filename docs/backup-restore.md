# Backup & Restore — NexCloud Personal

- **Tanggal:** 6 November 2026
- **Status:** Prosedur Phase 9. Berlaku untuk deployment laptop
  (SQLite lokal + `D:\NexCloudStorage`).
- **Dokumen terkait:** `docs/deployment.md` (cara menjalankan),
  `docs/setup-windows.md` (instalasi), `docs/security.md`
  (postur keamanan), `docs/provider-setup.md` §6 (rclone.conf).

## 1. Apa yang harus dibackup (keduanya, bukan salah satu)

| Data | Lokasi default | Isinya |
|---|---|---|
| Database metadata | `apps\api\data\nexcloud.db` | Indeks file (UUID, provider, path, checksum), provider, transfer, routing rules, audit log, hash password, sesi |
| File asli | `D:\NexCloudStorage` | File yang disimpan di provider local-hdd |

Database saja tanpa file = metadata tanpa isi (daftar file yang
menunjuk ke file yang tidak ada). File saja tanpa database = isi
tanpa identitas — NexCloud bisa me-reindex ulang dari disk
(`POST /search/reindex`), tapi UUID file, riwayat transfer, aturan
routing, dan audit log hilang. **Backup keduanya, dengan jadwal
yang sama.**

Yang TIDAK perlu dibackup: `node_modules/`, `dist/`, `.venv/`
(bisa di-install/build ulang), file `.env` (berisi setting saja —
bila dibackup, simpan terpisah dan jangan masuk repo).

## 2. Backup database

### 2.1 Cara aman (disarankan): hentikan backend dulu

1. Tutup jendela "NexCloud API" (backend mati).
2. Salin `apps\api\data\nexcloud.db` ke lokasi backup, beri nama
   bertanggal, mis. `nexcloud-2026-11-06.db`.
3. Nyalakan backend lagi.

Menyalin file SQLite saat backend berjalan berisiko mendapat
salinan yang sedang ditulis (inkonsisten). Jangan salin file yang
sedang dipakai.

### 2.2 Backup tanpa menghentikan backend (bila perlu)

Gunakan perintah backup bawaan SQLite (membaca snapshot yang
konsisten, bukan salinan mentah):

```cmd
sqlite3 apps\api\data\nexcloud.db ".backup 'D:\Backup-NexCloud\nexcloud-2026-11-06.db'"
```

atau lewat Python (bila `sqlite3` CLI belum terinstal):

```cmd
py -c "import sqlite3; sqlite3.connect(r'apps\api\data\nexcloud.db').backup(sqlite3.connect(r'D:\Backup-NexCloud\nexcloud-2026-11-06.db'))"
```

Perintah di atas TIDAK mengubah database sumber; file hasil
adalah salinan lengkap yang konsisten.

### 2.3 Backup file (`D:\NexCloudStorage`)

Salin seluruh isi folder ke lokasi backup (flashdisk / HDD
eksternal / folder lain) dengan cara biasa (File Explorer,
`robocopy`, atau alat backup apa pun). Tidak ada format khusus —
file disimpan apa adanya (tanpa enkripsi — keputusan owner,
6 Nov 2026; jangan klaim file terenkripsi).

### 2.4 Jadwal yang disarankan

- Database: tiap minggu, atau sebelum perubahan besar (upgrade,
  ganti password, tambah provider).
- File: mengikuti kebiasaan backup file pribadi owner (file
  bertambah hanya saat owner mengunggah).
- Simpan minimal 2 salinan database terakhir di lokasi yang
  berbeda dari laptop (flashdisk/HDD eksternal).

## 3. Restore

### 3.1 Restore database

1. Hentikan backend (tutup jendela "NexCloud API").
2. (Opsional tapi disarankan) salin database yang rusak/bermasalah
   saat ini ke nama lain sebagai arsip, mis.
   `nexcloud.db.rusak-2026-11-06`.
3. Salin file backup ke `apps\api\data\nexcloud.db` (timpa).
4. Nyalakan backend.
5. Login, buka dashboard — periksa jumlah file dan provider.
6. Bila file di disk berubah sejak backup dibuat, jalankan Reindex
   dari tab Cari (atau `POST /search/reindex`) agar indeks
   disamakan dengan keadaan disk.

### 3.2 Restore file

Salin kembali isi backup ke `D:\NexCloudStorage`, lalu Reindex
(lihat langkah 6 di atas). File yang dikembalikan akan mendapat
UUID baru bila belum ada di indeks (identitas file lokal =
relative path; rename lokal terlihat sebagai delete + create —
lihat `docs/implementation-status.md` §12).

### 3.3 Restore ke laptop baru

1. Ikuti `docs/setup-windows.md` sampai langkah 5 (instalasi).
2. Sebelum start pertama, salin file database backup ke
   `apps\api\data\nexcloud.db` dan isi backup file ke
   `D:\NexCloudStorage`.
3. Jalankan script start, login dengan password lama (hash password
   ikut terbawa di database backup — tidak perlu setup ulang).

## 4. Reset password yang lupa

Tidak ada endpoint reset password (sengaja — endpoint reset tanpa
auth kedua adalah lubang keamanan). Prosedurnya manual, di laptop
sendiri:

1. Hentikan backend (tutup jendela "NexCloud API").
2. Buka database dengan `sqlite3` (atau alat SQLite apa pun):
   ```cmd
   sqlite3 apps\api\data\nexcloud.db
   ```
3. Hapus hash password **dan semua sesi** (sesi lama harus mati
   — menghapus hash saja tidak mencabut sesi yang masih berlaku):
   ```sql
   DELETE FROM settings WHERE key = 'auth.password_hash';
   DELETE FROM sessions;
   .quit
   ```
   Verifikasi sebelum `.quit`: `SELECT * FROM settings WHERE key LIKE 'auth.%';`
   harus kosong.
4. Nyalakan backend.
5. Buka http://127.0.0.1:5173 — layar setup muncul lagi. Atur
   password baru (minimal 12 karakter).

**Peringatan:** siapa pun yang bisa menjalankan langkah ini di
laptop owner bisa mengambil alih akun NexCloud — itulah sebabnya
langkah ini mensyaratkan akses fisik ke laptop dan file database.
Jangan pernah membagikan file database, dan jangan pernah
menjalankan perintah di atas atas permintaan orang lain
(termasuk lewat chat).

## 5. Backup `rclone.conf` (Phase 2 nanti)

Saat Phase 2 berjalan dan remote Drive/MEGA sudah terhubung,
file konfigurasi Rclone berisi OAuth token (plaintext) dan
password MEGA (obscured — bukan enkripsi). Perlakuannya:

- Lokasi Windows: `%APPDATA%\rclone\rclone.conf`.
- Backup terpisah dari backup database/file; simpan di lokasi
  aman yang hanya owner yang bisa baca (jangan di folder yang
  disinkronkan ke cloud lain, jangan di repo).
- Jangan pernah menyalin isi `rclone.conf` ke chat, log, atau
  issue.
- Restore: kembalikan file ke `%APPDATA%\rclone\rclone.conf`,
  periksa permission (hanya pemilik yang bisa baca), lalu
  verifikasi dengan `rclone lsd <nama-remote>:`.
- Bila `rclone.conf` hilang dan tidak ada backup, remote harus
  dibuat ulang lewat `rclone config` (OAuth ulang / password
  MEGA) — file di provider tidak hilang, hanya koneksinya yang
  perlu dibuat ulang.

## 6. Yang tidak dicakup backup ini

- **Bukan backup file otomatis.** NexCloud tidak mereplikasi file
  antarprovider (satu file = satu provider). File yang hanya ada
  di satu provider dan provider itu kehilangan data, **tidak bisa
  dipulihkan dari NexCloud**. Bila sebuah file penting, backup
  manual ke lokasi kedua tetap tanggung jawab owner.
- **Bukan enkripsi backup.** File backup database berisi hash
  password (bukan password) dan metadata — tetap simpan di
  lokasi yang hanya owner yang bisa akses.
- **Bukan versioning file.** Backup menimpa salinan lama bila
  namanya sama — beri nama bertanggal (lihat §2.1) agar salinan
  lama tidak hilang.
