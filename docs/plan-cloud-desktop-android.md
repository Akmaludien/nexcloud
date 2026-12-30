# NexCloud — Rencana Cloud + Desktop + Android

Status: DI-ACC pemilik 29 Desember 2026. Fase A TERBUKTI jalan 30 Des 2026:
login, pairing perangkat, CORS bucket, tes server ke B2 (PUT+GET presigned),
dan upload file asli `am.jpg` 175.577 byte ke bucket privat `nexcloud-joko`
(us-east-005) selesai dan tercatat aktif di D1. Catatan lapangan: Workers
membatasi PBKDF2 maksimal 100.000 iterasi; deploy ulang wajib
`keep_bindings` supaya secret tidak terhapus; versi hasil edit secret di
dashboard harus diaktifkan manual lewat API deployments; B2_KEY_ID harus
keyID application key biasa khusus bucket (25 karakter), Master Application
Key (keyID 12 karakter = account ID) ditolak upload S3. Fase B di-acc dan
dibangun 30 Des 2026: aplikasi Tauri v2 di `apps/desktop/` (login pairing,
kuota, daftar file, upload drag-drop multipart, download, trash), frontend
ter-build 227 KB, binary Linux release 4,4 MB ter-build dan jalan di VM.
Installer Windows menunggu jalur build: repo ini belum punya remote Git,
workflow GitHub Actions sudah disiapkan di
`.github/workflows/desktop-windows.yml`.
Tanggal: 29 Desember 2026.

## 1. Tujuan

NexCloud naik kelas dari aplikasi localhost menjadi cloud pribadi beneran:

- File bisa diakses dari mana saja, bukan hanya saat laptop menyala.
- Dua klien resmi: desktop (Windows) dan Android.
- Tetap Rp0 mutlak: tanpa layanan berbayar, tanpa kartu kredit/PayPal.
- Target kapasitas jangka panjang di atas 100 GB lewat agregator provider
  gratisan, bertahap. Yang selalu online sejak awal sekitar 25 GB.

## 2. Keputusan pemilik (29 Des 2026)

1. Server cloud memakai Cloudflare Workers.
2. Storage R2 DITOLAK: aktivasi R2 wajib kartu/PayPal walau tier gratis, dan
   Cloudflare tidak punya batas belanja keras. Melanggar aturan Rp0 tanpa
   kartu.
3. Storage pengganti: Backblaze B2 (bucket privat). 10 GB pertama gratis
   selamanya, daftar tanpa kartu, kompatibel S3, download gratis sampai 3x
   rata-rata data tersimpan dan gratis tanpa batas lewat Cloudflare sebagai
   partner CDN. Bucket publik tidak dipakai (butuh riwayat pembayaran).
4. Klien desktop dan Android dibangun sebagai aplikasi native ringan,
   bukan webview pembungkus situs.

Keputusan lama yang tetap berlaku: enkripsi ditunda dan tidak boleh diklaim,
satu file = satu provider tanpa replikasi, domain publik tidak memakai nama
pemilik, Local Storage Root `D:\NexCloudStorage` tidak dibuat diam-diam,
tidak ada password/token di chat, file, atau log.

Catatan perubahan arah: rencana ini menggantikan asumsi lama "backend
FastAPI di laptop + Tailscale" sebagai jalur utama. FastAPI yang sudah jadi
(v0.8.0) tidak dibuang: logika dan skema metadatanya jadi acuan migrasi, dan
node desktop tetap memakai Rclone untuk provider bulk. PRD lama tidak diubah
oleh dokumen ini; perubahan resmi menunggu acc rencana ini.

## 3. Arsitektur

```
Android (Kotlin Compose) ──┐
Desktop (Tauri + React) ───┼─ HTTPS ─> Cloudflare Worker (API)
Web dashboard (React) ─────┘              │
                                          ├─ D1 (metadata, katalog, sesi)
                                          └─ tanda tangan URL upload/download
Klien ── upload/download langsung (presigned, multipart) ──> Backblaze B2
Worker ── Google Drive API (OAuth) ──> Google Drive 15 GB
Node desktop (Rclone) ──> MEGA / provider bulk / HDD (saat laptop online)
```

Prinsip kunci: file TIDAK melewati Worker. Worker hanya mengurus login,
pairing perangkat, metadata, dan menandatangani URL. Klien transfer langsung
ke storage. Ini yang membuat tier gratis Workers cukup: 100.000 request per
hari, CPU 10 ms per request. D1 gratis 5 GB, jauh di atas kebutuhan katalog.

