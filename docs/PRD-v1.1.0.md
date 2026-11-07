# NEXCLOUD PERSONAL — PRD v1.1.0

- **Versi:** 1.1.0 — **Tanggal:** 6 November 2026
- **Status:** Architecture Decision Updated
- **Produk:** Personal Distributed Storage Aggregator
- **Owner:** Akmaludien Ramadhan
- **Model:** Single-user, private access, zero-cost infrastructure
- **Sumber:** ChatGPT share https://chatgpt.com/share/6aeda6c8-89f4-83ec-a790-ca66175e382b (11 prompt, diambil 6 Nov 2026)
- **Catatan sumber:** File .md TIDAK pernah dibuat ChatGPT (Prompt 11: alat pembuat file tidak tersedia, tidak ada tautan unduhan). Prompt 8 tidak sempat terbaca penuh karena virtualisasi halaman; kesimpulannya sudah terkode di v1.1.0 §2.2, §2.3, §8 dan Handover Part 3.2.

## 1. Ringkasan Produk

NexCloud Personal adalah aplikasi pengelolaan penyimpanan terdistribusi yang mengintegrasikan berbagai layanan penyimpanan gratis ke dalam satu dashboard. Bukan penyedia kapasitas cloud baru — lapisan orkestrasi.

Penyimpanan yang diintegrasikan: HDD laptop/PC pribadi, beberapa akun Google Drive, MEGA, Telegram (opsional, nanti).

Pengguna dapat mengunggah, mengunduh, memindahkan, mencari, mengelola, dan memantau file melalui satu dashboard.

Prinsip: satu antarmuka, banyak storage, satu identitas pengelolaan.

### 1.1 Tujuan Produk
1. Menggabungkan berbagai storage yang telah dimiliki pengguna.
2. Akses file melalui satu dashboard dari perangkat berbeda.
3. Mengoptimalkan kuota gratis setiap provider.
4. Routing penyimpanan otomatis dan manual.
5. Menjadikan HDD laptop sebagai personal remote storage.
6. Storage cloud tetap dapat digunakan ketika laptop offline.
7. Mempertahankan privasi dan kontrol penuh atas data.

### 1.2 Batasan Produk — NexCloud tidak:
- Mengubah kapasitas beberapa akun menjadi satu volume fisik.
- Menjamin kapasitas tanpa batas.
- Menjamin HDD laptop tersedia ketika perangkat mati.
- Menghilangkan batas kuota atau kebijakan provider.
- Menyimpan seluruh file pengguna pada satu server pusat.
- Menjamin file yang hanya punya satu salinan tetap aman ketika provider kehilangan data.

## 2. Keputusan Arsitektur Utama

### 2.1 Storage Strategy: Distributed Storage (final)
Setiap file disimpan pada SATU provider utama yang ditentukan routing engine atau pilihan manual. Tidak ada duplikasi otomatis.

Contoh: Dataset.csv → Laptop HDD; Skripsi.pdf → Google Drive A; Foto.jpg → MEGA; Backup.zip → Google Drive B.

Keuntungan: tidak membuang kuota untuk salinan otomatis, memanfaatkan seluruh kapasitas, routing lebih sederhana, mengurangi biaya transfer/bandwidth, setiap provider tetap independen.

Konsekuensi: ketersediaan file bergantung pada provider asal; file di HDD tidak bisa diakses saat laptop offline; kehilangan akun / kerusakan provider bisa menyebabkan kehilangan akses.

### 2.2 Laptop sebagai First-Class Storage Provider
Laptop adalah storage provider resmi, bukan sekadar mesin pengembangan.
- Direktori HDD yang ditentukan pengguna, diakses via Local Storage Adapter.
- Dapat menerima upload dari perangkat lain ketika backend aktif.
- Dapat menjadi sumber atau tujuan transfer antarprovider.
- Memiliki status online/offline, statistik kapasitas dan kesehatan.
- Tidak memerlukan port publik terbuka.
- Peran: on-demand personal storage.

### 2.3 Offline Behavior: Both (final)
Offline Metadata Cache + Provider Availability Monitoring.

Ketika laptop offline:
1. Metadata terakhir yang berhasil diindeks tetap ditampilkan.
2. Status provider berubah menjadi offline.
3. File lokal tetap muncul dengan penanda offline.
4. Preview, download, rename, delete, dan operasi yang butuh HDD dinonaktifkan.
5. Provider cloud lain tetap dapat digunakan jika backend NexCloud masih tersedia.
6. Perubahan metadata yang belum diverifikasi tidak boleh dianggap keadaan terbaru.

