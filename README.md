# NexCloud Personal

Personal Distributed Storage Aggregator — satu dashboard untuk HDD laptop, beberapa akun Google Drive, MEGA (Telegram opsional nanti). Single-user, Rp0 wajib, privasi penuh.

## Status — 6 Nov 2026

**Phase 0 SELESAI. Phase 1 SELESAI** (storage abstraction). **Phase 3
SELESAI** (metadata & indexing — lihat `docs/implementation-status.md`
§12; dikerjakan sebelum Phase 2 atas permintaan Akmal karena tidak
butuh akun cloud). **Phase 4 SELESAI** (file management, local only —
lihat `docs/implementation-status.md` §14; dikerjakan atas arahan
Akmal 6 Nov 18:09 "lanjut sampe selesai, lewati akun"). **Phase 5
SELESAI** (distributed routing — lihat `docs/implementation-status.md`
§15; dikerjakan atas arahan yang sama). **Phase 6 SELESAI** (offline
system — lihat `docs/implementation-status.md` §16; dikerjakan atas
arahan yang sama). **Phase 7 SELESAI** (frontend — lihat
`docs/implementation-status.md` §17; dikerjakan atas arahan yang
sama). **Phase 8 SELESAI** (authentication & security hardening —
lihat `docs/implementation-status.md` §19; dikerjakan atas arahan
yang sama). Backend FastAPI + SQLite dan
frontend React + Vite sudah jalan lokal; test hijau (pytest 158/158,
vitest 38/38, build sukses). Dashboard, file manager (browse, upload,
download, rename, move/copy, delete berkonfirmasi, buat folder),
search + reindex, provider management (health-check + reconcile),
transfer manager (retry/cancel), dan settings routing tersedia lewat
UI — semua dari API live, tanpa data palsu; provider offline
ditandai jelas (metadata stale ≠ file tersedia). Scan + filename
search bekerja via API
(`GET /api/v1/search`, `POST /api/v1/search/reindex`); file CRUD
bekerja via API (`GET/POST /api/v1/files`, upload/download/rename/
copy/move/delete, `GET /api/v1/transfers`) — local only, copy/move
antarprovider ditolak sampai Phase 2. Upload tanpa `provider_id`
kini di-routing otomatis (manual override via `provider_id`
eksplisit); keputusan routing + aturan routing tersedia via
`GET /api/v1/routing/decision` dan `GET/POST /api/v1/routing/rules`.
Provider offline terdeteksi via health check (periodik tiap 300 dtk
+ on-demand + startup); metadata tetap dibaca dengan penanda stale,
tulis ke provider offline ditolak 503, reconnect menjalankan
rekonsiliasi incremental (`POST /providers/{id}/reconcile`); transfer
terputus dicatat interrupted (bukan completed) dan bisa di-retry
(`POST /transfers/{id}/retry`) atau dibatalkan
(`POST /transfers/{id}/cancel`).
**Phase 8 SELESAI** (authentication & security hardening — lihat
`docs/implementation-status.md` §19; dikerjakan atas arahan yang
sama). Autentikasi single-user: password Argon2id (hash di tabel
`settings`, minimal 12 karakter, setup sekali pakai
`POST /auth/setup`), sesi token acak (hanya SHA-256 disimpan,
7 hari, cookie HttpOnly + SameSite=Lax, juga Bearer), CSRF
double-submit, rate limiting (login 5 gagal → 429 lockout 15
menit; umum 600 req/menit), semua endpoint data butuh sesi (401
tanpa sesi) — publik hanya health/version/capabilities (deteksi
backend) + `GET /auth/session` + login/setup. UI login/setup +
tombol Keluar + ganti password; 401 global → layar login.
Test hijau (pytest 158/158, vitest 38/38, build sukses).
**Belum ada Google Drive / MEGA** — itu Phase 2.
**Phase 9 SELESAI** (deployment — lihat
`docs/implementation-status.md` §20; dikerjakan atas arahan yang
sama). Jalur Phase 0 → 1 → 3 → 4 → 5 → 6 → 7 → 8 → 9 kini
selesai; versi akhir 0.8.0 / phase 8 / schema v3 (Phase 9 tidak
menaikkan versi — dokumentasi + script). Yang tersisa: Phase 2
(menunggu akun disposable + acc), tes di laptop owner, dan
deploy Cloudflare Pages sungguhan (hanya panduan — login dari
Pages tidak bekerja dengan cookie `SameSite=Lax` saat ini).

Jalankan dev: `./scripts/dev.sh` (backend :8000 + frontend :5173).

Jalankan di laptop (Windows): `scripts\start-nexcloud.bat` (atau
`.\scripts\start-nexcloud.ps1`) — lihat `docs/setup-windows.md`
dan `docs/deployment.md`.

## Dokumen

