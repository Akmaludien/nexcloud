# DESIGN.md : NexCloud Personal

Dokumen spesifikasi desain antarmuka NexCloud Personal. Disusun dengan mematuhi seluruh standar anti-slop tanpa kompromi.

---

## 1. Identitas Produk

- **Nama Produk:** NexCloud Personal
- **Deskripsi Singkat:** Personal distributed storage hub yang mengagregasi hard drive laptop lokal dan beberapa akun cloud drive (Google Drive, MEGA) ke dalam satu sistem berkas terpadu dengan biaya operasional Rp0 mutlak tanpa replikasi otomatis.
- **Audiens Sasaran:** Akmaludien Ramadhan (fresh graduate STMKG Instrumentasi-MKG), pengembang pribadi, dan praktisi data yang mengelola file skripsi, data pengamatan cuaca/radar, dan arsip dokumen lintas drive di laptop Asus X441BA dan ponsel Android.
- **Masalah Utama:** Ruang penyimpanan HDD lokal dan kuota cloud gratisan tersebar terpisah, membuat pencarian dan pengelolaan file rumit tanpa ingin membayar langganan penyimpanan berbayar.
- **Fitur Utama yang Benar-Benar Ada:**
  1. Penjelajah berkas terpadu (browse, upload atomik, download streaming Range 206, rename, move, copy, delete dengan konfirmasi fisik dan tombstone).
  2. Pemantau drive penyimpanan independen (status live, kapasitas nyata terpakai dan sisa, health check on-demand).
  3. Mesin perutean hibrida (otomatis berbasis skor kapasitas atau override manual pengguna tercatat di audit log).
  4. Pencarian dan pengindeksan metadata (pencarian nama file lintas provider, verifikasi integritas hash SHA-256, deteksi stale cache).
  5. Keamanan single-user dan ketahanan luring (Argon2id, cookie HttpOnly Lax 7 hari, CSRF double-submit, akses metadata saat provider offline).

---

## 2. Persona dan Karakter Visual (Mood)

- **Karakter:** Tenang, presisi, bersahaja, seperti instrumen observasi saintifik BMKG (Instrument-Grade Clarity).
- **Anti-Slop Posture:** Tidak ada gradien kosmetik pelangi, tidak ada kartu bento acak, tidak ada elemen mengambang tanpa fungsi, tidak ada data palsu, dan tidak ada buzzword pemasaran.

---

## 3. Tiga Dial Desain

1. **ENERGY: 1 (Tenang dan Terfokus)**
   - Alasan: NexCloud adalah alat kerja workstation personal, bukan produk promosi yang membutuhkan animasi keras atau warna mencolok. Keterbacaan dan kejelasan status sistem adalah prioritas tunggal.
2. **RHYTHM: 2 (Konsisten dengan variasi hierarki fungsional)**
   - Alasan: Struktur visual memakai grid proporsional yang konsisten antara penjelajah file, metrik drive, dan panel riwayat transfer, dengan perbedaan visual yang jelas antara entitas drive dan entitas file.
3. **MOTION: 1 (Hanya transisi mikro fungsional)**
   - Alasan: Hanya menggunakan transisi halus 150ms pada status hover dan focus untuk feedback sentuhan atau klik. Tidak ada gerakan dekoratif yang berjalan tanpa interaksi pengguna, dan mematuhi aturan prefers-reduced-motion.

---

## 4. Logo dan Motif Identitas

- **Logo:** Menggunakan placeholder tipografi jujur `NexCloud` dengan penanda status kapsul teks `Personal` tanpa ikon generik (tanpa petir, tanpa sparkle, tanpa kubus AI).
- **Motif Identitas:** *The Storage Node Rail*. Garis pandu hierarki tipis vertikal 1px dengan penanda simpul diskret pada pohon berkas dan daftar provider, merefleksikan arsitektur distributed storage di mana setiap berkas berlabuh tepat pada satu node fisik tertentu.

---

## 5. Sistem Tipografi

Memakai native system UI font stack untuk performa maksimal pada laptop dual-core tanpa network request eksternal:
- **Font Utama Antarmuka:** `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`
  - Alasan: Menghasilkan rendering instan, tajam, dan natural di platform Windows 10/11 maupun Android.
- **Font Data Teknis:** `ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace`
  - Alasan: Memberikan keterbacaan tinggi pada pembacaan hash SHA-256, path relatif, UUID berkas, dan angka byte.

