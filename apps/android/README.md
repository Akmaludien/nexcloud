# NexCloud Android (Fase C)

Klien Android Kotlin Compose untuk NexCloud cloud. Login password menjadi
pairing perangkat, kuota asli, daftar file, upload dari pemilih file
(single dan multipart per 8 MB langsung ke Backblaze B2), download lewat
browser, trash.

APK debug dibangun GitHub Actions
(`.github/workflows/android.yml`) dan diunduh dari artifact
`nexcloud-android`. APK debug bisa dipasang langsung di HP pemilik
(sideload), belum ditandatangani rilis.

Catatan jujur: token perangkat disimpan di SharedPreferences privat
aplikasi pada versi ini. Pindah ke Android Keystore adalah pekerjaan
Fase D bersama mesin Rust.
