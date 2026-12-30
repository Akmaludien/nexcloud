# NexCloud Design: Arah Hybrid G+H (dipilih pemilik)

Tanggal: 30 Desember 2026. Status: arah dipilih pemilik ("Gas hybrid G+H").
Tidak ada kode produksi yang diubah pada tahap ini.

## Keputusan

Enam arah pertama (A sampai F) ditolak pemilik karena terlalu flat dan
belum ada yang cocok. Tiga arah struktur berikutnya: G Meja Komputer
Pribadi, H Gudang Rak, I Album Linimasa Hidup. Pemilik memilih hybrid G+H.

Pembagian tugasnya:

- H Gudang Rak adalah layar utama dan identitas. Provider tampil sebagai
  rak, file tampil sebagai album, binder, dan kotak berlabel. Rak provider
  offline tampil gelap dan terkunci.
- G Meja Komputer adalah cara kerja di dalam rak. Rak yang dibuka tampil
  sebagai jendela file di desktop, dan sebagai sheet dari bawah di mobile.
  Dock berisi Rak, Packing (upload), Cari, dan Trash.

Syarat disiplin: metafora utama tetap gudang. Jendela hanya alat membuka
rak, dock hanya alat packing dan cari. Dua tema tidak berebut panggung.

## Alasan

- G unik di interaksi (familiar seperti Windows dan home Android, cepat
  untuk cari dan kelola file) tetapi identitasnya lemah.
- H unik di identitas (jarang dipakai aplikasi storage, status provider
  terbaca secara fisik) tetapi berisiko susah dicari saat file ribuan.
- Hybrid mengambil identitas H dan efisiensi G.

## Desktop dan mobile

- Desktop: ruangan gudang, rak per provider, jendela file melayang saat
  rak dibuka, dock di bawah.
- Mobile: rak menumpuk vertikal, isi rak naik sebagai sheet dari bawah,
  tombol packing selalu terjangkau jempol. Mobile bukan desktop dikecilkan.

## Kendala yang tetap mengikat

- Satu file satu provider tanpa replikasi: label provider dan status
  online/offline jujur di setiap file dan rak.
- Rp0 mutlak, tanpa kartu. Domain publik tidak memakai nama pemilik.
- Enkripsi ditunda: UI tidak boleh mengklaim file terenkripsi.
- UI ringan untuk laptop pemilik (Asus X441BA, AMD A9, RAM 8 GB).
- Fitur yang belum ada (folder, pencarian, preview, multi-select, favorit,
  backup foto otomatis, sinkron folder, Drive, MEGA, HDD node) hanya boleh
  tampil sebagai usulan, bukan seolah sudah berfungsi. Lihat audit Phase 0
  di `PHASE0-AUDIT-DIRECTIONS.md`.
- Angka pada sampel adalah data contoh dan diberi label sebagai contoh.

## Gerbang berikutnya

1. Logo dalam arah hybrid. Konsep Rak-N dinilai bagus oleh pemilik
   (30 Des 2026) dan diminta dikembangkan agar tidak terasa AI slop.
   Konsep Kotak Terbuka, Pintu Gudang, dan tiga logo rak detail penuh isi
   belum ada yang cocok. Pengembangan V1 Kayu dan Label Gantung dinilai
   bagus oleh pemilik, tetapi kurang greget. Varian V1+ yang lebih ramai
   ditolak pemilik karena terlalu rame; versi lama yang simpel lebih
   bagus. Varian NC juga ditolak, pemilik memutuskan tetap V1
   ("masih mending V1 aja dah", 30 Des 2026). Logo terkunci: Rak-N V1
   Kayu dan Label Gantung, aset di `design/logo-rak-n-v1.svg`.
2. Sistem desain selesai sebagai dokumen `design/DESIGN-SYSTEM.md`:
   token warna, tipografi, komponen rak, kotak, jendela, sheet, dock,
   dan state kosong, loading, error, offline.
3. Mockup layar utama desktop dan mobile di-acc pemilik 30 Des 2026.
4. Implementasi desktop di-gas pemilik 30 Des 2026 dan selesai di
   `apps/desktop`: rak provider asli dari API, jendela file, packing
   B2 dan Drive, cari dan urut sisi klien, dock, trash sesi.
   Build Vite lolos, screenshot di `design/desktop-implementasi.png`.
   Belum dites di laptop pemilik, belum commit atau push.
   Android diimplementasikan di kode 30 Des 2026: rak menumpuk,
   sheet dari bawah, Packing jempol, dock papan berpaku, sistem
   tombol zona. Belum ter-compile karena VM tanpa JDK dan Android
   SDK, belum dites di HP pemilik, belum commit atau push.