### Skala Hierarki Tipografi:
- **H1 (Header Workspace):** 18px (1.125rem) / Semibold (600) / line-height 1.3
- **H2 (Section Header):** 15px (0.9375rem) / Semibold (600) / line-height 1.4
- **H3 (Card / Item Title):** 13px (0.8125rem) / Medium (500) / line-height 1.4
- **Body Text:** 13px (0.8125rem) / Regular (400) / line-height 1.5
- **Small / Metadata Label:** 12px (0.75rem) / Regular (400) / line-height 1.4
- **Micro Technical / Hash:** 11px (0.6875rem) / Mono Regular / line-height 1.3

---

## 6. Palet Warna dan Kontras (WCAG AA Lolos)

Maksimal 2 warna netral dominan plus 1 aksen kunci, didukung warna status semantik:
- **Latar Belakang Dasar:** `#090b0e` (Obsidian Gelap Pekat, kontras tinggi tanpa silau)
- **Latar Kartu / Kontainer:** `#11151c` (Surface Netral Terangkat)
- **Garis Batas / Border:** `rgba(255, 255, 255, 0.08)` (Pemisah 1px subtil)
- **Teks Utama:** `#f1f5f9` (Kontras 15.2:1 terhadap latar dasar, lolos WCAG AAA)
- **Teks Sekunder:** `#8a99ad` (Kontras 5.6:1 terhadap latar dasar, lolos WCAG AA)
- **Warna Aksen Kunci (Interaksi & Fokus):** Sky Blue `#0284c7` (Hover: `#0369a1`)
- **Status Semantik (Fungsional Nyata):**
  - Online / Segar / Tersedia: Emerald `#059669` (teks `#34d399`)
  - Offline / Hilang / Error: Rose `#dc2626` (teks `#f87171`)
  - Stale / Degraded / Pending: Amber `#d97706` (teks `#fbbf24`)

---

## 7. Struktur Halaman dan Alasan Keberadaan Section

1. **Header Workspace:**
   - Elemen: Brand teks jujur, pill status backend live, subtitle versi teknis asli, dan tombol keluar.
   - Alasan: Menjamin pengguna selalu mengetahui apakah backend lokal di laptop sedang hidup sebelum melakukan operasi berkas.
2. **Navigasi Utama (Workspace Switcher):**
   - Elemen: 6 tab kerja fungsional (Dashboard, File, Cari, Provider, Transfer, Pengaturan).
   - Alasan: Menyediakan akses langsung ke 6 area kerja tanpa submenu bertingkat yang membingungkan di layar kecil.
3. **Mission Control (Dashboard):**
   - Elemen: Metrik liveness backend, ringkasan agregat metadata, dan kartu kapasitas tiap provider terhubung.
   - Alasan: Memberikan pandangan menyeluruh kesehatan storage pool tanpa perlu membuka provider satu per satu.
4. **File Explorer (File Browser):**
   - Elemen: Toolbar aksi (breadcrumb, filter provider, toggle Grid/List, upload berkas, buat folder, refresh), kontainer folder, dan kontainer file dengan aksi instan.
   - Alasan: Area kerja utama pengguna untuk navigasi dan manipulasi berkas secara aman.
5. **Panel Pencarian & Reindex (Search):**
   - Elemen: Input pencarian kata kunci dengan filter provider, hasil pencarian dengan badge provider sumber, dan kontrol reindex sinkron.
   - Alasan: Menemukan file lintas provider saat pengguna lupa di drive mana file disimpan.
6. **Panel Provider:**
   - Elemen: Kartu rincian drive penyimpanan terdaftar dengan tombol pemicu Health Check dan Reconcile.
   - Alasan: Memeriksa integritas koneksi fisik dan kapasitas kuota disk.
7. **Panel Transfer:**
   - Elemen: Riwayat antrean dan operasi berkas dengan aksi Retry dan Batalkan.
   - Alasan: Memberikan transparansi status transfer terutama jika terjadi interupsi jaringan.
8. **Panel Pengaturan:**
   - Elemen: Konfigurasi aturan perutean (prioritas dan kuota minimal), preview keputusan rute, dan form ganti password.
   - Alasan: Memberikan kendali penuh pada pengguna atas algoritma penempatan file dan keamanan akun.