Ketika laptop kembali online: backend memeriksa koneksi, provider health diperbarui, incremental scan, metadata disinkronkan, operasi tertunda dievaluasi kembali, status file diperbarui.

Penting: offline metadata cache BUKAN salinan file. File yang belum diunduh sebelumnya tidak dapat dibuka hanya karena masih tersedia di cache.

### 2.4 Architecture Principles
| Area | Keputusan |
| Storage model | Distributed |
| File replication | Tidak otomatis |
| Metadata source of truth | SQLite |
| File content | Tetap berada pada provider asal |
| Local storage | Laptop HDD |
| Cloud providers | Google Drive, MEGA |
| Storage engine | Rclone |
| Remote access | Tailscale |
| Backend | FastAPI (Python) — lihat KONFLIK di bawah |
| Frontend | React + TypeScript |
| Database | SQLite |
| Deployment | Local backend + static frontend |
| Cost target | Rp0 |

**KONFLIK YANG HARUS DIPUTUSKAN SEBELUM BUILD:** PRD v1.0.0 memakai backend **Go (Gin/Echo)**. PRD v1.1.0 + Handover memakai backend **Python FastAPI**. Handover (dokumen terbaru, v1.0 / arsitektur v1.1.0) adalah acuan yang berlaku — FastAPI — kecuali Akmal memutuskan lain.

## 3. Arsitektur Sistem

### 3.2 Application Layer
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, shadcn/ui, TanStack Query, Zustand. Tanggung jawab: Dashboard, File browser, Provider management, Transfer management, Search, Storage monitoring, Authentication interface.
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, SQLite, Alembic, Asyncio background workers. Tanggung jawab: Authentication, Storage orchestration, File operations, Routing, Metadata indexing, Transfer jobs, Provider health, Audit logs.
- **Storage Engine:** Rclone sebagai mesin integrasi provider (Local Backend, Google Drive Backend, MEGA Backend, Rclone Crypt untuk enkripsi client-side opsional). Rclone BUKAN database metadata utama, Rclone Union BUKAN fondasi identitas file. NexCloud mengelola identitas file dan kebijakan routing sendiri.

## 4. Storage Provider Architecture

### 4.1 Common Adapter Interface
Semua provider mengikuti interface yang sama (`StorageAdapter` dengan `connect`, `disconnect`, dst.). Setiap adapter mendeklarasikan capabilities (`supports_upload`, `supports_download`, `supports_move`, dst.) — capability harus berasal dari implementasi provider, bukan asumsi.

### 4.2 Local HDD Adapter
Root directory terkonfigurasi (contoh: `LOCAL_STORAGE_ENABLED=true`, `LOCAL_STORAGE_ROOT=D:/NexCloudStorage`, `LOCAL_STORAGE_NAME=My Laptop HDD`). Membatasi seluruh operasi pada direktori tersebut, melindungi dari path traversal dan symbolic-link escape, memantau disk usage, mendeteksi perubahan file, mendukung upload/download dan file besar via streaming. Backend tidak boleh menerima path absolut arbitrer dari browser.

### 4.3 Google Drive Adapter
Multi-account, named remotes (contoh: `gdrive_personal`, `gdrive_academic`, `gdrive_archive`), OAuth, upload/download, folder management, quota monitoring jika tersedia, provider health. Setiap akun identitas provider tersendiri. Hanya akun yang dimiliki / diotorisasi sah yang dapat diintegrasikan.

### 4.4 MEGA Adapter
Upload, download, file listing, folder management, quota monitoring jika didukung, provider health. Implementasi mengikuti kondisi dukungan backend Rclone yang dipakai saat pengembangan.

### 4.5 Telegram Adapter
Di luar MVP. Integrasi masa depan hanya bot dan channel yang dikelola/diotrorisasi pengguna. Telegram bukan filesystem universal dan tidak boleh diperlakukan sebagai penyimpanan permanen tanpa batasan.

