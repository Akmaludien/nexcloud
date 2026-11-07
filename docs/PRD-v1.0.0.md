# NEXCLOUD PERSONAL — PRD v1.0.0 (arsip, digantikan v1.1.0)

- **Versi:** 1.0.0 — **Tanggal:** 6 November 2026 — **Status:** Final — Locked
- **Arsitek:** Akmaludien Ramadhan — **AI:** ChatGPT — **Target:** MVP
- **Status berlaku:** DIGANTIKAN oleh v1.1.0 untuk keputusan arsitektur. Disimpan sebagai arsip karena memuat asal-usul keputusan (storage zones, enkripsi, stack Go).

## 1. Visi Produk
NexCloud Personal adalah aplikasi pengelolaan penyimpanan terdistribusi yang memungkinkan pengguna menggabungkan berbagai penyimpanan gratis ke dalam satu dashboard tunggal. Akses file dari Android, laptop, dan secara aman diakses dari jarak jauh. Target: single user (personal use). Batasan: NexCloud bukan penyedia kapasitas cloud baru — lapisan orkestrasi.

## 2. Keputusan Final Arsitektur (v1.0.0)
| Area | Keputusan |
| Bentuk Aplikasi | Desktop + Web App |
| Penyimpanan Utama | Backblaze B2 (S3 Compatible) — 10 GB gratis, US$6/TB per bulan |
| Infrastruktur | Hybrid Cloud (laptop + layanan cloud gratis) |
| Penyimpanan Lokal | HDD Laptop (1 TB ASUS X441BA) |
| Routing | Hybrid (Automatic + Manual Override) |
| Telegram | Optional (integrasi nanti) |
| Pengembangan | Hybrid (frontend + desktop + hosting) |
| Biaya | 0 Mutlak |
| Keamanan | Kunci tidak pernah keluar dari perangkat, privasi aman |
| Tech Stack | Go (backend) + SQLite (database metadata) + Web Dashboard |

## 3. Teknologi
- **Backend:** Go, Gin/Echo, SQLite.
- **Frontend:** React / Vue, Tailwind CSS, Web Dashboard (PWA).
- **Storage:** file chunking, verifikasi integritas file, BLAKE3 hashing.
- **Desktop:** dua mode — Pendrive dan Installed.
- **Hosting & Remote Access:** Cloudflare Pages (frontend statis), Tailscale (private access), Cloudflare Tunnel (optional).

## 4. Mekanisme Penyimpanan
- **File Chunking:** file dipecah menjadi chunk dengan metadata; setiap chunk disimpan di provider berbeda (opsional).
- **File Identity:** setiap file memiliki ID NexCloud unik (UUID) dan hash.
- **Routing:** otomatis berdasarkan kapasitas dan ketersediaan; pengguna juga bisa memilih provider manual.
- **Enkripsi:** AES-256-GCM untuk enkripsi konten; kunci enkripsi hanya disimpan lokal; semua provider cloud tidak bisa membaca konten file tanpa kunci.
- **Metadata:** disimpan terpusat di database SQLite; audit log mencatat setiap operasi.

## 5. Arsitektur Sistem
Android / Laptop / PC → NexCloud Backend (local) → File Chunking → Routing Engine → Storage Providers (Laptop HDD, B2 Cloud / S3 Storage, Google Drive, MEGA, Telegram).
Komponen: Frontend (Dashboard & File Manager), Backend (Routing & Metadata), Storage Engine (Chunking & Hashing), Security (Enkripsi & Audit Log).

## 6. API Specification (v1.0.0)
POST /api/v1/auth/login; GET /api/v1/dashboard/overview; GET /api/v1/files; GET /api/v1/files/{id}; POST /api/v1/files/upload; GET /api/v1/files/{id}/download; POST /api/v1/providers/connect; GET /api/v1/system/health. (v1.1.0 memperluas daftar ini — lihat PRD-v1.1.0.md §12.)

## 7. Keamanan
- Auth: single-user, sesi dengan cookie aman, enkripsi password Argon2id, tidak ada telemetry.
- Credential: token OAuth tidak pernah dikirim ke frontend; kunci enkripsi disimpan lokal; tidak menyimpan password plaintext; Windows DPAPI dapat digunakan untuk melindungi secrets.
- Enkripsi: AES-256-GCM; kunci dibuat sebelum file diunggah; kunci hilang = file tidak bisa dipulihkan.
- Risiko: jika metadata file tersimpan di penyimpanan eksternal, kunci bisa terekspos.
- Batasan akses: tidak mengekspos Rclone RC; tidak menerima path absolut arbitrer; tidak mengizinkan path traversal.
- Model ancaman: jika seseorang mendapatkan akses ke provider storage, mereka hanya melihat chunk terenkripsi.

