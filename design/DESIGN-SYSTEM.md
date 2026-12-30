# NexCloud Design System: Gudang Rak Hybrid

Tanggal: 30 Desember 2026.
Status: mockup layar utama di-acc pemilik. Belum diimplementasikan.
Logo terkunci: Rak-N V1 Kayu dan Label Gantung (`logo-rak-n-v1.svg`).

## Prinsip

1. Metafora utama gudang. Jendela dan dock hanya alat kerja.
2. Simpel seperti logo V1. Identitas dibangun sistem label, papan nama,
   dan rak. Ornamen tambahan ditolak pemilik karena terlalu rame.
3. Status jujur. Provider online, offline, dan belum terhubung tampil
   beda secara fisik. Rak belum terhubung tampil redup, bukan seolah aktif.
4. Satu file satu provider. Label provider menempel di setiap file.
5. Tidak ada tombol mati. Fitur yang belum ada tidak tampil sebagai
   tombol aktif. Pencarian dan urut hanya tampil bila benar-benar jalan.
6. Ringan untuk laptop pemilik. Tanpa blur besar, tanpa animasi berat,
   tanpa font web eksternal.

## Token warna

| Token | Nilai | Pakai |
| --- | --- | --- |
| room-deep | #1d130c | lantai dan dock |
| room | #241811 | dinding gudang |
| room-soft | #332416 | dinding atas |
| wood-dark | #6e4825 | papan rak bayangan |
| wood | #9a6a3d | papan rak, tombol utama |
| wood-light | #c79a5e | serat kayu, label |
| paper | #f3dfba | tiang rak, teks di ruang |
| label | #fff6df | label gantung, kotak label |
| accent | #e8956d | diagonal N, penanda aktif |
| window | #f4f7f5 | isi jendela dan sheet |
| window-head | #dfe9e5 | judul jendela |
| ink | #17302c | teks di jendela |
| ok | #bfe3c8 | status online |
| off | #e0a49a | status offline atau belum terhubung |

Gradien hanya untuk kedalaman fisik: dinding, papan rak, kotak.
Tidak ada gradien dekoratif, tidak ada ungu, tidak ada neon.

## Tipografi

- Font sistem saja, demi kecepatan di laptop pemilik.
- Wordmark dan judul: tebal 800 sampai 900, rapat.
- Label rak: huruf kapital, spasi lebar, ukuran kecil, warna wood-light.
- Isi jendela: ukuran dasar 14 sampai 15 piksel, tidak lebih kecil.
- Angka kuota memakai angka tabular bila tersedia.

## Komponen

- Header papan nama: logo V1, NexCloud, tagline "gudang pribadimu",
  status perangkat di kanan.
- Rak provider: label nama dan status, isi fisik (album, binder, kotak
  berlabel), papan rak di bawahnya. Rak terpilih papannya lebih terang.
  Rak offline atau belum terhubung redup dan tanpa warna penuh.
- Kotak: karton cokelat, selotip di tengah, label kertas berisi nama.
- Album: sampul berwarna pekat dengan judul pendek.
- Binder: punggung sempit, judul vertikal.
- Jendela file desktop: judul dengan tiga titik, toolbar packing dan
  cari, grid file, status bar kuota rak.
- Sheet mobile: naik dari bawah, pegangan di atas, grid file lebih rapat,
  tombol packing besar di bawah, selalu terjangkau jempol.
- Dock desktop: Rak, Pack, Cari, Trash. Bentuk label kayu, bukan ikon
  aplikasi generik.
- Sistem tombol per zona, di-acc pemilik 30 Des 2026 sesudah bedah
  tombol polos dan slop: kayu papan nama berpaku untuk navigasi utama
  (dock dan Keluar), karton berlabel untuk aksi utama Packing, kertas
  label untuk aksi pendukung (Urut, Muat ulang), cap label mini untuk
  aksi kecil berulang per file (Download cap hijau tanah, Trash cap
  merah tanah). Semua tombol berikon plus teks. Hierarki terbaca dari
  material, bukan ukuran saja. Bentuk default web, kapsul outline, dan
  teks saja tanpa ikon dilarang.
- Label provider file: kapsul kecil bertepi wood, teks provider dan
  status offline bila perlu.

## State

- Kosong: rak kosong tampil papan rak tanpa isi plus ajakan packing.
- Belum terhubung: rak redup, jendela menjelaskan rak belum terhubung
  dan fase usulannya. Tidak ada file contoh yang menyamar jadi asli.
- Offline: file tetap terlihat dari katalog, label offline menempel,
  unduh dinonaktifkan dengan alasan tertulis.
- Loading: label kertas bertuliskan memuat, bukan spinner generik.
- Error: label merah tanah dengan pesan dan tombol coba lagi yang jalan.
- Trash kosong: jendela trash menjelaskan file hapus masuk sini dulu.
- Kuota penuh: papan rak B2 menampilkan sisa ruang, packing ditolak
  dengan alasan kuota aplikasi 9,5 GB.

## Desktop dan mobile

- Desktop: rak di kiri, jendela file di kanan, dock di bawah.
- Mobile: rak menumpuk vertikal, isi rak sebagai sheet dari bawah.
  Mobile bukan desktop dikecilkan.
- Android memakai token dan komponen yang sama dalam Compose.
  Desktop memakai token yang sama dalam CSS Tauri.

## Urutan implementasi yang diusulkan

1. Desktop dulu: header, rak B2, jendela file, packing, trash, kuota,
   memakai API yang sudah ada. Drive dan HDD tampil hanya bila status
   aslinya memang ada di API.
2. Android menyusul dengan sheet dan packing jempol.
3. Pencarian nama file dibangun sebagai filter katalog sisi klien,
   atau tidak ditampilkan sama sekali.
4. Verifikasi di laptop dan HP pemilik sebelum disebut selesai.

Implementasi menunggu gas pemilik. Acc mockup bukan acc implementasi.