## 5. Storage Routing Engine
- Mode: Automatic (default) dan Manual (pengguna menentukan provider per upload).
- Faktor routing: available capacity, provider health, availability, upload eligibility, maximum file size, priority, latency/reliability penalty, read-only status, user-defined exclusion, free quota information.
- Nilai quota yang tidak diketahui diperlakukan sebagai unknown, bukan unlimited.
- Aturan: provider offline tidak dapat menerima upload; provider read-only tidak dapat dipilih sebagai tujuan; provider dengan kapasitas tidak diketahui tidak boleh dianggap aman untuk upload otomatis; provider mendekati batas kapasitas dapat diberi penalti; pengguna dapat mengunci lokasi upload manual; setiap keputusan routing dicatat di audit log; tidak ada perpindahan file otomatis tanpa instruksi pengguna.

## 6. Unified File Management
- **File Identity:** setiap file punya internal ID NexCloud unik (UUID). Identitas = NexCloud internal ID + Provider ID + Provider Object ID + Parent folder ID + Provider-specific path + metadata. Nama file BUKAN identitas unik.
- **Operasi:** Upload, Download, Rename, Create folder, Delete, Copy, Move, Search, Starred, Recent files, Provider-specific filtering.
- **Cross-Provider Move Safety:** validasi sumber → validasi tujuan → periksa kapasitas tujuan → mulai copy → verifikasi ukuran dan checksum jika tersedia → tandai transfer verified → minta konfirmasi pengguna untuk penghapusan sumber → hapus sumber hanya setelah verifikasi berhasil. Tidak boleh menghapus sumber sebelum salinan tujuan terverifikasi.
- **Offline Operation Rules:** file tetap terlihat dari metadata terakhir; operasi yang butuh provider tersebut tidak dapat dijalankan; UI menampilkan status unavailable; transfer yang butuh provider offline masuk antrean/paused; sistem tidak boleh menganggap operasi berhasil hanya karena job telah dibuat.

## 7. Metadata and Database
SQLite adalah source of truth untuk metadata. Database tidak menyimpan isi file cloud.

Tabel: `providers` (id, name, type, remote_name, status, last_health_check, total_bytes, used_bytes, free_bytes, quota_status, priority, enabled, created_at, updated_at), `files` (id, provider_id, provider_object_id, parent_id, name, path, mime_type, size_bytes, checksum, modified_at, indexed_at, availability_status, is_starred, deleted_at), `folders`, `transfers` (id, source/destination provider/file id, transfer_type, status, bytes_transferred, total_bytes, verification_status, error_message, created_at, updated_at), `jobs`, `audit_logs`, `settings`, `sessions`.

Offline Cache Metadata — bedakan metadata valid vs snapshot terakhir. Field tambahan: `last_seen_online`, `last_successful_scan`, `last_indexed_at`, `provider_status`, `metadata_freshness`, `availability_status`. Status metadata: Fresh / Stale / Unknown. Status file: Available / Offline / Unverified / Missing / Pending transfer. Metadata stale tidak boleh dianggap bukti file masih tersedia.

## 8. Offline-First Behavior
- **Skenario A (laptop offline, cloud online):** NexCloud tetap dapat digunakan jika backend masih berjalan; Google Drive dan MEGA tetap dapat diakses; file lokal muncul ditandai Offline; operasi terhadap file lokal dinonaktifkan.
- **Skenario B (laptop online, internet tersedia):** semua provider dapat digunakan; HDD dapat menerima upload dan menjadi sumber transfer; health monitoring aktif.
- **Skenario C (laptop sleep/shutdown):** backend laptop tidak tersedia; Tailscale tidak dapat mengakses backend yang mati; file lokal tidak dapat diakses; cloud provider lain hanya dapat digunakan jika ada backend alternatif yang masih berjalan.
- **Skenario D (koneksi terputus saat transfer):** transfer ditandai Interrupted/Paused; progres yang dapat dipercaya disimpan; resume jika provider mendukung; jika tidak, mulai ulang dengan aman; file parsial tidak boleh ditampilkan sebagai file final tervalidasi.
- **Local Metadata Cache:** frontend dan backend dapat menyimpan metadata terakhir untuk tampilan offline. Cache hanya referensi tampilan. Cache tidak boleh menyimpan kredensial provider atau token OAuth secara terbuka.

## 9. Network and Remote Access
- **Tailscale:** koneksi privat antara perangkat dan laptop host. Backend hanya mendengarkan alamat interface yang diperlukan; akses backend dibatasi via private network; Rclone RC hanya bind ke localhost; tidak ada port Rclone RC yang diekspos; tidak membuka SMB/direktori HDD langsung ke internet; Firewall Windows harus dikonfigurasi; authentication NexCloud tetap wajib meski pakai Tailscale.
- **Hosting Model:** Cloudflare Pages Free dapat digunakan untuk frontend statis. Backend tetap berjalan di laptop. Konsekuensi: frontend dapat diakses ketika laptop mati; operasi file membutuhkan backend aktif; dashboard mungkin menampilkan status backend unavailable; Cloudflare Pages tidak menjalankan Rclone atau menyimpan SQLite backend. Tidak menggunakan VPS berbayar, database berbayar, atau layanan trial yang berpotensi menagih otomatis.