## 8. Operasi File
CRUD: upload, download, rename, create folder, delete, copy, move. Pencarian berdasarkan nama, filter berdasarkan provider. Keamanan operasi: tidak menghapus source sebelum verifikasi; verifikasi ukuran dan checksum setelah transfer.

## 9. Antarmuka Pengguna
Dashboard: total storage, kapasitas per provider, provider count, monitoring transfer aktif, status provider online/offline. File browser dengan filter provider, file type, dan status.

## 10. Kebutuhan Sistem
Dashboard: total indexed storage, total usable storage, used storage, available storage, provider count, online/offline provider count, active transfers, recent activity, storage health. Total kapasitas harus dihitung transparan dan tidak boleh menampilkan kuota unknown sebagai kapasitas tersedia. Sidebar: Overview, All Files, Recent, Starred, Transfers, Providers, Trash, Settings. Provider Cards: nama, jenis, kapasitas, used/free, online/offline, last checked, last scan, status quota, health indicator. File Browser: nama, ukuran, modified date, provider source, availability status, file type, starred state. Filter: provider, file type, date, size, availability. Responsive: Desktop, Laptop, Android browser. Native mobile app bukan bagian MVP.

## 11. Storage Zones
- **11.1 Safe Deposit Box** — keamanan maksimal, semua provider, cold storage, archive-only. Opsional Telegram.
- **11.2 Frequent** — media dan file harian, sekitar 6 provider, sekitar 20% dari total file, cache-first.
- **11.3 Quick View** — streaming, sekitar 50% file, semua provider.
- **11.4 Zone Transition Rules** — aturan transisi antar zona (detail di dokumen asli).

Catatan: konsep zones ini TIDAK dipertahankan eksplisit di v1.1.0 (digantikan model distributed + routing + availability). Kalau Akmal mau zones tetap dipakai, itu keputusan yang harus dinyatakan eksplisit sebelum build.

## 12. Metadata dan Database
Tabel Metadata, File Identity, Keamanan Metadata, Offline Cache Metadata (detail di v1.1.0 §7).

## 13. Implementation Roadmap (Phase 0–8)
Sama seperti v1.1.0 §14 (Foundation, Storage Abstraction, Cloud Providers, Metadata and Indexing, File Management, Distributed Routing, Offline and Availability System, Frontend, Security Hardening, Deployment), dengan acceptance criteria per fase.

## 14. Aturan Pengembangan & Protokol
Jangan menggunakan layanan berbayar. Jangan meminta kartu pembayaran. Jangan mengekspos Rclone RC. Jangan menaruh credentials di frontend. Jangan menjalankan arbitrary shell commands. Jangan menghapus sumber sebelum verifikasi. Jangan menganggap unknown quota sebagai unlimited. Jangan melakukan automatic replication. Jangan menganggap file lokal tersedia ketika laptop offline. Jangan menganggap cache metadata sebagai backup file. Jangan menyebut operasi sukses sebelum provider mengonfirmasi hasilnya. (Lengkap di v1.1.0 §18.)

## 15. Pengujian
Unit, Integration, Failure, Security testing seperti di v1.1.0 §15.

## 16. Zero-Cost Policy
NexCloud harus dapat dijalankan tanpa pengeluaran wajib. Tidak boleh bergantung pada: VPS berbayar, domain berbayar, database berbayar, object storage berbayar, API berbayar, subscription wajib, free trial yang otomatis menagih, layanan yang mewajibkan kartu pembayaran sebagai komponen inti. Kapasitas berasal dari: HDD pengguna, kuota gratis Google Drive, kuota gratis MEGA, provider lain yang memenuhi kebijakan Rp0. Tidak boleh mengklaim unlimited storage.

## Tambahan Penting (Final)
Total kapasitas harus dihitung transparan dan tidak boleh menampilkan kuota unknown sebagai kapasitas tersedia. Metadata cache bukan backup file. Jangan mengklaim file lokal tersedia ketika laptop offline. Jangan menganggap unknown quota sebagai unlimited.

## Master Prompt untuk Coding Agent + 7 Risiko Utama + Execution Tracker
Instruksi: membaca PRD, architecture, dan security documents sebelum mengubah file; mengimplementasikan satu phase dalam satu waktu; tidak melewati acceptance criteria; menjalankan test setelah implementasi; melaporkan file yang berubah, dependency baru, dan hasil test sebenarnya; memperbarui dokumentasi; menunggu persetujuan sebelum phase besar berikutnya. 7 risiko utama: kehilangan kunci enkripsi, provider quota, laptop offline, token OAuth kedaluwarsa, verifikasi transfer, metadata stale, keamanan Rclone RC — beserta mitigasinya. Execution Tracker: urutan eksekusi fase 0–9 beserta status dan acceptance per fase.

## Final Decision
Final Locked — Go to Production (per ChatGPT, 6 Nov 2026). Catatan Muse: status "final" ini dari ChatGPT, bukan dari Akmal — keputusan build tetap menunggu acc Akmal per fase.
