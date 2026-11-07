# NexCloud Personal — Web

Frontend React + TypeScript + Vite + Tailwind CSS v4. Phase 8:
login/setup password (`LoginPage`), shell mengecek sesi dulu
(belum login → layar login; sesi habis → layar login, bukan
crash), tombol Keluar, ganti password di Pengaturan; dashboard,
file manager, search + reindex, provider management, transfer
manager, dan settings routing — semua dari API backend live,
tanpa data palsu. Provider offline ditandai jelas (metadata
stale ≠ file tersedia); backend mati → halaman "Backend offline".

## Jalankan (dev)

```bash
npm install --legacy-peer-deps
npm run dev   # http://localhost:5173 — /api di-proxy ke backend :8000
```

Catatan VM: `npm install` polos gagal di npm 10.9.4 (error arborist
`Cannot read properties of null (reading 'edgesOut')` saat me-resolve peer
deps vitest). Workaround yang terverifikasi: `--legacy-peer-deps`.
Efek sampingnya: peer dep `@testing-library/dom` tidak ikut terinstal
otomatis — sudah ditambahkan eksplisit sebagai devDependency.

Backend harus jalan dulu (lihat `../api/README.md`). Tanpa backend, halaman
menampilkan "Backend offline" — itu perilaku yang benar, bukan error UI.

## Production

```bash
npm run build   # output: dist/ (statis, siap di Cloudflare Pages)
```

Set `VITE_API_BASE_URL` ke alamat backend sebelum build, karena frontend
statis tidak membawa backend. Tanpa backend yang aktif, dashboard hanya
menampilkan status offline (by design — PRD v1.1.0 §9.2).

Di laptop, frontend hasil build disajikan lewat `vite preview`
(proxy `/api` → backend `:8000`, lihat `vite.config.ts` bagian
`preview` — ditambahkan Phase 9):

```bash
npm run preview -- --port 5173 --strictPort
# akses dari HP via Tailscale: tambah --host <IP-Tailscale>
```

Panduan deployment lengkap (laptop, Tailscale, Cloudflare Pages,
batasan login dari Pages): `docs/deployment.md`.

## Test

```bash
npm test   # vitest + Testing Library: 38 test (App shell, Dashboard,
           # FileBrowser, SearchPanel, ProvidersPanel, TransfersPanel,
           # SettingsPanel, LoginPage) — fetch di-mock DI TEST, bukan di UI
```
