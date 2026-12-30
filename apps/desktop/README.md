# NexCloud Desktop (Fase B)

Klien desktop Tauri v2 untuk NexCloud cloud (Fase A). Login password menjadi
pairing perangkat, kuota asli, daftar file, upload drag-drop dan multipart
per 8 MB langsung ke Backblaze B2, download, trash.

## Jalan lokal

```bash
npm install
npm run dev        # frontend saja, http://localhost:1420
npx tauri dev      # aplikasi desktop
npx tauri build    # installer untuk OS yang dipakai build
```

## Installer Windows

Build Windows dilakukan GitHub Actions
(`.github/workflows/desktop-windows.yml`, manual lewat workflow_dispatch
atau push yang menyentuh `apps/desktop/`). Hasilnya artifact
`nexcloud-desktop-windows` berisi installer NSIS/MSI. WebView2 adalah
runtime bawaan Windows 10/11 modern; installer Tauri memasangnya bila belum
ada.

Catatan jujur: token perangkat disimpan di localStorage webview pada versi
ini. Pindah ke credential manager Windows adalah pekerjaan Fase D bersama
mesin Rust.
