# NexCloud Design — Phase 0 Audit dan Tiga Arah Desain

Tanggal: 30 Desember 2026. Status: menunggu pilihan arah pemilik.
Tidak ada kode produksi yang diubah pada fase ini.

## Koreksi konteks penting

Direktif desain menyebut fondasi lama (FastAPI + SQLite + Rclone +
Tailscale). Fondasi itu masih ada di repo sebagai jalur lokal lama
(`apps/api`, `apps/web`), tetapi produk yang hidup sekarang adalah jalur
cloud yang di-acc pemilik 29 Des 2026:

- API: Cloudflare Workers (`apps/cloud`), katalog Cloudflare D1.
- Storage aktif: Backblaze B2 privat 10 GB, kuota aplikasi 9,5 GB, Rp0
  tanpa kartu. Google Drive (Fase E) dan MEGA/HDD bulk (Fase F) belum
  terhubung.
- Klien: desktop Tauri v2 + React (`apps/desktop`, terpasang dan login
  berhasil di laptop pemilik 30 Des 2026), Android Kotlin Compose
  (`apps/android`, APK debug ter-build, belum terkonfirmasi terpasang).
- Repo: Akmaludien/nexcloud (publik), workflow build Windows dan Android
  hijau.

Desain harus melayani produk yang hidup ini. Merancang untuk fondasi lama
saja akan menghasilkan layar yang tidak bisa dibangun di atas API sekarang.

## Fitur yang benar-benar ada (terverifikasi dari kode)

- Login password admin menjadi kode pairing, pairing perangkat dengan
  token yang bisa dicabut, daftar perangkat.
- Kuota dan status provider B2.
- Daftar file, upload single dan multipart 8 MB langsung ke B2,
  download presigned, trash (soft delete).
- Halaman tes web `/app` dan halaman setup hash `/setup`.

## Fitur yang belum ada (hanya boleh tampil sebagai usulan)

Folder, pencarian, sortir/filter, multi-select, preview file, favorit,
recent, versi file, restore trash, antrean transfer persisten, backup
foto otomatis, sinkron folder, Google Drive, MEGA, HDD node, landing
page, registrasi, pemulihan password (produk single-user, memang tidak
ada registrasi).

## Kendala desain yang mengikat

- Satu file satu provider tanpa replikasi: label provider dan status
  online/offline wajib jujur di setiap file.
- Rp0 mutlak, tanpa kartu. Domain publik tidak memakai nama pemilik.
- Enkripsi ditunda: UI tidak boleh mengklaim file terenkripsi.
- Laptop pemilik Asus X441BA (AMD A9, RAM 8 GB, Windows 10): UI desktop
  harus ringan, tanpa efek berat.
- Token klien saat ini di localStorage/SharedPreferences; pindah ke
  penyimpanan aman adalah pekerjaan Fase D.

## Tiga arah desain

### Arah A — "Arsip Tenang" (evolusi mockup kemarin)
Gelap kebiruan, kartu membulat, label provider berwarna, grid foto.
Kelebihan: dekat dengan yang sudah jalan, cepat dibangun, ramah.
Kekurangan: paling dekat ke dashboard SaaS generik; direktif secara
eksplisit menghindari kesan itu.

### Arah B — "Instrumen" (rekomendasi)
Identitas dari dunia pemilik: instrumentasi cuaca dan stasiun pengamatan.
Panel datar dengan garis ukur tipis, sudut kecil (radius 4-6 px), angka
tabular yang presisi, satu aksen oranye lentera di atas grafit, status
provider seperti indikator alat (online/offline terbaca sekilas). Logo:
tiga bilah vertikal beda tinggi membentuk N sekaligus grafik batang
penyimpanan dari tiga provider.
Kelebihan: khas, tidak generik, kepadatan informasi tinggi, ringan
dirender, cocok desktop dan Android.
Kekurangan: lebih serius; butuh disiplin tipografi agar tidak terasa kaku.

### Arah C — "Kertas Lapangan"
Terang seperti buku catatan lapangan: latar kertas hangat, tinta gelap,
aksen hijau tunas, tabel file seperti log pengamatan, mode gelap sebagai
"jaga malam". Logo: lingkaran horizon dengan garis data.
Kelebihan: paling beda dari semua aplikasi cloud, personal.
Kekurangan: mode terang untuk aplikasi file malam hari kurang nyaman;
risiko terlihat seperti aplikasi catatan, bukan storage.

## Rekomendasi

Arah B. Ia memberi identitas yang tidak bisa ditiru template, tetap
efisien untuk file explorer, dan jujur soal status provider. Mockup
kemarin (Arah A) tetap jadi pembanding.

## Gerbang berikutnya

Pemilik memilih arah (A, B, atau C, boleh campur unsur). Sesudah itu
Phase 1-2: eksplorasi tiga konsep logo dalam arah terpilih, lalu
rekomendasi logo. Tidak ada implementasi sebelum acc desain.
