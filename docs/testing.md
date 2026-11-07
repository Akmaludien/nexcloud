# Testing — Phase 2 Test Plan (Cloud Providers)

- **Tanggal:** 6 November 2026
- **Status:** RENCANA — belum dijalankan. Menunggu: akun disposable siap + acc Akmal untuk menghubungkan akun + acc untuk implementasi Phase 2.
- **Ruang lingkup:** pengujian integrasi Google Drive (multi-akun) dan MEGA via RcloneAdapter. Bukan pengujian LocalAdapter (sudah tercakup Phase 1, 39 test) dan bukan pengujian routing (Phase 5) atau metadata indexing penuh (Phase 3).
- **Acuan:** PRD v1.1.0 §13–15, Handover Part 15, `docs/provider-setup.md`.

## 1. Prinsip Pengujian

1. **Akun disposable + folder `NexCloud-Test` saja.** Semua operasi pengujian dilakukan di akun Google Drive dan MEGA disposable yang disiapkan owner, di dalam folder `NexCloud-Test` di tiap remote. Tidak ada operasi terhadap akun pribadi utama, tidak ada operasi di luar folder `NexCloud-Test`, tidak ada file pribadi yang disentuh.
2. **File pengujian sekali pakai.** File test dibuat khusus untuk pengujian (nama jelas, mis. `nexcloud-test-<kasus>-<timestamp>.txt`), berisi data dummy. Setelah pengujian selesai, file test dihapus (sesuai kasus delete) atau dibiarkan hanya di dalam `NexCloud-Test` dan didokumentasikan.
3. **Tidak ada test destruktif terhadap data nyata.** Test delete/move hanya terhadap file yang dibuat oleh test itu sendiri. Jangan pernah menjalankan test delete terhadap folder di luar `NexCloud-Test`.
4. **Hasil test yang sebenarnya.** Laporkan perintah + hasil asli (termasuk yang gagal). Jangan mengarang hasil, jangan menandai fase selesai bila acceptance criteria belum teruji.
5. **Kredensial tidak masuk log test.** Output test yang dibagikan dibersihkan dari token/password. Bila test gagal karena auth, laporkan jenis error-nya saja.
6. **Satu akun, satu remote.** Setiap kasus diulang per remote bila relevan (`gdrive_personal`, `gdrive_academic`, `mega_primary`) — multi-akun harus terbukti independen.

## 2. Test Bed (yang harus siap sebelum pengujian)