## 10. Security Architecture
- **Authentication:** single-user, Argon2id password hashing, secure session cookies, CSRF protection, session expiration, rate limiting, login attempt monitoring.
- **Credential Management:** token OAuth tidak pernah dikirim ke frontend; tidak menyimpan password provider dalam plaintext; gunakan OS-protected credential storage jika memungkinkan; Windows DPAPI dapat digunakan untuk melindungi secrets; konfigurasi Rclone harus memiliki permission ketat; tidak mencatat token/password di log.
- **Encryption:** Rclone Crypt dapat digunakan sebagai opsi enkripsi konten dan nama file sebelum diunggah ke provider cloud. Ukuran file dan sebagian metadata masih dapat terlihat. Kehilangan encryption key membuat file tidak dapat dipulihkan. Encryption password dan salt harus punya backup aman. Encryption tidak boleh diaktifkan otomatis tanpa konfigurasi dan pemahaman pengguna.
  - Catatan v1.0.0: AES-256-GCM untuk enkripsi konten, kunci hanya disimpan lokal, kunci hilang = file tidak bisa dipulihkan.
- **Security Restrictions:** tidak menjalankan arbitrary shell command dari browser; tidak mengekspos Rclone RC; tidak menerima path absolut arbitrer; tidak mengizinkan path traversal; tidak menampilkan credentials pada API response; tidak menggunakan telemetry secara default; tidak menggunakan public sharing dalam MVP.

## 11. User Interface
- **Dashboard:** total indexed storage, total usable storage, used storage, available storage, provider count, online/offline provider count, active transfers, recent activity, storage health. Total kapasitas harus dihitung transparan dan tidak boleh menampilkan kuota unknown sebagai kapasitas tersedia.
- **Sidebar:** Overview, All Files, Recent, Starred, Transfers, Providers, Trash, Settings.
- **Provider Cards:** nama, jenis, kapasitas, used/free, online/offline, last checked, last scan, status quota, health indicator.
- **File Browser:** nama, ukuran, modified date, provider source, availability status, file type, starred state. Filter: provider, file type, date, size, availability.
- **Responsive:** nyaman di Desktop, Laptop, Android browser. Native mobile app bukan bagian MVP.

## 12. API Specification — Prefix `/api/v1`
- Auth: POST /auth/login, POST /auth/logout, GET /auth/session, POST /auth/change-password
- Dashboard: GET /dashboard/overview, GET /dashboard/activity
- Providers: GET /providers, POST /providers, GET /providers/{id}, PATCH /providers/{id}, DELETE /providers/{id}, POST /providers/{id}/connect, POST /providers/{id}/disconnect, POST /providers/{id}/health-check, POST /providers/{id}/refresh-quota, POST /providers/{id}/scan
- Files: GET /files, GET /files/{id}, POST /files/upload, GET /files/{id}/download, POST /files/folders, PATCH /files/{id}, POST /files/{id}/copy, POST /files/{id}/move, DELETE /files/{id}
- Transfers: GET /transfers, GET /transfers/{id}, POST /transfers, POST /transfers/{id}/cancel, POST /transfers/{id}/retry
- Search: GET /search, POST /search/reindex
- System: GET /system/health, GET /system/version, GET /system/capabilities
- Offline/Availability: GET /providers/{id}/availability, GET /system/metadata-status, POST /providers/{id}/reconcile
- Semua endpoint harus memvalidasi akses, input, capabilities, dan status provider. Transfer file besar harus streaming/multipart, bukan membaca seluruh file ke memori.

## 13. MVP Scope
**Included (24):** single-user auth; Local HDD adapter; Google Drive adapter; multiple Google Drive accounts; MEGA adapter; provider health monitoring; provider capacity monitoring; unified file browser; provider source identification; upload dan download; rename dan create folder; delete dengan konfirmasi; cross-provider copy; cross-provider move yang aman; automatic dan manual routing; SQLite metadata indexing; offline metadata cache; provider availability status; background transfer management; transfer retry; filename search; audit logs; Tailscale private access; basic security hardening.