### Komponen

| Komponen | Teknologi | Peran |
|---|---|---|
| API cloud | Cloudflare Workers (TypeScript, Hono) | Auth, pairing, metadata, presign |
| Database | Cloudflare D1 (SQLite) | Katalog file, provider, perangkat, sesi, antrean |
| Storage panas | Backblaze B2 privat 10 GB | File kecil dan terbaru, selalu online |
| Storage cloud kedua | Google Drive via API 15 GB | Selalu online, diakses Worker |
| Storage bulk | MEGA + HDD via Rclone di node desktop | Kapasitas besar, online saat laptop hidup |
| Desktop | Tauri v2 + frontend React yang sudah ada | Browse, upload, sinkron folder |
| Android | Kotlin + Jetpack Compose | Browse, upload, backup foto otomatis |
| Mesin bersama | Crate Rust `nexcloud-core` | Chunking, hash BLAKE3, antrean, resume |

Mesin Rust dipakai bersama oleh Tauri (langsung) dan Android (via JNI /
UniFFI). UI Android tetap Kotlin native supaya notifikasi, izin, file
picker, dan backup latar berperilaku benar. UI desktop memakai ulang React
yang sudah jadi di dalam Tauri.

## 4. Kapasitas dan batas Rp0

| Sumber | Gratis | Selalu online | Syarat |
|---|---|---|---|
| Backblaze B2 | 10 GB | Ya | Tanpa kartu, bucket privat |
| Google Drive | 15 GB | Ya | Akun Google, OAuth |
| MEGA | 20 GB | Tidak, via node desktop | Akun MEGA |
| Provider gratisan lain | total riset lama 85–120 GB | Tidak | Bertahap, per provider |
| HDD laptop | sesuai disk | Tidak | Node desktop |

Pengaman anti-tagihan (wajib, bukan opsional):

1. Kuota aplikasi: upload ke B2 berhenti di 9,5 GB.
2. Batas harian (data caps) di dashboard B2 untuk storage dan transaksi.
3. Tanpa kartu terdaftar di semua layanan, tidak ada yang bisa ditagih.
4. Worker menolak presign bila kuota provider tujuan penuh.

## 5. Keamanan

- Login satu pengguna: password di-hash Argon2id di sisi server (atau
  PBKDF2 bila CPU 10 ms Workers tidak cukup, diputuskan saat implementasi
  dengan bukti ukur, bukan tebakan).
- Pairing perangkat: desktop/Android menampilkan kode pairing sekali pakai;
  server menerbitkan token perangkat yang bisa dicabut per perangkat.
- Token perangkat disimpan di keystore Android / credential manager Windows,
  tidak pernah di file polos.
- URL presigned berumur pendek (menit), hanya untuk satu objek dan satu
  operasi.
- Kredensial B2 dan refresh token Google hanya ada sebagai secret Worker,
  tidak pernah dikirim ke klien, tidak masuk repo.
- Enkripsi file tetap DITUNDA. Tidak ada klaim end-to-end. File di provider
  bisa dibaca provider. Ini dicatat jujur di UI.
- Satu file = satu provider tanpa replikasi itu rapuh: provider tumbang,
  file hilang. File penting butuh salinan kedua manual. Peringatan ini
  tampil di dashboard, bukan disembunyikan.

## 6. Model data (D1)

Turunan skema SQLite yang sudah ada, disederhanakan untuk cloud:

- `devices`: id, nama, platform, token hash, terakhir aktif, dicabut atau
  tidak.
- `providers`: id, jenis (b2/drive/mega/local), kuota, terpakai, status.
- `files`: id, nama, folder, ukuran, hash BLAKE3, provider, kunci objek,
  dibuat/diubah, status (aktif/trash).
- `uploads`: id, file, provider, upload id multipart, bagian selesai,
  kedaluwarsa. Untuk resume lintas perangkat.
- `audit_logs`: aksi penting (login, pairing, hapus, cabut perangkat).

## 7. API (garis besar)

- `POST /auth/login`, `POST /auth/pair` (kode pairing), `DELETE /devices/:id`
- `GET /files?folder=`, `GET /files/:id`, `DELETE /files/:id` (ke trash)
- `POST /uploads` (minta presign multipart), `POST /uploads/:id/complete`,
  `DELETE /uploads/:id` (batal)