| Item | Status |
|---|---|
| Rclone v1.75.2 terinstal & terverifikasi | ✅ Selesai (lihat `docs/rclone-verification.md`) |
| Remote `gdrive_personal` (akun disposable #1) | ⏳ Menunggu owner menyiapkan akun + acc untuk menghubungkan |
| Remote `gdrive_academic` (akun disposable #2) | ⏳ Sama |
| Remote `mega_primary` (akun disposable MEGA) | ⏳ Sama |
| Folder `NexCloud-Test` di tiap remote | ⏳ Dibuat saat setup remote (lihat `docs/provider-setup.md` §8) |
| `rclone.conf` permission 600 | ⏳ Diverifikasi saat setup remote |
| RcloneAdapter terimplementasi (Phase 2) | ⏳ Menunggu acc implementasi |
| Test suite backend (`pytest`) | ⏳ Ditulis saat implementasi Phase 2 |

## 3. Test Plan

### 3.1 Authentication (Auth)

| ID | Kasus | Remote | Harapan |
|---|---|---|---|
| AUTH-01 | Remote terdaftar & dikenali registry | Semua | Registry menampilkan remote dengan nama, tipe, dan capability yang benar |
| AUTH-02 | Koneksi pertama berhasil (`connect`) | Semua | Status ONLINE, tanpa error |
| AUTH-03 | Token OAuth Google Drive dapat di-refresh otomatis | `gdrive_*` | Setelah access token kedaluwarsa, operasi berikutnya berhasil tanpa otorisasi ulang manual |
| AUTH-04 | Kredensial salah / token dicabut | Semua | Error auth eksplisit (bukan crash, bukan status ONLINE palsu); provider berstatus AUTH_REQUIRED |
| AUTH-05 | Remote dengan kredensial hilang (config dihapus) | Semua | Error konfigurasi eksplisit; tidak ada fallback ke remote lain |
| AUTH-06 | Tidak ada kredensial di log/frontend | Semua | Log test + response API tidak mengandung token/password |

### 3.2 Health Check

| ID | Kasus | Remote | Harapan |
|---|---|---|---|
| HC-01 | `health-check` saat remote online | Semua | Status ONLINE + waktu pemeriksaan tercatat |
| HC-02 | `health-check` saat jaringan terputus (simulasi: nonaktifkan jaringan / remote tidak terjangkau) | Semua | Status OFFLINE/DEGRADED, bukan crash; operasi lain yang butuh remote ditolak dengan jelas |
| HC-03 | `health-check` tidak pernah raise | Semua | Selalu mengembalikan status, termasuk saat backend Rclone error |
| HC-04 | `refresh-quota` menampilkan kapasitas | Semua | Total/used/free tampil bila provider mendukung; bila tidak didukung, tampil `unknown` — bukan angka karangan |

### 3.3 List (File Listing)

| ID | Kasus | Remote | Harapan |
|---|---|---|---|
| LIST-01 | List folder `NexCloud-Test` kosong | Semua | Daftar kosong, tanpa error |
| LIST-02 | List folder berisi file dummy | Semua | Semua file tampil dengan nama, ukuran, tanggal modifikasi yang benar |
| LIST-03 | List subfolder | Semua | Struktur folder terbaca; path dinormalisasi |
| LIST-04 | List remote yang offline | Semua | Error/daftar kosong dengan penanda offline; tidak menampilkan data basi sebagai data live |
| LIST-05 | Nama file sama di provider berbeda | `gdrive_personal` vs `mega_primary` | Dua file dengan nama sama tetap dua identitas berbeda (provider_id berbeda) |

### 3.4 Upload

| ID | Kasus | Remote | Harapan |
|---|---|---|---|
| UP-01 | Upload file kecil (teks, < 1 MB) ke `NexCloud-Test` | Semua | File muncul di remote; ukuran + checksum cocok |
| UP-02 | Upload file besar (mis. 50–100 MB, dummy) | Semua | Streaming (tidak load seluruh file ke RAM); progres terlacak; ukuran cocok setelah selesai |
| UP-03 | Upload ke folder yang belum ada di dalam `NexCloud-Test` | Semua | Folder dibuat otomatis (bila itu perilaku yang diputuskan) atau error eksplisit — didokumentasikan |
| UP-04 | Upload file dengan nama sama (overwrite) | Semua | Perilaku overwrite terdokumentasi dan konsisten (ganti / tolak / versi baru) |
| UP-05 | Upload saat remote offline | Semua | Ditolak dengan error jelas; tidak ada file parsial yang diklaim sukses |
| UP-06 | Upload dibatalkan di tengah jalan | Semua | File parsial tidak ditampilkan sebagai file final tervalidasi; dibersihkan dengan aman |

### 3.5 Download

| ID | Kasus | Remote | Harapan |
|---|---|---|---|
| DL-01 | Download file yang baru di-upload | Semua | Isi identik (checksum cocok) |
| DL-02 | Download file besar | Semua | Streaming; tidak load seluruh file ke RAM |
| DL-03 | Download file yang tidak ada | Semua | Error NOT_FOUND eksplisit |
| DL-04 | Download saat remote offline | Semua | Ditolak dengan error jelas |
| DL-05 | Download terputus di tengah jalan | Semua | Status INTERRUPTED/PAUSED; resume bila provider mendukung, bila tidak mulai ulang dengan aman |

### 3.6 Rename

| ID | Kasus | Remote | Harapan |
|---|---|---|---|
| RN-01 | Rename file di dalam `NexCloud-Test` | Semua | Nama berubah; identitas file (ID NexCloud) tetap sama |
| RN-02 | Rename ke nama yang sudah ada | Semua | Ditolak dengan error eksplisit |
| RN-03 | Rename file yang tidak ada | Semua | Error NOT_FOUND eksplisit |
| RN-04 | Rename saat remote offline | Semua | Ditolak; metadata lama tetap tampil dengan penanda stale |

### 3.7 Copy (antarprovider & dalam provider)

| ID | Kasus | Remote | Harapan |
|---|---|---|---|
| CP-01 | Copy file `gdrive_personal` → `mega_primary` | Drive → MEGA | File tujuan terverifikasi (ukuran/checksum); sumber tetap ada |
| CP-02 | Copy file `mega_primary` → `gdrive_academic` | MEGA → Drive | Sama seperti CP-01 |
| CP-03 | Copy file dalam provider yang sama | Semua | Berhasil; identitas tujuan berbeda dari sumber |
| CP-04 | Copy ke tujuan yang kapasitasnya tidak cukup | Semua | Ditolak sebelum transfer dimulai (bila kapasitas diketahui) |
| CP-05 | Copy file yang tidak ada | Semua | Error NOT_FOUND; tidak ada file tujuan yang dibuat |

### 3.8 Move (antarprovider & dalam provider — harus aman)

| ID | Kasus | Remote | Harapan |
|---|---|---|---|
| MV-01 | Move file `gdrive_personal` → `mega_primary` | Drive → MEGA | Prosedur: copy → verifikasi tujuan → konfirmasi → hapus sumber. Sumber TIDAK dihapus sebelum tujuan terverifikasi |
| MV-02 | Move dengan verifikasi tujuan gagal (simulasi) | Semua | Sumber tetap ada; operasi dilaporkan gagal |
| MV-03 | Move dalam provider yang sama | Semua | Berhasil; sumber hilang hanya setelah tujuan terverifikasi |
| MV-04 | Move file yang tidak ada | Semua | Error NOT_FOUND; tidak ada yang berubah |
| MV-05 | Move saat remote tujuan offline | Semua | Ditolak; sumber tetap ada; job masuk antrean/paused, bukan diklaim sukses |

### 3.9 Delete

| ID | Kasus | Remote | Harapan |
|---|---|---|---|
| DEL-01 | Delete file test di `NexCloud-Test` | Semua | File hilang dari remote; operasi tercatat di audit log |
| DEL-02 | Delete file yang tidak ada | Semua | Error NOT_FOUND eksplisit |
| DEL-03 | Delete folder kosong di `NexCloud-Test` | Semua | Berhasil |
| DEL-04 | Delete folder tidak kosong | Semua | Ditolak (tanpa recursive delete) atau sesuai perilaku yang diputuskan — didokumentasikan |
| DEL-05 | Delete membutuhkan konfirmasi (aturan aplikasi) | Semua | Tidak ada penghapusan tanpa konfirmasi pada operasi yang memintanya |

### 3.10 Error Handling (lintas operasi)

| ID | Kasus | Harapan |
|---|---|---|
| ERR-01 | Quota provider habis saat upload | Error quota eksplisit; upload ditolak sebelum/saat batas tercapai; tidak ada file parsial yang diklaim sukses |
| ERR-02 | Nama file mengandung karakter tidak valid | Error validasi eksplisit |
| ERR-03 | Path traversal (`../`, path absolut) ke adapter Rclone | Ditolak — sama seperti LocalAdapter (Phase 1) |
| ERR-04 | Operasi pada provider dengan capability tidak didukung | Error eksplisit `unsupported operation`; capability berasal dari implementasi, bukan asumsi |
| ERR-05 | Token OAuth kedaluwarsa di tengah operasi | Refresh otomatis; bila refresh gagal, status AUTH_REQUIRED + error jelas |
| ERR-06 | Jaringan terputus di tengah transfer | Transfer INTERRUPTED/PAUSED; progres tersimpan; resume bila didukung |
| ERR-07 | Nama file duplikat di provider yang sama | Identitas tetap dibedakan (provider object ID berbeda); tidak tertukar |
| ERR-08 | Rclone binary tidak ditemukan saat runtime | Error konfigurasi eksplisit; backend tetap jalan untuk provider lain (LocalAdapter) |

## 4. Acceptance Criteria Phase 2 (dari PRD v1.1.0 §14)

Phase 2 dianggap selesai bila:
1. Setiap provider dapat didaftarkan secara independen (Google Drive multi-akun + MEGA).
2. Status provider akurat (ONLINE/OFFLINE/AUTH_REQUIRED/UNKNOWN).
3. Real file listing bekerja (bukan mock).
4. Real upload dan download bekerja (bukan mock).
5. Error eksplisit dan dapat dipulihkan (tidak ada crash, tidak ada status palsu).
6. Tidak ada kredensial di Git/log/frontend.
7. Semua test di §3 yang relevan lolos dengan hasil asli yang dilaporkan; yang tidak lolos didokumentasikan sebagai limitasi, bukan disembunyikan.

## 5. Perintah Pengujian (diisi saat implementasi)

```bash
# Backend — seluruh suite (termasuk Phase 0–1 yang harus tetap hijau)
cd ~/workspace/nexcloud/apps/api && ~/workspace/.venvs/nexcloud/bin/python -m pytest

# Backend — hanya test provider (nama file menyesuaikan implementasi)
cd ~/workspace/nexcloud/apps/api && ~/workspace/.venvs/nexcloud/bin/python -m pytest tests/test_rclone_providers.py -v

# Verifikasi manual via Rclone (tanpa kredensial di output)
rclone lsd gdrive_personal:NexCloud-Test
rclone lsd gdrive_academic:NexCloud-Test
rclone lsd mega_primary:NexCloud-Test
```

## 6. Hal yang TIDAK diuji di Phase 2

- Routing otomatis/manual (Phase 5).
- Metadata indexing penuh + search (Phase 3).
- Sinkronisasi lanjutan, deduplikasi, replikasi otomatis (di luar MVP / ditolak).
- Enkripsi (ditunda — lihat keputusan owner 6 Nov 2026).
- Kinerja/benchmark beban besar (di luar MVP; upload besar diuji secukupnya di UP-02/DL-02 saja).