**Excluded:** Telegram storage; AI semantic search; automatic file replication; multi-user support; public file sharing; native mobile app; advanced synchronization; deduplication; automatic deletion policies; paid hosting; public Rclone RC access.

## 14. Implementation Roadmap (Phase 0–9)
- **Phase 0 Foundation:** repository inspection, frontend scaffold, backend scaffold, SQLite init, environment config, health endpoint, testing framework, README, security docs, implementation-status docs. Acceptance: frontend dan backend dapat dijalankan secara lokal.
- **Phase 1 Storage Abstraction:** Common StorageAdapter, provider registry, LocalAdapter, RcloneAdapter, provider capabilities, health monitoring, path normalization, error handling. Acceptance: Local HDD dapat digunakan via adapter dan seluruh operasi dasar memiliki pengujian.
- **Phase 2 Cloud Providers:** Google Drive, multiple named Google remotes, MEGA, OAuth dan credential protection, provider capacity detection, provider health status. Acceptance: semua provider dapat didaftarkan dan diuji memakai akun pengujian.
- **Phase 3 Metadata and Indexing:** SQLite metadata model, file identity, provider-specific object mapping, full scan, incremental scan, metadata freshness, search index, offline metadata cache. Acceptance: file dari seluruh provider dapat ditemukan melalui satu indeks tanpa menghilangkan identitas sumbernya.
- **Phase 4 File Management:** upload, download, folder management, rename, delete, copy, cross-provider move, verification, transfer history. Acceptance: CRUD berjalan benar dan tidak menghapus sumber sebelum verifikasi tujuan.
- **Phase 5 Distributed Routing:** automatic routing, manual provider selection, capacity-aware selection, provider availability checks, priority config, routing logs, no eligible provider handling. Acceptance: setiap upload punya keputusan provider yang dapat dijelaskan dan diverifikasi.
- **Phase 6 Offline and Availability System:** provider online/offline detection, metadata cache, stale metadata labeling, local provider reconnection, incremental reconciliation, interrupted transfer handling, resume capability detection, backend unavailable state. Acceptance: laptop dapat offline tanpa mengganggu operasi provider cloud lain yang masih tersedia.
- **Phase 7 Frontend:** dashboard, file manager, provider management, transfer manager, search, storage statistics, offline state indicators, responsive layout. Acceptance: seluruh fungsi MVP dapat digunakan melalui browser desktop dan Android.
- **Phase 8 Security Hardening:** authentication audit, credential protection, CSRF, CORS, path traversal, command injection, session handling, Rclone RC isolation, secret leakage testing. Acceptance: seluruh pengujian keamanan utama berhasil.
- **Phase 9 Deployment:** Windows setup, backend startup script, Rclone config, Tailscale private access, Cloudflare Pages frontend, backup database, restore procedure, operational docs. Acceptance: NexCloud dapat diakses dari perangkat pribadi melalui jaringan privat ketika backend laptop aktif.

## 15. Testing Strategy
- **Unit:** routing decisions, file identity, path normalization, provider capability, metadata freshness, credential handling, offline status, upload validation.
- **Integration:** Local HDD, Google Drive, multiple Google accounts, MEGA, cross-provider copy/move, quota refresh, reconnection.
- **Failure:** laptop shutdown, network disconnection, provider auth expired, quota exceeded, interrupted upload/download, duplicate filenames, metadata stale, database restart, partial transfer.
- **Security:** unauthorized access, CSRF, CORS, path traversal, command injection, token exposure, session hijacking, Rclone RC exposure, local directory escape.
- Gunakan akun dan file pengujian yang dapat dibuang, bukan file utama pengguna.

## 16. Zero-Cost Policy
NexCloud harus dapat dijalankan tanpa pengeluaran wajib. Tidak boleh bergantung pada: VPS berbayar, domain berbayar, database berbayar, object storage berbayar, API berbayar, subscription wajib, free trial yang otomatis menagih, layanan yang mewajibkan kartu pembayaran sebagai komponen inti. Kapasitas yang dapat dimanfaatkan berasal dari: HDD pengguna, kuota gratis Google Drive, kuota gratis MEGA, provider lain yang kelak ditambahkan dan memenuhi kebijakan Rp0. Tidak boleh mengklaim unlimited storage.

## 17. Repository Structure
`nexcloud/ ├── apps/ │ ├── web/ │ └── api/ ├── core/ │ ├── storage/ │ │ ├── adapters/ │ │ ...` (struktur lengkap di Handover Part 4.3).

