# DESIGN.md : NexCloud Personal

Dokumen spesifikasi desain antarmuka NexCloud Personal (apps/web). Disusun dengan mematuhi seluruh standar anti-slop tanpa kompromi.

---

## 1. Identitas Produk dan Keputusan Pemilik

- **Nama Produk:** NexCloud Personal
- **Deskripsi:** Personal distributed storage hub yang mengagregasi hard drive laptop lokal dan beberapa akun cloud drive (Google Drive, MEGA) ke dalam satu sistem berkas terpadu dengan biaya operasional Rp0 mutlak tanpa replikasi otomatis.
- **Pengguna:** Akmaludien Ramadhan (fresh graduate STMKG Instrumentasi-MKG), pengembang pribadi, dan praktisi data yang mengelola berkas instrumen cuaca, data radar, dan dokumen skripsi lintas drive di laptop Asus X441BA dan ponsel Android via Tailscale.
- **Masalah Utama:** Kuota penyimpanan lokal dan beberapa akun cloud gratisan terpecah-pecah tanpa satu titik kendali terpadu, sementara solusi komersial berbayar mahal dan solusi sync biasa membebani hard drive laptop yang lambat (HDD 5400 RPM).
- **Fitur Utama yang Benar-Benar Ada:**
  1. Penjelajah berkas terpadu (browse, upload atomik, download streaming Range 206, rename, move, copy, delete dengan konfirmasi fisik dua langkah).
  2. Pemantau drive penyimpanan independen (status live, kapasitas nyata terpakai dan sisa, health check on-demand).
  3. Mesin perutean berkas hibrida (otomatis berbasis kapasitas atau override manual pengguna tercatat di audit log).
  4. Pencarian dan pengindeksan metadata (pencarian nama file lintas provider, verifikasi integritas hash SHA-256, deteksi stale cache).
  5. Keamanan single-user dan ketahanan luring (Argon2id, cookie HttpOnly Lax 7 hari, CSRF double-submit, akses metadata saat provider offline).
- **Keputusan Terkunci Bersama Pemilik:**
  1. Aset build lama lokal (logo NX kotak biru dan ikon tab yang tidak ada di repo) dibuang dan di-rebuild bersih dari repo dengan standar anti-slop baru.
  2. Logo Monogram N (simpul node jaringan penyimpanan dalam satu warna sky-600) berstatus final.
  3. Menggunakan native system font stack untuk menjaga performa instan tanpa beban unduhan web font di CPU laptop dual-core.

---

## 2. Karakter Visual dan Alasan Tema Gelap

- **Mood:** Tenang, presisi, bersahaja, seperti instrumen observasi saintifik BMKG (Instrument-Grade Clarity).
- **Alasan Tema Gelap (Dark Mode):**
  NexCloud adalah dashboard instrumen kerja yang sering dibiarkan terbuka dalam durasi lama di laptop dan ponsel. Tema gelap mengurangi silau cahaya saat bekerja malam hari, mengurangi konsumsi daya layar laptop, serta membuat warna status semantik (hijau emerald, kuning amber, merah rose) terlihat kontras dan terbaca seketika tanpa kebingungan.
- **Anti-Slop Posture:** Tidak ada gradien kosmetik biru-ungu, tidak ada kartu bento acak, tidak ada elemen mengambang tanpa fungsi, tidak ada data palsu, dan tidak ada em dash.

---

## 3. Tiga Dial Desain

1. **ENERGY: 2 (Seimbang)**
   - Alasan: Alat kerja workstation personal, bukan landing page promosi. Terdapat satu focal point jelas per layar (misalnya metrik kapasitas pada dashboard, atau daftar berkas pada file browser) tanpa teriakan visual yang mengganggu konsentrasi.
2. **RHYTHM: 2 (Konsisten dengan variasi hierarki fungsional)**
   - Alasan: Struktur dasar memakai sistem kartu modular yang teratur, tetapi section utama (ringkasan kapasitas agregat) mendapatkan perlakuan visual full-width yang lebih menonjol dibandingkan kartu sekunder.
3. **MOTION: 1 (Hanya transisi mikro fungsional)**
   - Alasan: Transisi halus dibatasi pada durasi 150ms untuk status hover, focus, dan toggle interaktif. Tidak ada animasi scroll-reveal, parallax, atau gerakan dekoratif otomatis. Mendukung penuh aturan prefers-reduced-motion.