- `GET /files/:id/download` (presign download umur pendek)
- `GET /providers` (kuota dan pemakaian asli, bukan angka palsu)
- `GET /health`

Semua endpoint selain login dan health wajib token perangkat.

## 8. Fase pengerjaan dan gerbang acc

Setiap fase berhenti di gerbangnya. Acc satu fase bukan acc fase berikutnya.
Fase yang butuh akun/kredensial pemilik hanya jalan setelah acc eksplisit,
dan pembuatan akun dilakukan pemilik sendiri.

### Fase A — Fondasi cloud (MVP server)
Worker + D1 + B2 privat. Login, pairing, katalog, upload/download presigned
multipart dengan resume, kuota 9,5 GB, trash.
Bukti selesai: tes otomatis API lolos; upload file besar dari curl/klien uji
putus di tengah lalu resume berhasil; kuota menolak upload saat penuh.
Butuh dari pemilik: akun Cloudflare (sudah ada), akun Backblaze B2 baru
(dibuat pemilik, tanpa kartu), acc deploy.

### Fase B — Desktop Tauri
Frontend React yang ada dibungkus Tauri. Login pairing, browse, upload
drag-drop, download, indikator kuota asli. Sinkron folder menyusul setelah
browse/upload terbukti di laptop pemilik (Asus X441BA, Windows 10).
Bukti selesai: installer jalan di laptop pemilik, RAM terukur dilaporkan
apa adanya.

### Fase C — Android MVP
Kotlin Compose: pairing, browse, upload manual, download, buka file.
Backup foto otomatis (MediaStore + WorkManager, hanya Wi-Fi dan saat
charging sebagai default) masuk setelah MVP manual terbukti.
Bukti selesai: APK terpasang di HP pemilik, upload foto asli berhasil,
antrean latar jalan saat aplikasi ditutup.

### Fase D — Mesin Rust bersama
Ekstrak chunking, hash, antrean, dan resume ke `nexcloud-core`. Desktop
memakai langsung, Android via UniFFI. Fase ini boleh maju lebih awal bila
duplikasi logika mulai terasa, tapi tidak memblokir MVP.
Bukti selesai: tes crate lolos; kedua klien memakai versi core yang sama.

### Fase E — Provider kedua selalu online: Google Drive
OAuth Google, Worker mengakses Drive API, routing file ke Drive bila B2
penuh atau file besar. Ini menyelesaikan Phase 2 lama untuk Drive, tapi
lewat API langsung, bukan Rclone, supaya tetap online tanpa laptop.
Butuh dari pemilik: akun Google untuk NexCloud dan acc OAuth.

### Fase F — Bulk dan node desktop
Node desktop menjalankan Rclone untuk MEGA dan HDD, mendaftarkan katalognya
ke Worker. File bulk terlihat dari Android dengan status jujur: "tersedia"
atau "node offline". Download bulk hanya saat node online.
Butuh dari pemilik: akun MEGA dan acc Phase 2 lama.

### Fase G — Kematangan
Versi file, trash dengan retensi, backup metadata D1 berkala ke B2,
peringatan kuota, halaman status provider. Enkripsi hanya dibahas ulang
bila pemilik memintanya secara eksplisit.

## 9. Risiko yang diakui di depan

1. Tier gratis bisa berubah. Mitigasi: metadata bisa diekspor, file di B2
   dan Drive tetap bisa diambil manual tanpa NexCloud.
2. CPU Workers gratis 10 ms per request itu sempit. Mitigasi: Worker hanya
   metadata dan presign; hashing dan chunking di klien.
3. B2 gratis hanya 10 GB. Tanpa Fase E dan F, ini cloud kecil. Rencana ini
   tidak menjanjikan 100 GB selalu online dengan Rp0, karena itu tidak ada.
4. Satu file satu provider tanpa replikasi: kehilangan provider berarti
   kehilangan file. Diterima pemilik sejak keputusan lama, diperingatkan
   terus di UI.
5. Android background upload dibatasi sistem. WorkManager adalah jalan
   resminya; backup foto tidak dijamin instan.

## 10. Yang tidak dikerjakan rencana ini

- Tidak membuat akun apa pun atas nama pemilik.
- Tidak deploy sebelum acc Fase A.
- Tidak mengubah PRD lama.
- Tidak menambah provider berbayar atau yang butuh kartu, selamanya,
  kecuali pemilik mengubah aturan Rp0 secara eksplisit.
- Tidak mengklaim enkripsi, replikasi, atau kapasitas yang belum terbukti.