## 18. Coding Agent Instructions
Coding agent harus: membaca PRD, architecture, dan security documents; memeriksa repository sebelum mengubah file; mengimplementasikan satu phase dalam satu waktu; tidak melewati acceptance criteria; menjalankan test setelah implementasi; melaporkan file yang berubah; melaporkan dependency baru; melaporkan hasil test sebenarnya; memperbarui dokumentasi; menunggu persetujuan sebelum phase besar berikutnya.

**Non-Negotiable Rules:** jangan menggunakan layanan berbayar; jangan meminta kartu pembayaran; jangan mengekspos Rclone RC; jangan menaruh credentials di frontend; jangan menjalankan arbitrary shell commands; jangan menghapus sumber sebelum verifikasi; jangan menganggap unknown quota sebagai unlimited; jangan melakukan automatic replication; jangan menganggap file lokal tersedia ketika laptop offline; jangan menganggap cache metadata sebagai backup file; jangan menyebut operasi sukses sebelum provider mengonfirmasi hasilnya.

**Phase 0 Initial Task:** inspect repository, report implementation plan, create frontend scaffold, create backend scaffold, initialize SQLite, implement health endpoint, add environment template, add .gitignore, add basic tests, create README, create docs/implementation-status.md. Jangan mengimplementasikan provider operations pada Phase 0.

## 19. Success Criteria (MVP)
Minimal tiga jenis storage terintegrasi (Local HDD, Google Drive, MEGA); beberapa akun Google Drive dapat dikelola independen; file dari seluruh provider muncul dalam satu antarmuka; file identity tidak tertukar ketika nama sama; upload dapat memakai automatic maupun manual routing; file dapat dipindahkan secara aman antarprovider; status provider online/offline dapat ditampilkan; metadata terakhir tetap terlihat ketika provider offline; provider cloud tetap beroperasi saat laptop offline selama backend tersedia dari host lain/mekanisme alternatif; laptop dapat diakses melalui koneksi privat ketika aktif; tidak ada ketergantungan wajib pada layanan berbayar; seluruh operasi sensitif memiliki validasi dan audit trail.

## 20. Future Roadmap
Setelah MVP stabil: Telegram optional adapter, WebDAV, S3-compatible providers, additional local devices, more advanced caching, optional user-controlled replication, checksum verification, advanced storage analytics, AI-assisted file organization, semantic search, native mobile client. Fitur masa depan tidak boleh mengorbankan prinsip keamanan, privasi, dan zero-cost.

## 21. Final Architecture Decisions
| Decision | Final |
| Product | NexCloud Personal |
| Architecture | Modular monolith |
| Storage model | Distributed |
| Automatic replication | No |
| Laptop role | First-class local provider |
| Laptop availability | On-demand |
| Offline behavior | Metadata cache + provider monitoring |
| Cloud provider | Google Drive + MEGA |
| Storage engine | Rclone |
| Backend | FastAPI |
| Frontend | React + TypeScript |
| Metadata database | SQLite |
| Remote access | Tailscale |
| Frontend hosting | Cloudflare Pages Free |
| Cost | Rp0 target |
| User model | Single-user |
| MVP deployment | Windows laptop host |

Core philosophy: NexCloud tidak berusaha membuat satu cloud besar dari banyak provider. NexCloud membuat banyak storage dikelola melalui satu dashboard. Satu dashboard. Banyak sumber penyimpanan. Identitas file yang konsisten. Kontrol penuh di tangan pengguna.

**Tiga perubahan terpenting (v1.0.0 → v1.1.0):** (1) Provider availability terpisah dari metadata freshness — file bisa terlihat tetapi belum tentu tersedia. (2) Backend availability menjadi dependency utama — cache di frontend tidak otomatis membuat aplikasi tetap berfungsi ketika backend mati. (3) Distributed bukan backup — karena satu file hanya berada di satu provider, beri peringatan kepada pengguna tentang risiko kehilangan file.

**Action items:** perbarui docs/PRD.md dengan v1.1.0; perbarui docs/architecture.md (provider availability dan metadata cache); tambahkan availability_status dan metadata_freshness pada model data; implementasikan LocalAdapter terlebih dahulu; baru kemudian integrasikan Google Drive dan MEGA; uji skenario laptop offline sebelum membangun fitur routing otomatis. Jangan mulai Telegram atau AI search sebelum seluruh MVP stabil.