---

## 4. Logo dan Motif Identitas

- **Logo Monogram N:** Berbentuk simpul node penyimpanan terdistribusi (dua garis vertikal kokoh yang dihubungkan jalur diagonal data dengan dua titik simpul presisi) dalam format SVG inline satu warna Solar Amber (`#f59e0b`), dipasangkan dengan teks tipografi `NexCloud` dan label status `Personal`.
- **Favicon:** Berkas SVG 16px dengan bentuk monogram N yang sama, memastikan identitas tab browser konsisten.
- **Motif Identitas:** Garis simpul node tipis 1px yang mengulang gestur struktural monogram N, digunakan secara hemat hanya pada header aplikasi dan kartu autentikasi login.

---

## 5. Sistem Tipografi dan Skala Baru

Menggunakan native system UI stack untuk memastikan render instan tanpa latensi download jaringan:
- **Font Antarmuka:** `system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`
- **Font Data Teknis:** `ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace`

### Skala Tipografi yang Ditingkatkan:
- **Judul Halaman / Header:** 28px (1.75rem) / font-bold / line-height 1.2
- **Judul Section:** 20px (1.25rem) / font-semibold / line-height 1.3
- **Angka Stat Utama:** 28px (1.75rem) / font-bold / mono / line-height 1.1
- **Body Text:** 16px (1rem) / font-normal / line-height 1.6 (keterbacaan optimal)
- **Label Sekunder:** 14px (0.875rem) / font-medium / text-zinc-400
- **Teks Teknis (Mono):** 12px (0.75rem) khusus untuk path file, UUID berkas, hash SHA-256, dan timestamp ISO

---

## 6. Palet Warna dan Kontras (Warm Obsidian & Precision Amber)

Palet warna terpusat dengan eliminasi total palet biru AI slop:
- **Latar Belakang Utama:** Warm Obsidian (`#111113`) : Kedalaman arang hangat tanpa refleksi silau dan tanpa bias biru.
- **Kartu dan Kontainer:** Warm Charcoal (`#18181c`) : Permukaan kerja netral terangkat.
- **Garis Batas (Border):** Muted Zinc (`#28282e`) : Pemisah struktural 1px yang halus dan tegas.
- **Teks Utama:** Warm Chalk (`#f4f4f5`) : Rasio kontras 14.8:1 terhadap latar belakang (lolos WCAG AAA).
- **Teks Sekunder:** Neutral Zinc (`#a1a1aa`) : Rasio kontras 6.2:1 terhadap latar belakang (lolos WCAG AA).
- **Aksen Kunci:** Precision Amber (`#d97706`) / Hover: Warm Ochre (`#b45309`) : Tombol aksi utama, tab aktif, dan identitas monogram.
- **Cincin Fokus (Keyboard):** Solar Amber (`#f59e0b`) dengan offset 2px : Memastikan navigasi keyboard terlihat jelas tanpa silau neon.
- **Status Semantik (Fungsional):**
  - Online / Segar / Sukses: Emerald-500 (`#10b981`) dan Emerald-400 (`#34d399`)
  - Peringatan / Stale / Offline Sementara: Amber-500 (`#f59e0b`) dan Amber-400 (`#fbbf24`)
  - Error / Gagal / Hilang: Rose-500 (`#f43f5e`) dan Rose-400 (`#fb7185`)
  - Netral / Menunggu: Zinc-400 (`#a1a1aa`)

---

## 7. Variasi Section dan Struktur Halaman

1. **Section Utama (Full-Width Hero):**
   - Diterapkan pada ringkasan kapasitas pool storage pada Dashboard. Menggunakan angka statistik besar (28px), bar kapasitas horizontal visual dengan threshold warna, dan layout melebar untuk memberikan gambaran kesehatan penyimpanan secara komprehensif.
2. **Section Sekunder (Kartu Standar):**
   - Diterapkan pada panel pengaturan, riwayat transfer, dan formulir. Mempertahankan batasan kartu yang rapi agar fokus mata tetap terarah pada satu tugas tertentu.
3. **Penyederhanaan Toolbar Berkas (FileBrowser):**
   - Tombol Download berkas diletakkan sebagai aksi langsung, sementara tombol sekunder (Ubah Nama, Pindah, Salin, Hapus) dikelompokkan ke dalam menu aksi popover yang rapi untuk mencegah kebisingan visual pada baris data.