- `docs/PRD-v1.1.0.md` — PRD berlaku (arsitektur terbaru, 6 Nov 2026)
- `docs/PRD-v1.0.0.md` — PRD awal, arsip (memuat storage zones + stack Go)
- `docs/HANDOFF-MASTER-BRIEF.md` — Master Handoff & Implementation Brief v1.0 (arsitektur v1.1.0), instruksi lengkap untuk coding agent
- `docs/deployment.md` — panduan deployment (laptop, Tailscale, Cloudflare Pages, checklist, troubleshooting)
- `docs/setup-windows.md` — instalasi Windows langkah demi langkah
- `docs/backup-restore.md` — backup, restore, reset password

## Keputusan final (v1.1.0)

- Arsitektur: modular monolith, storage **distributed** (satu file = satu provider, tanpa replikasi otomatis)
- Laptop HDD: first-class provider, on-demand; offline = metadata cache + provider monitoring
- Routing: automatic (default) + manual override; unknown quota = unknown, bukan unlimited
- Provider MVP: Local HDD, Google Drive (multi-akun), MEGA. Telegram di luar MVP.
- Storage engine: Rclone (Local / Drive / MEGA / Crypt opsional)
- Backend: **Python FastAPI** + SQLite (lihat konflik di bawah)
- Frontend: React + TypeScript, Vite, Tailwind, shadcn/ui, TanStack Query, Zustand
- Remote access: Tailscale (privat). Frontend statis opsional di Cloudflare Pages Free — backend tetap di laptop.
- Biaya: Rp0 mutlak. Tidak ada layanan berbayar, kartu, atau trial yang bisa menagih otomatis.

## Keputusan yang sudah diputus (6 Nov 2026)

1. **Backend: FastAPI** (bukan Go v1.0.0).
2. **Storage zones TIDAK dipakai.** Arsitektur v1.1.0 murni; routing hybrid (automatic default + manual override) tetap pendekatan utama — engine routing-nya Phase 5.
3. **Enkripsi DITUNDA.** Phase 1 tanpa AES-256-GCM+BLAKE3 maupun Rclone Crypt. Jangan klaim file terenkripsi oleh NexCloud. Rclone Crypt dievaluasi sebagai fitur opsional nanti.
4. **Local Storage Root: `D:/NexCloudStorage`.** Dikonfigurasi via env `NEXCLOUD_LOCAL_ROOT`. Jika folder belum ada, minta persetujuan sebelum membuatnya — backend tidak pernah membuat root diam-diam dan tidak pernah mengakses/mengindeks seluruh drive D:.
5. **Backend mati = cloud mati.** Backend MVP jalan di laptop. Kalau laptop mati, frontend Cloudflare Pages tetap bisa dibuka tapi tidak bisa operasi file — termasuk Google Drive/MEGA lewat NexCloud. Ini batasan yang diakui PRD, bukan bug.

## Celah dari sumber

- **File .md tidak pernah ada.** ChatGPT gagal membuat file Markdown (Prompt 11: alat pembuat file tidak tersedia). Tidak ada tautan unduhan. Dokumen di `docs/` ini adalah rekonstruksi setia dari isi halaman share.
- **Prompt 8 tidak terbaca penuh.** Judul navigator: "menurutmu, laptop masuk cloud juga atau lokal? tujuannya …". Kesimpulannya sudah terkode di v1.1.0 §2.2, §2.3, §8.
- **Oracle dicoret.** Pernah daftar, ditolak bank. Jangan usulkan lagi jalur yang butuh kartu.
- **Angka gratis (per ChatGPT, 6 Nov 2026 — verifikasi ulang sebelum implementasi):** Google Drive 15 GB/akun, MEGA 20 GB, Backblaze B2 10 GB gratis lalu US$6,95/TB/bln (100 GB ≈ US$0,63 ≈ Rp10.500), Cloudflare R2 10 GB gratis, Cloudflare Workers 100.000 req/hari.

## Rencana Phase 0 (menunggu acc)

Sesuai Handover Part 18, Phase 0 = audit + fondasi saja, tanpa provider operations:

1. Inspect workspace ini (saat ini kosong kecuali `docs/` + struktur `apps/` kosong).
2. Gap analysis: Frontend / Backend / Database / Storage abstraction / Local provider / Google Drive / MEGA / Metadata cache / Routing / Authentication / Security — status saat ini vs yang dibutuhkan.
3. Execution plan: breakdown fase, file yang dibuat/diubah, dependency, risiko, testing, deliverable.
4. Implementasi Phase 0: scaffold frontend + backend, init SQLite, health endpoint, environment template, .gitignore, basic tests, README, docs/implementation-status.md.
5. Lapor milestone, tunggu acc sebelum Phase 1.

## Aturan non-negotiable

Jangan pakai layanan berbayar; jangan minta kartu; jangan expose Rclone RC; jangan taruh credentials di frontend; jangan jalankan arbitrary shell commands; jangan hapus sumber sebelum verifikasi; jangan anggap unknown quota sebagai unlimited; jangan replikasi otomatis; jangan anggap file lokal tersedia saat laptop offline; jangan anggap cache metadata sebagai backup; jangan klaim operasi sukses sebelum provider mengonfirmasi.
