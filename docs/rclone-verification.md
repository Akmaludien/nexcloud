# Rclone — Verification Report

- **Tanggal:** 6 November 2026
- **Status:** TERINSTAL & TERVERIFIKASI — belum ada akun terhubung, belum ada integrasi Phase 2

## 1. Instalasi

- Sebelumnya: Rclone **belum terinstal** (perintah tidak ditemukan, tidak ada config, tidak ada proses).
- Sumber: script instalasi resmi dari https://rclone.org/install.sh — diunduh dulu ke `/tmp/rclone-install.sh`, diperiksa isinya (download dari `https://downloads.rclone.org/rclone-current-linux-amd64.zip`, install binary ke `/usr/bin/rclone`), baru dijalankan. Bukan pipe curl-to-bash mentah.
- Hasil: `rclone v1.75.2 has successfully installed.`

## 2. Verifikasi — `rclone version`

```
rclone v1.75.2
- os/version: ubuntu 24.04 (64 bit)
- os/kernel: 7.0.0-43-generic (x86_64)
- os/type: linux
- os/arch: amd64
- go/version: go1.26.9
- go/linking: static
- go/tags: none
```

- Lokasi executable: `/usr/bin/rclone` (85.659.810 byte, root:root, mode 755)

## 3. Konfigurasi

- File konfigurasi: **belum ada** — path yang akan dipakai `/home/hatch/.config/rclone/rclone.conf` (belum dibuat).
- `rclone listremotes`: kosong — **tidak ada akun Google Drive atau MEGA yang terhubung**.
- Tidak ada password, OAuth token, atau secret apa pun yang dibuat, diminta, atau ditampilkan selama verifikasi.
- Backend `drive` (Google Drive) dan `mega` (MEGA) terkonfirmasi tersedia di binary ini.

## 4. Keamanan Rclone RC

- Rclone RC **tidak aktif**: tidak ada proses rclone yang berjalan, tidak ada listener di port 5572 (port default RC).
- RC hanya menyala bila `rclone rcd` atau flag `--rc` dipakai eksplisit — keduanya tidak dipakai.
- Aturan NexCloud yang tetap berlaku (PRD v1.1.0 §9–10, Handover Part 12.3): RC hanya bind ke localhost, tidak pernah diekspos ke publik, frontend tidak pernah terhubung langsung ke RC, backend hanya mengekspos operasi allowlist.

## 5. Yang belum dilakukan

- Tidak menghubungkan akun Google Drive / MEGA sungguhan maupun disposable.
- Tidak mengubah konfigurasi provider utama (tidak ada yang diubah — belum ada config).
- Tidak memulai implementasi integrasi Phase 2.

## 6. Langkah berikutnya (menunggu acc Akmal)

Menyiapkan akun Google Drive dan MEGA disposable untuk pengujian Phase 2, lalu — setelah acc — implementasi integrasi Phase 2.
