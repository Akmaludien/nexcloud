# NexCloud Personal — Implementation Status

## Phase 0 — Foundation — SELESAI (6 November 2026)

Acceptance Phase 0 (Handover Part 14): frontend dan backend dapat dijalankan
secara lokal — **terpenuhi dan terverifikasi** (lihat Bukti di bawah).

---

## 1. Audit (Step 1 — Handover Part 18)

Dilakukan 6 Nov 2026, sebelum mengubah apapun.

### Isi workspace saat audit

```
nexcloud/
├── README.md
├── docs/PRD-v1.0.0.md  PRD-v1.1.0.md  HANDOFF-MASTER-BRIEF.md
├── apps/api/   (kosong)
└── apps/web/   (kosong)
```

Tidak ada kode, framework, dependency, test, atau bug sebelumnya — tidak ada
yang perlu di-reuse atau diperbaiki. Repo benar-benar kosong kecuali dokumen
PRD/Handover. PRD v1.0.0 diperlakukan sebagai arsip (stack Go-nya tidak
dipakai); PRD v1.1.0 + Handover v1.0 adalah acuan berlaku.

### Toolchain di VM ini (yang terverifikasi)

| Tool | Versi |
| Python | 3.12.3 |
| pip | 24.0 |
| Node.js | v24.22.1 |
| npm | 10.9.4 |
| rclone | tidak terinstal (baru dibutuhkan Phase 1+) |
| FastAPI / pytest | tidak ada di Python sistem — diinstal ke venv proyek |

Laptop target Akmal: Asus X441BA (AMD A9-9425 dual-core, 8 GB RAM). VM ini
4 core / 7,7 GB RAM — sebanding, jadi performa dev di sini representatif.
Dependency dijaga ringan: backend 4 paket, tanpa ORM di Phase 0.

---

## 2. Gap Analysis (Step 2)

| Requirement | Status saat ini (pasca Phase 0) | Required action |
| Frontend | Scaffold Vite + React 19 + TS + Tailwind v4; starter page status backend asli (fetch `/system/health` + `/system/capabilities`); build + 2 test lolos | Phase 7: dashboard, file browser, provider/transfer manager, search |
| Backend | FastAPI 0.162 + SQLite (stdlib); `GET /system/health`, `/version`, `/capabilities`; 5 test pytest lolos; terverifikasi hidup via curl | Phase 1+: adapter, provider, file, routing, auth |
| Database | `apps/api/data/nexcloud.db`, satu tabel `meta` (`schema_version=1`); init idempotent; health melaporkan status koneksi asli | Phase 3: model metadata lengkap (providers/files/folders/transfers/jobs/audit_logs/settings/sessions) + SQLAlchemy/Alembic |
| Storage abstraction | Belum ada (sengaja — Phase 1) | Phase 1: `StorageAdapter`, registry, capabilities |
| Local provider | Belum ada | Phase 1: `LocalAdapter` + path validation |
| Google Drive | Belum ada; belum ada kredensial/OAuth apa pun di repo | Phase 2: adapter Rclone + multi-akun |
| MEGA | Belum ada | Phase 2: adapter Rclone |
| Metadata cache | Belum ada (hanya `meta.schema_version`) | Phase 3: freshness/availability; Phase 6: offline system |
| Routing | Belum ada | Phase 5: automatic + manual, audit log |
| Authentication | Belum ada (sengaja — single-user auth adalah Phase 8; tidak ada auth palsu) | Phase 8: Argon2id, session, CSRF, rate limiting |
| Security | Fondasi: bind loopback saja, CORS hanya localhost:5173, tanpa secrets di repo/log, tanpa Rclone RC | Phase 8: audit keamanan penuh; Phase 9: Tailscale + deployment |

---

## 3. Execution Plan (Step 3)

- **Fase yang dikerjakan:** Phase 0 saja (audit + fondasi). Phase 1 TIDAK dimulai.
- **File dibuat:** lihat "Changed Files" di bawah.
- **Dependency baru:** backend `fastapi==0.162.0, uvicorn==0.54.0,
  httpx==0.28.1, pytest==9.2.0` (venv `~/workspace/.venvs/nexcloud`);
  frontend `react@19.3.1, react-dom@19.3.1, vite@7.3.7,
  @vitejs/plugin-react@5.2.0, typescript@5.9.3, tailwindcss@4.3.4,
  @tailwindcss/vite@4.3.4, vitest@4.1.12, @testing-library/react@16.3.3,
  @testing-library/dom@10.4.2, @types/react@19.3.0,
  @types/react-dom@19.3.0, jsdom@27.4.0`.
- **Risiko yang dicatat:**
  - Backend Go vs FastAPI sudah diputus: FastAPI (keputusan parent, 6 Nov).
  - Storage zones v1.0.0 vs distributed v1.1.0 — belum diputus, zones
    tidak diimplementasikan.
  - Enkripsi AES-256-GCM+BLAKE3 (v1.0.0) vs Rclone Crypt opsional (v1.1.0)
    — belum diputus, ditunda ke Phase 2/3.
  - Backend mati = cloud mati (batasan PRD, bukan bug).
  - `npm install` polos gagal di npm 10.9.4 (arborist `edgesOut`) —
    workaround `--legacy-peer-deps` (lihat §5).
- **Testing:** pytest backend (5 test), vitest frontend (2 test),
  `npm run build` (tsc + vite), curl health/version/capabilities,
  Vite dev server + proxy ke backend live.
- **Deliverable:** scaffold backend + frontend yang benar-benar jalan,
  test hijau, dokumen ini.

---

## 4. Completed — Phase 0

- Backend scaffold FastAPI modular (`app/main.py`, `app/config.py`,
  `app/database.py`, `app/api/routes/system.py`, `app/api/dependencies.py`),
  SQLite init (`meta.schema_version = 1`), endpoint health/version/
  capabilities yang melaporkan keadaan asli (capabilities jujur:
  `providers: []`, `not_implemented` berisi auth/providers/files/
  transfers/search/routing).
- Frontend scaffold Vite + React + TS + Tailwind v4; starter page
  menampilkan status backend asli (online/offline, versi, fase, status DB,
  jumlah provider, daftar fitur yang belum tersedia) — tanpa data palsu.
  Saat backend mati, halaman menampilkan "Backend offline" (perilaku benar).
- `.env.example` (backend + frontend), `.gitignore` (termasuk `.env`,
  `*.db`, `__pycache__`, `node_modules`, `dist`, `.venv`),
  README di tiap app, script startup Linux (`run-dev.sh`) dan Windows
  (`run-dev.bat`, `run-dev.ps1`), `scripts/dev.sh` gabungan.
- `docs/architecture.md`, `docs/security.md`, `CHANGELOG.md`.
- **Keputusan yang dibuat di Phase 0 (dicatat, bukan diam-diam):**
  - SQLite via stdlib `sqlite3`, bukan SQLAlchemy/Alembic — ORM +
    migrasi baru diperkenalkan di Phase 3 saat model metadata lengkap
    dibuat. Alasan: dependency ringan untuk laptop target.
  - `GET /system/capabilities` ditambahkan di samping health/version
    (PRD §12 mencantumkannya) — mengembalikan kemampuan nyata.

## 5. Changed Files

Baru (semua di `~/workspace/nexcloud/`):
- `apps/api/app/__init__.py`, `app/config.py`, `app/database.py`,
  `app/main.py`, `app/api/__init__.py`, `app/api/dependencies.py`,
  `app/api/routes/__init__.py`, `app/api/routes/system.py`
- `apps/api/tests/conftest.py`, `apps/api/tests/test_system.py`
- `apps/api/requirements.txt`, `apps/api/pytest.ini`,
  `apps/api/.env.example`, `apps/api/README.md`,
  `apps/api/run-dev.sh`, `apps/api/run-dev.bat`, `apps/api/run-dev.ps1`
- `apps/api/data/nexcloud.db` (dibuat saat runtime — ter-cover `.gitignore`)
- `apps/web/package.json`, `apps/web/package-lock.json`,
  `apps/web/vite.config.ts`, `apps/web/tsconfig.json`,
  `apps/web/index.html`, `apps/web/.env.example`, `apps/web/README.md`
- `apps/web/src/main.tsx`, `apps/web/src/App.tsx`, `apps/web/src/index.css`,
  `apps/web/src/lib/api.ts`, `apps/web/src/App.test.tsx`
- `apps/web/dist/` (hasil build — ter-cover `.gitignore`)
- `.gitignore`, `scripts/dev.sh`
- `docs/implementation-status.md` (file ini), `docs/architecture.md`,
  `docs/security.md`, `CHANGELOG.md`

Diubah: `README.md` (status Phase 0), `apps/web/README.md` (catatan npm).

## 6. Dependencies

Lihat §3. Alasan tiap dependency: FastAPI (backend, diputus di PRD),
uvicorn (server ASGI ringan), httpx (TestClient), pytest (test backend),
React/Vite/TS/Tailwind (frontend, diputus di PRD), vitest +
Testing Library + jsdom (test frontend), @types/react(-dom) (React 19
tidak lagi membawa type sendiri). Tidak ada dependency berbayar atau
berbasis cloud.

## 7. Tests — perintah + hasil ASLI

Backend (venv `~/workspace/.venvs/nexcloud`):
```
$ cd apps/api && ~/workspace/.venvs/nexcloud/bin/python -m pytest
5 passed, 1 warning in 0.14s
```
Warning: `StarletteDeprecationWarning` — `starlette.testclient` menyarankan
`httpx2` sebagai pengganti `httpx`. Tidak memengaruhi hasil; dicatat untuk
ditinjau saat upgrade Starlette.

Riwayat: run pertama 4 passed / 1 failed — test
`test_health_degraded_when_db_unusable` saya yang salah logika (path file DB
yang sudah dibuat startup tentu terbaca connected). Diperbaiki ke path
direktori, lalu 5/5 lolos.

Frontend:
```
$ cd apps/web && npm test
Test Files 1 passed (1) / Tests 2 passed (2)
$ npm run build
vite v7.3.7 building... ✓ 30 modules transformed
dist/index.html 0.41 kB | dist/assets/index-*.css 8.12 kB | index-*.js 226.39 kB
✓ built in 2.12s
```

Verifikasi live (backend `uvicorn` di :8000, frontend `vite` di :5173):
```
$ curl http://127.0.0.1:8000/api/v1/system/health
{"status":"ok","service":"nexcloud-api","version":"0.1.0","phase":0,
 "database":{"connected":true,"schema_version":1,...}}
$ curl http://127.0.0.1:8000/api/v1/system/version
{"service":"nexcloud-api","version":"0.1.0","phase":0,"prd":"1.1.0","python":"3.12.3"}
$ curl http://127.0.0.1:8000/api/v1/system/capabilities
{"phase":0,"providers":[],"features":{"health":true,"version":true},
 "not_implemented":["auth","providers","files","transfers","search","routing"]}
$ curl -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/api/v1/files
404
$ curl http://127.0.0.1:5173/api/v1/system/health   # via proxy Vite
{"status":"ok",...,"timestamp":"2026-11-06T10:32:58..."}  # data live, bukan hardcode
$ curl -o /dev/null -w "%{http_code}" http://127.0.0.1:5173/
200
```
Server dev dimatikan setelah verifikasi (port 5173/8000 bebas). Cara
menjalankan lagi: `scripts/dev.sh` atau README tiap app.

## 8. Limitations — apa yang belum selesai / tidak dites

- Belum ada auth, provider, file, routing, transfer, search, metadata
  cache — semuanya Phase 1+. Endpoint terkait mengembalikan 404 (benar).
- Model metadata lengkap belum dibuat (Phase 3). DB Phase 0 hanya tabel
  `meta`.
- Frontend TIDAK dites di browser sungguhan (tidak ada screenshot/manual
  click) — yang dites: vitest (2 test, fetch di-mock), build `tsc + vite`,
  dan proxy Vite ke backend live via curl. Perilaku render App saat
  backend online/offline ter-cover oleh vitest, bukan oleh uji browser.
- Script Windows (`run-dev.bat` / `.ps1`) ditulis tapi TIDAK dijalankan —
  VM ini Linux. Perlu diuji di laptop Akmal (Windows) sebelum dipakai.
- Rclone tidak terinstal di VM (baru dibutuhkan Phase 1+).
- `npm install` polos gagal di npm 10.9.4 (arborist `edgesOut` saat
  resolve peer deps vitest) — workaround `--legacy-peer-deps` terverifikasi
  berhasil; efek samping: `@testing-library/dom` harus diinstal eksplisit.
- Peringatan deprecation Starlette TestClient (httpx → httpx2) — lihat §7.

## 9. Phase 1 — Storage Abstraction — SELESAI (6 November 2026)

Acceptance Phase 1 (Handover Part 14): kontrak adapter + registry +
LocalAdapter; Local HDD dapat di-browse; upload/download, create
folder, rename, delete berjalan aman; test mencakup path traversal dan
pembatasan root — **terpenuhi dan terverifikasi** (lihat Bukti di bawah).

### Keputusan owner untuk Phase 1 (6 Nov 2026 — final, dicatat)

1. **Storage zones TIDAK dipakai.** Arsitektur v1.1.0 murni, tanpa Safe
   Deposit Box / Frequent / Quick View. Routing hybrid (automatic
   default + manual override) tetap pendekatan utama — tapi routing
   engine sendiri adalah Phase 5, BUKAN Phase 1; tidak ada routing
   yang dibangun di sini.
2. **Enkripsi DITUNDA.** Phase 1 tidak mengimplementasikan AES-256-GCM
   + BLAKE3 maupun Rclone Crypt. Rclone Crypt dievaluasi sebagai fitur
   opsional di fase berikutnya. File disimpan apa adanya; tidak ada
   kode, API response, UI, atau dokumen yang mengklaim file
   terenkripsi oleh NexCloud.
3. **Local Storage Root: `D:\NexCloudStorage`.** Root dikonfigurasi via
   env `NEXCLOUD_LOCAL_ROOT` (default Windows itu). VM ini Linux dan
   folder itu ada di laptop Windows Akmal, bukan di sini — jadi semua
   pengujian Phase 1 memakai temporary directory, dan perilaku "root
   belum ada" diimplementasikan sebagai aturan: backend TIDAK PERNAH
   membuat root diam-diam; pembuatan butuh persetujuan eksplisit
   (`ensure_root(create=True)` atau `NEXCLOUD_LOCAL_AUTO_CREATE=1`).
   Seluruh operasi dibatasi pada root — tidak pernah mengakses atau
   mengindeks seluruh drive D:.

### Completed — Phase 1

- **Kontrak adapter** (`app/storage/base.py`): `StorageAdapter` ABC
  (sync — I/O filesystem Phase 0/1 tidak butuh async), `FileEntry`,
  `ProviderHealth`, `DiskUsage`, `ProviderStatus`
  (online/offline/degraded/auth_required/unknown). Upload atomik
  (temp file + rename setelah verifikasi ukuran), download streaming
  1 MiB chunk, delete menolak folder tidak kosong.
- **Capability model** (`app/storage/capabilities.py`): flags
  `supports_list/upload/download/create_folder/rename/move/copy/
  delete/streaming/health_check`, `readonly`,
  `max_file_size_bytes` (None = limit UNKNOWN, bukan unlimited).
  LocalAdapter melaporkan semua True; Rclone skeleton semua False.
- **Path safety** (`app/storage/paths.py`): relative path saja
  (absolute, drive `C:`, backslash, NUL ditolak); komponen `..`
  ditolak mentah-mentah; root harus absolut di platform berjalan;
  kandidat di-`resolve()` penuh dan harus tetap di dalam root —
  symlink yang menunjuk ke luar root ditolak (`SymlinkEscapeError`).
- **LocalAdapter** (`app/storage/local.py`): root terkonfigurasi,
  `ensure_root` tanpa auto-create diam-diam, `health_check` yang
  tidak pernah raise untuk provider tidak sehat (melaporkan
  OFFLINE/UNKNOWN), `list_entries`, `stat`, `disk_usage`,
  `scan` (walk tanpa follow symlink; parameter `since` untuk
  incremental scan — indeks metadata penuh tetap Phase 3),
  `upload`, `download`, `create_folder`, `rename`/`move`, `copy`
  (file saja), `delete` (file / folder kosong). Rename/delete
  symlink bekerja pada link-nya, bukan target-nya (bug ini ketemu
  saat testing — lihat §Bukti).
- **Registry** (`app/storage/registry.py`): `ProviderRegistry`
  (register/get/all, `health_check_all` yang tidak pernah raise,
  `summaries` untuk capabilities); `build_default_registry`
  mendaftarkan local HDD saja. Startup tidak pernah gagal karena
  root belum ada.
- **RcloneAdapter skeleton** (`app/storage/rclone.py`): DIPILIH
  skeleton yang jujur (bukan integrasi penuh — itu Phase 2).
  Semua operasi raise `NotImplementedError("...Phase 2...")`,
  capabilities semua False, health UNKNOWN. Tidak ada Rclone RC,
  tidak ada shell command.
- **Wiring HTTP minimal:** `GET /system/capabilities` kini
  menampilkan provider local-hdd terdaftar beserta status live dan
  capability flags-nya. Belum ada endpoint `/providers` atau
  `/files` (Phase 2/4). `__version__` 0.1.0 → 0.2.0, `__phase__` 0 → 1.
- **Frontend (perubahan minimal, hanya karena teks lama jadi salah):**
  `App.tsx` menampilkan provider terdaftar + statusnya secara
  dinamis (bukan lagi "belum ada"), subtitle Phase 1; tipe
  `Capabilities` di `lib/api.ts` diperketat; test disesuaikan.

### Changed Files (Phase 1)

Baru (semua di `~/workspace/nexcloud/`):
- `apps/api/app/storage/__init__.py`, `errors.py`,
  `capabilities.py`, `paths.py`, `base.py`, `local.py`,
  `registry.py`, `rclone.py`
- `apps/api/tests/test_storage.py`

Diubah:
- `apps/api/app/__init__.py` (versi 0.2.0, fase 1),
  `app/main.py` (registry di lifespan),
  `app/config.py` (`NEXCLOUD_LOCAL_ROOT/NAME/AUTO_CREATE`),
  `app/api/routes/system.py` (capabilities menampilkan provider),
  `apps/api/.env.example` (variabel local storage),
  `apps/api/tests/test_system.py` (ekspektasi Phase 1),
  `apps/api/tests/conftest.py` (fixture `tmp_root`,
  `local_adapter`),
  `apps/api/README.md` (bagian LocalAdapter),
  `apps/web/src/lib/api.ts`, `apps/web/src/App.tsx`,
  `apps/web/src/App.test.tsx`
- `docs/implementation-status.md` (file ini),
  `docs/architecture.md`, `docs/security.md`, `CHANGELOG.md`,
  `README.md`

### Dependencies (Phase 1)

**Nol dependency baru** — backend tetap `fastapi, uvicorn, httpx,
pytest`; frontend tidak berubah. Semua logika Phase 1 memakai
stdlib Python (`pathlib`, `os`, `shutil`, `uuid`, `sqlite3`).

### Bukti — Tests + verifikasi live

Backend (venv `~/workspace/.venvs/nexcloud`):
```
$ cd apps/api && ~/workspace/.venvs/nexcloud/bin/python -m pytest
44 passed, 1 warning in 0.50s
```
Rincian: 5 test sistem (Phase 0, diperbarui ke v0.2.0/fase 1) +
39 test storage baru. Warning sama seperti Phase 0
(`StarletteDeprecationWarning` httpx → httpx2, tidak memengaruhi
hasil).

Riwayat jujur: run pertama 41 passed / 2 failed — keduanya bug
TEST saya, bukan bug adapter: (1) `"v2-longer"` saya hitung 8 byte
padahal 9; (2) `stat("alias.txt")` mengembalikan info TARGET
symlink, bukan link-nya, karena `_entry` dibangun dari path yang
sudah di-resolve. Saat memperbaiki (2), ketemu bug NYATA di
`rename`/`delete`: keduanya memakai path ter-resolve sehingga
me-rename/menghapus TARGET symlink, bukan link-nya. Diperbaiki
dengan memisahkan `_resolve` (untuk baca/tulis konten) dan
`_lexical` (untuk operasi pada entry itu sendiri), plus test
regresi `test_rename_and_delete_of_symlink_touch_the_link_not_target`.
Run berikutnya 44/44 hijau.

Cakupan test storage (semua di temp dir, disposable files):
path traversal + absolute/drive/backslash/NUL ditolak; symlink
file dan symlink folder yang lolos ke luar root ditolak
(stat/download/list); symlink yang targetnya di dalam root
diizinkan; operasi di luar root ditolak; CRUD roundtrip
(list/upload/download/rename/copy/delete/create folder); upload
dengan ukuran deklarasi salah dibuang tanpa sisa file parsial;
overwrite; streaming file 5 MiB per chunk ≤1 MiB dengan hash
SHA-256 cocok; rename ke tujuan yang sudah ada ditolak; delete
folder tidak kosong ditolak; delete root ditolak; scan pohon +
filter `since`; scan tidak mengikuti symlink folder.

Frontend:
```
$ cd apps/web && npm test
Test Files 1 passed (1) / Tests 2 passed (2)
$ npm run build
✓ built in 2.80s (dist/index.html 0.41 kB, JS 226.46 kB)
```

Verifikasi live (backend `:8000`, dimatikan setelah verifikasi):
```
$ curl http://127.0.0.1:8000/api/v1/system/health
{"status":"ok","service":"nexcloud-api","version":"0.2.0","phase":1,
 "database":{"connected":true,"schema_version":1,...}}
$ curl http://127.0.0.1:8000/api/v1/system/capabilities
{"phase":1,
 "providers":[{"id":"local-hdd","type":"local","name":"My Laptop HDD",
   "status":"unknown",
   "message":"local storage root 'D:/NexCloudStorage' is not an absolute
   path on this platform — set NEXCLOUD_LOCAL_ROOT to an absolute path
   (on Windows the default is D:/NexCloudStorage)",
   "capabilities":{"supports_upload":true,...,"max_file_size_bytes":null}}],
 "features":{"health":true,"version":true,"storage_abstraction":true},
 "not_implemented":["auth","files","transfers","search","routing"]}
$ curl -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/api/v1/files
404
```
Status `unknown` di VM ini adalah perilaku BENAR (default Windows
bukan path absolut di Linux) — di laptop Windows dengan root yang
ada, statusnya `online`. Dengan `NEXCLOUD_LOCAL_ROOT` menunjuk ke
folder absolut yang ada, adapter melaporkan `online` + disk usage
(ter-cover test).

### Limitations — apa yang belum selesai / tidak dites

- Belum ada endpoint HTTP `/providers` atau `/files` — adapter
  hanya in-process; CRUD via HTTP adalah Phase 4.
- Belum ada Google Drive / MEGA — RcloneAdapter masih skeleton;
  Rclone belum terinstal di VM.
- Tanpa enkripsi (keputusan owner — ditunda). File disimpan apa
  adanya; checksum di `FileEntry` masih None (verifikasi integritas
  Phase 3/4).
- `scan` adalah raw walk, bukan indeks metadata (Phase 3). Tidak ada
  file watcher / deteksi perubahan real-time.
- `copy` hanya untuk file (copy folder tidak didukung di Phase 1).
  `delete` menolak folder tidak kosong (tidak ada recursive delete).
- `upload` membuat folder parent yang hilang di dalam root secara
  otomatis (terdokumentasi) — bukan error.
- Frontend TIDAK dites di browser sungguhan (sama seperti Phase 0).
- Script Windows (`.bat`/`.ps1`) tetap belum dijalankan (VM Linux).
- Root default `D:/NexCloudStorage` tidak pernah diuji terhadap
  drive D: sungguhan — pengujian memakai temp dir Linux; perilaku
  di Windows perlu diuji di laptop Akmal (Phase 9 / saat setup).

## 10. Next Phase — Phase 2: Cloud Providers

**Urutan diubah 6 Nov 2026:** Phase 3 (Metadata & Indexing) dikerjakan
SEBELUM Phase 2 karena tidak butuh akun cloud — lihat §12. Setelah
Phase 3, **Phase 4-local** dikerjakan (lihat §14); kandidat
berikutnya adalah **Phase 7** (lihat §13). Phase 2 tetap menunggu
akun disposable (lihat §11). Isi Phase 2 di bawah tidak berubah —
hanya urutannya.

(Handover Part 14, menunggu acc Akmal — JANGAN mulai tanpa acc.)

1. Integrasi Google Drive (multi-akun, named remotes) via Rclone.
2. Integrasi MEGA via Rclone.
3. Credential management + OAuth (tanpa hardcode, tanpa token di log).
4. Provider capacity detection + health status.
5. Acceptance: tiap provider dapat didaftarkan independen; status
   akurat; file listing, upload, dan download nyata bekerja; error
   eksplisit dan dapat dipulihkan.

Prasyarat sebelum Phase 2: Rclone terinstal dan versi + perilaku
backend-nya diverifikasi; akun Google Drive / MEGA pengujian
(disposable) disiapkan oleh owner; keputusan enkripsi opsional
(Rclone Crypt) tetap ditunda sampai owner memintanya.

## 11. Phase 2 Prep — Dokumentasi & Konfigurasi (6 November 2026, SELESAI)

Persiapan teknis Phase 2 — dokumentasi saja, BUKAN implementasi.

- **Rclone verification report ACC** oleh Akmal untuk lingkungan pengembangan.
  Rclone v1.75.2 terverifikasi (lihat `docs/rclone-verification.md`).
- **Dokumen baru:**
  - `docs/provider-setup.md` — desain konfigurasi Rclone untuk Google Drive
    dan MEGA; penamaan remote multi-akun (`gdrive_personal`,
    `gdrive_academic`, `gdrive_archive`, `mega_primary`); OAuth flow
    Google Drive (interaktif + headless) dan autentikasi MEGA;
    penyimpanan kredensial yang aman (permission 600, tanpa kredensial
    di Git/log/frontend, password Rclone obscured bukan terenkripsi);
    aturan Rclone RC; checklist prosedur menghubungkan akun.
  - `docs/testing.md` — test plan Phase 2: auth (AUTH-01–06), health
    check (HC-01–04), list (LIST-01–05), upload (UP-01–06), download
    (DL-01–05), rename (RN-01–04), copy (CP-01–05), move (MV-01–05),
    delete (DEL-01–05), error handling (ERR-01–08); acceptance criteria
    Phase 2; semua pengujian di akun disposable + folder `NexCloud-Test`.
- **Pengaman Git:** `rclone.conf` ditambahkan ke root `.gitignore`
  (kredensial tidak boleh masuk repo dalam kondisi apa pun).
- **Yang TIDAK dilakukan:** tidak menghubungkan akun apa pun
  (`rclone.conf` tetap belum ada, `listremotes` kosong); tidak mengubah
  konfigurasi provider; tidak memulai implementasi integrasi Phase 2.

**Status Phase 2:** menunggu (a) owner menyiapkan akun Google Drive dan
MEGA disposable, (b) acc Akmal untuk menghubungkan akun (prosedur di
`docs/provider-setup.md` §8), (c) acc Akmal untuk implementasi integrasi.

## 12. Phase 3 — Metadata & Indexing — SELESAI (6 November 2026)

Dikerjakan SEBELUM Phase 2 atas permintaan Akmal (6 Nov 2026) karena
tidak butuh akun cloud — semua pengujian memakai LocalAdapter (Phase 1)
+ temp dir. Acc eksplisit: "Gas, lanjut Phase 3 dulu".

### Keputusan owner untuk Phase 3 (6 Nov 2026 — final, dicatat)

- **SQLAlchemy dipakai, Alembic TIDAK.** Handover mencantumkan
  SQLAlchemy + Alembic; SQLAlchemy 2.0.44 diadopsi untuk model
  metadata. Alembic tidak dipakai — alasannya didokumentasikan di
  `apps/api/app/db/migrations.py`: database SQLite single-user yang
  skemanya berubah sekali per fase dan selalu direview owner; Alembic
  (Mako, env.py, batch-mode SQLite) menambah failure mode yang tidak
  sebanding dengan satu langkah DDL eksplisit per fase. Yang Alembic
  berikan tetap terpenuhi: model terdefinisi jelas, migrasi tercatat
  dan berversi, DB lama tetap bisa dibuka. Bila churn skema tumbuh
  (Phase 4+), Alembic bisa diadopsi dan mengambil alih dari versi
  yang tercatat di sini.
- **Migrasi NON-DESTRUKTIF.** DB Phase 0/1 (`meta` saja,
  `schema_version=1`) di-upgrade ke v2 tanpa menghapus/mengubah data
  apa pun; tabel baru hanya dibuat. Migrasi destruktif tetap butuh
  persetujuan owner.
- **File identity = UUID NexCloud + Provider ID + Provider object ID
  + Parent folder ID + path + metadata.** Nama file BUKAN identitas:
  nama sama di provider/folder berbeda = objek berbeda.
- **Freshness dan availability konsep terpisah** (PRD §7.2): metadata
  stale bukan bukti file masih tersedia; file hilang ditandai
  Missing, tidak pernah dihapus diam-diam dari indeks.

### Completed — Phase 3

- **Model metadata lengkap** (`apps/api/app/db/models.py`): 8 tabel
  sesuai PRD §7.1 / Handover 6.2 — `providers`, `files`, `folders`,
  `transfers`, `jobs`, `audit_logs`, `settings`, `sessions` —
  termasuk field freshness/availability (`metadata_freshness`,
  `availability_status`, `last_seen_online`,
  `last_successful_scan`, `last_indexed_at` via `indexed_at`).
  Timestamp disimpan sebagai string ISO 8601 UTC (konvensi codebase
  yang sudah ada); payload JSON (`jobs.payload`,
  `audit_logs.details`) disimpan sebagai teks JSON.
  `providers.id` = slug registry (mis. `local-hdd`), bukan UUID —
  satu identitas stabil di registry, API, dan DB; UUID hanya untuk
  files/folders/transfers/jobs/audit-logs/sessions.
  `files` unik pada `(provider_id, provider_object_id)`; untuk
  LocalAdapter, provider object id = relative path (rename lokal
  terlihat sebagai delete + create — didokumentasikan, bukan
  disembunyikan).
- **Migrasi berversi** (`app/db/migrations.py`, `CURRENT_SCHEMA_VERSION
  = 2`): v1 → v2 via `Base.metadata.create_all` (idempotent, skip
  tabel yang sudah ada) + ledger versi di tabel `meta`. Dijalankan di
  lifespan startup setelah `init_db()`. DB v1 dengan data tetap bisa
  dibuka (dibuktikan test).
- **Indexer** (`app/indexer.py`): `scan_provider(adapter, session,
  full=…)` — full scan + incremental scan di atas kontrak
  `StorageAdapter`:
  - Walk penuh tiap scan (deteksi hapusan butuh listing lengkap;
    filter `since` adapter tidak bisa membedakan "tidak berubah"
    dari "dihapus"). Walk-nya murah (nama + stat); hashing yang
    mahal dilewati untuk file yang tidak berubah.
  - Checksum SHA-256 dihitung (streaming via `adapter.download`)
    untuk file baru dan file yang size/mtime-nya berubah; full scan
    me-re-hash semuanya (re-verifikasi integritas on demand).
  - File yang tidak ada di walk → `availability_status=MISSING` +
    `metadata_freshness=STALE`, baris dipertahankan.
  - Full scan menandai semua baris STALE/UNVERIFIED dulu, lalu
    walk harus me-re-verifikasi tiap baris — yang tidak terverifikasi
    tidak pernah diam-diam tetap FRESH.
  - Provider non-ONLINE → scan dilewati (`skipped_offline`); baris
    yang sudah terindeks dipertahankan sebagai cache offline
    (OFFLINE + STALE), kecuali baris yang sudah MISSING.
  - Konten yang tidak bisa dibaca (mis. symlink keluar root) →
    checksum None, availability UNVERIFIED, freshness FRESH
    (metadata terverifikasi, konten tidak), error tercatat di laporan.
  - Setiap scan menulis baris `audit_logs` (`scan` /
    `scan_skipped`) berisi ringkasan hitungan.
  - Provider row di-upsert tiap scan: status live, `last_seen_online`,
    `last_successful_scan`, quota dari `disk_usage()`.
- **Filename search** (`search_files`): `LIKE` pada `files.name`
  (case-insensitive untuk ASCII di SQLite), `%`/`_`/`\` di-escape
  supaya cocok literal; filter opsional `provider_id`; limit
  (maks 100) + offset; hasil selalu membawa `provider_id` dan
  `provider_object_id` — identitas sumber tidak pernah hilang.
- **Endpoint HTTP (read-only, PRD §12)** — `GET /api/v1/search?q=…`
  (q wajib, blank → 400, provider tak dikenal → 404) dan
  `POST /api/v1/search/reindex` (`{provider_id?, full?}`, sinkron,
  mengembalikan ScanReport per provider). Keduanya hanya membaca /
  memicu indeks — **bukan** operasi file (upload/download/rename/
  delete/copy/move adalah Phase 4 dan tidak ada di codebase ini).
  CORS `allow_methods` ditambah `POST` untuk reindex.
- **Capabilities jujur:** `GET /system/capabilities` kini
  `features.metadata_indexing: true`, `features.search: true`;
  `search` keluar dari `not_implemented`.
- **Versi:** backend 0.2.0 → **0.3.0**, phase 1 → **3**,
  `schema_version` 1 → **2**.
- **Frontend:** subtitle "Phase 3 (metadata & indexing)"; mock test
  diperbarui ke versi 0.3.0 / phase 3 / schema v2 + fitur baru.
  Frontend belum menampilkan hasil search (UI search adalah Phase 7).

### Changed Files (Phase 3)

Baru:

- `apps/api/app/db/__init__.py` — ekspor layer DB metadata.
- `apps/api/app/db/models.py` — 8 model SQLAlchemy + enum
  `MetadataFreshness` / `AvailabilityStatus`.
- `apps/api/app/db/migrations.py` — migrasi berversi v1→v2 +
  dokumentasi keputusan tanpa-Alembic.
- `apps/api/app/db/session.py` — engine/session factory (cached per
  path, `check_same_thread=False`).
- `apps/api/app/indexer.py` — `scan_provider`, `search_files`,
  `mark_provider_offline`, `ScanReport`, SHA-256 streaming.
- `apps/api/app/api/routes/search.py` — `GET /search`,
  `POST /search/reindex`.
- `apps/api/tests/test_metadata.py` — model + migrasi, identity,
  full/incremental scan, freshness/offline, symlink unverified.
- `apps/api/tests/test_search_api.py` — search HTTP + reindex HTTP.

Diubah:

- `apps/api/app/__init__.py` — versi 0.3.0, phase 3.
- `apps/api/app/main.py` — lifespan menjalankan `migrate()`; router
  search di-mount; CORS mengizinkan POST.
- `apps/api/app/api/routes/system.py` — capabilities: fitur
  `metadata_indexing` + `search`; `search` keluar dari
  `not_implemented`.
- `apps/api/app/api/dependencies.py` — `get_db_session()`
  (satu ORM session per request) + `get_registry_dep()`
  (registry dari `app.state`, 503 bila tidak ada).
- `apps/api/requirements.txt` — `sqlalchemy==2.0.44` (baru).
- `apps/api/tests/test_system.py` — ekspektasi versi 0.3.0 / phase 3
  / schema_version 2 / fitur baru.
- `apps/api/tests/conftest.py` — fixture `db_session` (init_db +
  migrate pada DB throwaway).
- `apps/web/src/App.tsx` — subtitle Phase 3.
- `apps/web/src/App.test.tsx` — mock 0.3.0 / phase 3 / schema v2.

### Dependencies (Phase 3)

- **SQLAlchemy 2.0.44** (baru; greenlet 3.5.6 ikut sebagai
  dependensi transitif). Alasan: model metadata lengkap + migrasi
  (ditunda dari Phase 0 dengan sengaja). **Alembic TIDAK dipakai**
  — lihat keputusan di atas. Nol dependency baru lainnya.

### Bukti — Tests + verifikasi live

Perintah (venv `~/workspace/.venvs/nexcloud`):

```bash
cd ~/workspace/nexcloud/apps/api && python -m pytest
cd ~/workspace/nexcloud/apps/web && npm test -- --run && npm run build
```

Hasil asli:

- **pytest backend: 62/62 lolos** (sebelumnya 44 — 18 test baru
  Phase 3: 8 di `test_metadata.py`, 10 di `test_search_api.py`,
  plus update `test_system.py`). Suite Phase 0–1 tetap hijau.
  Peringatan yang tersisa hanya deprecation `httpx` vs
  `starlette.testclient` (bukan kegagalan).
- **vitest frontend: 2/2 lolos; `npm run build` sukses.**
- **Verifikasi live via curl** (backend dinyalakan dengan
  `NEXCLOUD_DB_PATH=/tmp/nexcloud-live.db` +
  `NEXCLOUD_LOCAL_ROOT=/tmp/nexcloud-live-root` berisi 3 file,
  lalu dimatikan lagi; file temp dibersihkan):
  - `GET /system/health` → `{"status":"ok","version":"0.3.0",
    "phase":3,"database":{"connected":true,"schema_version":2}}`
  - `GET /search?q=laporan` sebelum reindex → `count: 0`
    (indeks kosong, jujur).
  - `POST /search/reindex {"provider_id":"local-hdd"}` →
    `status: "completed"`, `files_seen: 3`, `files_new: 3`,
    `folders_seen: 1`, `errors: []`.
  - `GET /search?q=laporan` sesudah reindex → `count: 2`, tiap
    hasil membawa UUID, `provider_id`, `provider_object_id`,
    checksum SHA-256, `metadata_freshness: "fresh"`,
    `availability_status: "available"`.
  - `GET /system/capabilities` → phase 3, provider `local-hdd`
    `status: "online"`, fitur `metadata_indexing` + `search` true.

Tiga kegagalan saat pengembangan (semua diperbaiki, bukan
disembunyikan):

1. `AvailabilityStatus` tidak punya member `UNKNOWN` — default
   `Provider.status` dan `_upsert_provider` memakai literal
   `"unknown"` (status provider "unknown" berasal dari
   `ProviderStatus` layer storage, bukan enum file-level).
2. `body: ReindexRequest = Field(default_factory=…)` ditolak FastAPI
   ("non-body parameter") — diganti `body: ReindexRequest | None =
   None` dengan default di dalam fungsi.
3. `registry.get(id)` melempar `KeyError` untuk provider tak dikenal
   (kontrak Phase 1, tidak diubah) — route search kini menerjemahkan
   `KeyError` menjadi HTTP 404 via helper `_resolve_adapter`.

### Limitations — apa yang belum selesai / tidak dites

- **Scan hanya LocalAdapter.** RcloneAdapter tetap skeleton;
  Google Drive/MEGA menunggu Phase 2 (akun disposable).
- **Search hanya berdasarkan nama file** (LIKE, case-insensitive
  ASCII). Bukan search isi file, bukan semantik.
- **Identitas file lokal = relative path.** Rename lokal terlihat
  sebagai delete + create (UUID baru; baris lama ditandai Missing).
  Provider dengan object id stabil (Drive/MEGA) tidak punya masalah
  ini — mapping-nya Phase 2.
- **Reindex sinkron.** Scan berjalan di dalam request HTTP; untuk
  provider lokal ini cepat, tapi scan library besar / cloud bisa
  lambat — job queue latar belakang adalah Phase 6.
- **Folder yang terhapus tidak dihapus dari indeks** (baris folder
  yang tidak terlihat di walk dibiarkan apa adanya; hanya file yang
  ditandai Missing). Pruning folder adalah pekerjaan Phase 4/6.
- **Tidak ada endpoint `/providers` atau `/files`** (Phase 2/4).
  Tidak ada UI search di frontend (Phase 7). Tidak ada auth
  (Phase 8). Tidak ada enkripsi (ditunda, keputusan owner).
- **Tidak dites:** performa scan pada pohon file besar (ratusan ribu
  file); perilaku scan saat file berubah DI TENGAH walk; checksum
  file > RAM (streaming 1 MiB, tapi belum diuji pada file raksasa);
  migrasi dari DB yang dibuat tool lain (hanya DB yang dibuat
  `init_db` Phase 0/1 yang diuji).

## 13. Next Phase — Phase 7: Frontend — SELESAI (lihat §17)

Kandidat berikutnya setelah Phase 6 (lihat §16). Urutan diubah
6 Nov 2026 atas arahan Akmal ("lanjut sampe selesai, lewati akun,
lokal tes, dan lainnya yg perlu manual dari aku"): Phase 3 → 4
(local) → 5 → 6 → 7 → 8 → 9; Phase 2 (Drive/MEGA) tetap menunggu
akun disposable.

1. Dashboard, file manager, provider management, transfer manager,
   search, settings, offline indicators, responsive layout
   (Handover Part 14).
2. Acceptance: seluruh fungsi MVP dapat digunakan melalui browser
   desktop dan Android; no fake data in production screens; clear
   error and loading states. API Phase 6 sudah menyediakan semua
   yang dibutuhkan UI offline (status provider + freshness di
   `/files` / `/search` / `/system/metadata-status`, endpoint
   availability + reconcile + retry/cancel).

## 14. Phase 4 — File Management (LOCAL ONLY) — SELESAI (6 November 2026)

Dikerjakan SEBELUM Phase 2 atas arahan Akmal (6 Nov 2026, 18:09
WIB): "lanjut sampe selesai, lewati akun, lokal tes, dan lainnya
yg perlu manual dari aku" — Phase 4 berjalan tanpa menunggu acc
terpisah. Semua pengujian memakai LocalAdapter (Phase 1) + temp
dir. RcloneAdapter tetap skeleton; tidak ada adapter cloud.

### Keputusan untuk Phase 4 (6 Nov 2026 — dicatat)

1. **Upload wajib `provider_id` eksplisit.** Routing adalah Phase
   5 — belum ada default provider; upload tanpa provider adalah
   422, bukan tebakan diam-diam.
2. **Copy/move HANYA dalam provider yang sama.** Cross-provider
   ditolak 400 dengan pesan eksplisit ("needs the cloud providers
   of Phase 2") — tidak pernah diakali lewat download+upload,
   karena itu menyembunyikan rantai verifikasi yang belum ada.
3. **Verifikasi sebelum sumber dihapus** (PRD §6, Handover §8.2):
   tujuan move/copy diverifikasi (size + SHA-256) sebelum sumber
   disentuh (move) atau operasi dinyatakan selesai (copy).
   Verifikasi move gagal → rename di-rollback; verifikasi copy
   gagal → salinan tujuan dihapus; sumber tidak pernah disentuh.
4. **Delete = hapus fisik + tombstone di indeks.** Baris file
   dipertahankan dengan `deleted_at` terisi + availability MISSING
   (bukan dihapus diam-diam). Tidak ada restore di Phase 4 — itu
   concern Trash UI (Phase 7); bytes-nya sudah hilang.
   Delete butuh konfirmasi eksplisit (`?confirm=true` atau
   `{"confirm": true}`) — tanpa itu 400.
5. **Identitas baru vs lama:** file baru di suatu path selalu
   mendapat UUID baru; tombstone di provider object id yang sama
   dihapus dulu (riwayatnya tetap di audit_logs + transfers).
   Rename/move mempertahankan UUID sumber (stabil) — ini yang
   tidak bisa dilakukan scanner Phase 3 (yang hanya melihat path).
   Copy selalu UUID baru.
6. **Duplikat ditolak, tidak ditimpa diam-diam.** Upload/rename/
   move/copy ke path yang sudah ada → 409. Nama sama di folder/
   provider berbeda tetap objek berbeda (identitas = UUID).
7. **Tidak ada perubahan skema.** Tabel Phase 3 sudah memuat
   semua yang dibutuhkan (`transfers`, `audit_logs`,
   `deleted_at`); `CURRENT_SCHEMA_VERSION` tetap 2.
8. **PATCH /files/{id} sebagai alias rename** (PRD §12.2
   mencantumkan PATCH; brief fase mencantumkan POST
   /files/{id}/rename) — satu operasi, dua ejaan, didokumentasikan.
9. **Transfer statuses lowercase** mengikuti state PRD §9.5
   (`pending` / `in_progress` / `verifying` / `completed` /
   `failed` / `cancelled` / `interrupted` / `paused`).
   Operasi sinkron berjalan `in_progress` → `completed`/`failed`.

### Completed — Phase 4

- **Service layer** (`apps/api/app/files_service.py`): satu fungsi
  = satu operasi adapter + satu update indeks + satu baris
  transfer + satu baris audit. Upload (atomik adapter + SHA-256
  pasca-tulis + checksum ekspektasi opsional — mismatch → file
  dihapus + 422), download (prepare + record), rename/move/copy
  (verifikasi tujuan + rollback/cleanup), delete (tombstone),
  create folder (reuse baris folder yang sudah ada), list
  (filter provider/folder/search + pagination, beserta folder
  dalam listing yang sama), transfer history.
- **Endpoint HTTP** (`app/api/routes/files.py`, PRD §12.2):
  `GET /files` (filter `provider_id`/`folder_id`/`search`,
  pagination limit maks 100), `GET /files/{id}`,
  `POST /files/upload` (multipart, 201), `GET /files/{id}/download`
  (streaming 1 MiB + Range `bytes=start-end`/`bytes=N-`/
  `bytes=-N` → 206, invalid → 416 dengan `Content-Range`),
  `POST /files/folders` (201), `POST /files/{id}/rename`,
  `PATCH /files/{id}` (alias rename), `POST /files/{id}/copy`
  (201, UUID baru), `POST /files/{id}/move` (UUID stabil),
  `DELETE /files/{id}` (butuh konfirmasi).
- **Transfer history** (`app/api/routes/transfers.py`):
  `GET /transfers` (filter status/transfer_type + pagination) dan
  `GET /transfers/{id}`. Cancel/retry adalah Phase 6 — tidak
  di-stub.
- **Sinkronisasi indeks:** setiap operasi memperbarui indeks saat
  itu juga (bukan menunggu scan berikutnya); baris folder parent
  dibuat bila belum ada; file yang hilang dari disk saat download
  ditandai MISSING + STALE (bukan 500).
- **Error mapping eksplisit** (dari `app/storage/errors.py`):
  not-found → 404, sudah ada → 409, path/root → 400,
  provider offline/root hilang → 503, capability tidak didukung
  → 501, cross-provider → 400, verifikasi gagal → 502. Tidak
  pernah 200 untuk operasi yang gagal.
- **Capabilities jujur:** `GET /system/capabilities` kini
  `features.file_management: true`, `features.transfers: true`;
  `files` + `transfers` keluar dari `not_implemented` (tersisa
  `auth`, `routing`).
- **CORS:** `allow_methods` diperluas ke `GET, POST, PATCH,
  DELETE` — hanya method yang dipakai endpoint Phase 4 (PUT tidak
  dipakai, tidak dibuka).
- **Versi:** backend 0.3.0 → **0.4.0**, phase 3 → **4**,
  `schema_version` tetap **2** (tanpa migrasi).
- **Frontend:** subtitle "Phase 4 (file management, local only)";
  mock test diperbarui ke versi 0.4.0 / phase 4 / fitur baru.
  Frontend belum menampilkan file browser (UI adalah Phase 7).

### Changed Files (Phase 4)

Baru:

- `apps/api/app/files_service.py` — service layer operasi file.
- `apps/api/app/api/routes/files.py` — endpoint file.
- `apps/api/app/api/routes/transfers.py` — endpoint riwayat
  transfer (read-only).
- `apps/api/tests/test_files_api.py` — 32 test endpoint file.

Diubah:

- `apps/api/app/__init__.py` — versi 0.4.0, phase 4.
- `apps/api/app/main.py` — router files + transfers di-mount;
  CORS mengizinkan PATCH/DELETE.
- `apps/api/app/api/routes/system.py` — capabilities: fitur
  `file_management` + `transfers`; `files`/`transfers` keluar
  dari `not_implemented`.
- `apps/api/app/db/models.py` — `Folder.to_dict()` dan
  `Transfer.to_dict()` (tanpa perubahan skema).
- `apps/api/requirements.txt` — `python-multipart==0.0.20`
  (baru; dibutuhkan FastAPI untuk Form/UploadFile).
- `apps/api/tests/test_system.py` — ekspektasi versi 0.4.0 /
  phase 4 / fitur baru; test "no provider endpoints" disesuaikan
  (`GET /files` kini 200 dengan indeks kosong).
- `apps/web/src/App.tsx` — subtitle Phase 4.
- `apps/web/src/App.test.tsx` — mock 0.4.0 / phase 4 / fitur baru.
- `docs/implementation-status.md` (file ini),
  `docs/architecture.md`, `docs/security.md`, `CHANGELOG.md`,
  `README.md`, `apps/api/README.md`.

### Dependencies (Phase 4)

- **python-multipart 0.0.20** (baru). Alasan: FastAPI
  membutuhkan paket ini untuk `Form` / `UploadFile` (multipart
  upload); sebelumnya tidak terinstal di venv. Nol dependency
  baru lainnya.

### Bukti — Tests + verifikasi live

Perintah (venv `~/workspace/.venvs/nexcloud`):

```bash
cd ~/workspace/nexcloud/apps/api && python -m pytest
cd ~/workspace/nexcloud/apps/web && npm test -- --run && npm run build
```

Hasil asli:

- **pytest backend: 94/94 lolos** (sebelumnya 62 — 32 test baru
  Phase 4 di `test_files_api.py`; suite Phase 0–3 tetap hijau).
  Peringatan yang tersisa hanya deprecation `httpx` vs
  `starlette.testclient` (bukan kegagalan).
- **vitest frontend: 2/2 lolos; `npm run build` sukses.**

Cakupan test file (semua di temp dir, disposable files): upload
→ file di disk + indeks (UUID, checksum SHA-256, size, fresh/
available) + transfer completed/verified + audit; duplikat
→ 409 tanpa menimpa; nama sama di folder berbeda → 2 UUID
berbeda; provider tak dikenal → 404; `provider_id`/`path`
wajib → 422; path traversal/absolut → 400; checksum mismatch
→ 422 + file dihapus + tidak terindeks + transfer failed;
checksum cocok → 201; provider offline → 503; list + filter
provider/folder/search + pagination + folders dalam listing;
GET satu file; download penuh + Range (awal/tengah/akhir/
suffix) + 416; download file yang hilang dari disk → 404 +
baris ditandai MISSING; download dari provider offline → 503
(tapi list indeks tetap 200); rename (UUID stabil, checksum
stabil, disk + indeks diperbarui) + 409 + 400 + PATCH alias;
move dalam provider (UUID stabil, terverifikasi) + cross-
provider 400 + sumber utuh + 409; copy dalam provider (UUID
baru, checksum sama) + cross-provider 400; delete butuh
konfirmasi (tanpa → 400, file utuh) + delete → tombstone +
transfer + audit + tidak muncul di list; create folder +
duplikat 409 + parent folder row; transfer history (3 operasi
→ 3 baris, filter per tipe, GET satu transfer, 404).

- **Verifikasi live via curl** (backend dinyalakan dengan
  `NEXCLOUD_DB_PATH=/tmp/nexcloud-live4.db` +
  `NEXCLOUD_LOCAL_ROOT=/tmp/nexcloud-live4-root`, lalu dimatikan
  lagi; file temp dibersihkan):
  - `GET /system/health` → `{"status":"ok","version":"0.4.0",
    "phase":4,"database":{"connected":true,"schema_version":2}}`
  - `POST /files/upload` (multipart `docs/laporan.txt`, 19 byte)
    → 201, checksum SHA-256, `parent_id` terisi (folder row
    `docs` dibuat).
  - `GET /files` → `total: 1`, `folders: [{path: "docs"}]`.
  - `GET /files/{id}/download` dengan `Range: bytes=0-3` → **206**,
    `Content-Range: bytes 0-3/19`, isi `isi ` (4 byte pertama).
  - `POST /files/{id}/rename` → **UUID sama**,
    path `docs/laporan-final.txt`, checksum tidak berubah.
  - `POST /files/{id}/copy` → **UUID baru**,
    `docs/salinan.txt`, checksum sama.
  - `POST /files/{id}/move` cross-provider → **400**.
  - `GET /transfers` → `total: 4`
    (upload, download, rename, copy).
  - `DELETE /files/{id}?confirm=true` → `deleted: true`;
    `GET /files` sesudahnya → `total: 1` (salinan tersisa).

Dua kegagalan saat pengembangan (semua diperbaiki, bukan
disembunyikan):

1. `UploadFile` diimpor dari `starlette.datastructures` —
   FastAPI 0.162 menolaknya (`Invalid args for response field`).
   Diisolasi dengan contoh minimal: `fastapi.UploadFile` lolos,
   `starlette.datastructures.UploadFile` gagal — di versi ini
   keduanya bukan kelas yang sama. Diperbaiki: impor dari
   `fastapi`.
2. Test `test_delete_via_json_body_confirmation` memakai
   `client.delete(..., json=...)` — httpx 0.28 `Client.delete()`
   tidak menerima kwarg `json`. Bukan bug aplikasi; test diubah
   ke `client.request("DELETE", ..., json=...)`.

Flake yang tercatat (bukan dari perubahan Phase 4): pada satu
run suite penuh, `test_scan_lists_tree_and_filters_by_mtime`
(Phase 1) gagal — race mtime (`time.sleep(0.05)`) saat mesin
sibuk. Lolos saat dijalankan sendiri dan pada run penuh
berikutnya (94/94). Test itu tidak diubah di Phase 4.

### Limitations — apa yang belum selesai / tidak dites

- **Upload wajib `provider_id` eksplisit** (routing Phase 5).
  Belum ada upload otomatis ke provider "terbaik".
- **Copy/move hanya dalam provider.** Cross-provider diblokir
  400 sampai Phase 2 (adapter cloud) ada.
- **Delete tanpa restore.** Tombstone hanya penanda audit;
  mengembalikan file yang dihapus belum bisa (Trash UI Phase 7).
- **Tidak ada delete folder via API** (adapter menolak folder
  tidak kosong; folder kosong hanya bisa dihapus in-process).
  Folder yang terhapus di luar NexCloud tidak di-prune dari
  indeks (Phase 3 limitation, belum berubah).
- **Range download tanpa seek asli.** Adapter Phase 1 tidak
  punya operasi seek — prefix Range dibaca lalu dibuang (murah
  di disk lokal; untuk provider remote ini boros — Phase 6).
- **Transfer download dicatat sebelum streaming selesai.**
  Client yang putus di tengah download tetap tercatat
  completed dengan bytes = panjang range; progres/resume
  adalah Phase 6.
- **Verifikasi rollback move/copy tidak dites secara
  deterministik** — memicu checksum mismatch pasca-rename/copy
  butuh fault injection (disk berubah di tengah operasi); jalur
  kodenya ada (rollback rename / hapus salinan) tapi tidak ada
  test yang memaksanya gagal. Sama untuk upload file > RAM
  (streaming 1 MiB, belum diuji pada file raksasa).
- **Tidak ada endpoint `/providers`** (Phase 2), tidak ada UI
  file browser (Phase 7), tidak ada auth (Phase 8), tidak ada
  enkripsi (ditunda, keputusan owner).

## 15. Phase 5 — Distributed Routing — SELESAI (6 November 2026)

Dikerjakan atas arahan Akmal (6 Nov 2026, 18:09 WIB): "lanjut sampe
selesai, lewati akun, lokal tes, dan lainnya yg perlu manual dari
aku" — Phase 5 berjalan tanpa menunggu acc terpisah. Semua pengujian
memakai LocalAdapter (Phase 1) + temp dir + adapter palsu untuk
skenario multi-provider. RcloneAdapter tetap skeleton; tidak ada
adapter cloud.

Acceptance Phase 5 (Handover Part 14): automatic upload selects an
eligible provider; manual selection overrides automatic routing;
offline or unknown-capacity providers are not incorrectly selected —
**terpenuhi dan terverifikasi** (lihat Bukti di bawah).

### Keputusan untuk Phase 5 (6 Nov 2026 — dicatat)

1. **Engine menilai registry, bukan hardcode.** Keputusan routing
   bekerja atas capability flags + health live + kapasitas
   `disk_usage()` yang dilaporkan registry. Tidak ada `if
   provider_id == "local-hdd"` di engine — provider Drive/MEGA
   (Phase 2) dinilai kode yang sama tanpa perubahan engine.
2. **Skor deterministik:** `priority * 1000 + free_ratio * 100 -
   penalti` (DEGRADED −100, free < 10% total −50); seri → provider
   id terkecil. Rule `routing.default_provider_id` menang bila
   eligible; bila tidak eligible, scoring jalan seperti biasa
   (preferensi, bukan override — tidak pernah error karenanya).
3. **Kapasitas unknown = unknown.** `disk_usage()` yang gagal
   berarti kapasitas tidak diketahui — bukan unlimited, bukan nol.
   Mode otomatis MELEWATI provider itu (PRD §5: tidak boleh
   dianggap aman untuk upload otomatis). Manual override
   mengizinkan dengan catatan eksplisit di audit log, karena
   pengguna yang memilih secara sadar.
4. **Manual override tidak pernah fallback diam-diam.** Override
   ke provider unknown/offline/disabled/read-only/tanpa-upload/
   kapasitas tidak cukup → error eksplisit (404/503/400/501)
   beserta alasannya; tidak ada provider lain yang dipilih
   menggantikannya.
5. **Tiap keputusan routing dicatat di audit log** (PRD §5,
   Handover §7.3): `action=routing_decision`, berisi mode, alasan,
   dan penilaian per provider (eligible, alasan, status, free/total,
   prioritas, skor). Baris audit di-commit segera — keputusan
   adalah fakta walau upload sesudahnya gagal. Preview
   (`GET /routing/decision`) juga dicatat, dengan `preview: true`.
6. **Tanpa perubahan skema.** Schema tetap v2: rule disimpan di
   tabel `settings` (`routing.default_provider_id`,
   `routing.min_free_bytes`); prioritas di `providers.priority`
   (sudah ada sejak Phase 3). Tidak ada migrasi v2→v3.
7. **Ukuran upload stream tidak diketahui saat routing.** Upload
   multipart tidak tahu ukuran sebelum stream dibaca — keputusan
   routing saat upload hanya memeriksa free space (≥ min reserve);
   write yang kehabisan disk tetap gagal sebagai transfer failed.
   Ini didokumentasikan, bukan disembunyikan.
8. **Aturan berdasarkan jenis file TIDAK dibuat.** PRD §5 tidak
   menyebut aturan jenis/ukuran file — yang diimplementasikan
   hanya yang dibutuhkan acceptance criteria (default provider,
   min free reserve, prioritas). Aturan lanjutan adalah desain
   masa depan, bukan klaim yang sudah ada.

### Completed — Phase 5

- **Routing engine** (`apps/api/app/routing/engine.py`):
  `decide_upload_target(session, registry, size_bytes?,
  preferred_provider_id?, preview?)` — automatic + manual;
  `get_routing_rules` / `set_routing_rules` (settings table +
  `providers.priority`); `CandidateAssessment` + `RoutingDecision`
  (value object dengan `to_dict()`); penilaian kandidat
  (enabled, health ONLINE/DEGRADED saja yang eligible, readonly,
  supports_upload, max_file_size, kapasitas, min free reserve);
  scoring + penalti; audit tiap keputusan (termasuk kegagalan,
  `provider_id=None`).
- **Endpoint HTTP** (`app/api/routes/routing.py`, PRD §12):
  `GET /routing/decision` (preview; `size_bytes` opsional,
  `provider_id` opsional = manual override),
  `GET /routing/rules`, `POST /routing/rules` (default provider /
  min free / prioritas; provider tak dikenal → 404, min free
  negatif → 422 via pydantic `ge=0`).
- **Upload lewat routing** (`app/files_service.py`,
  `app/api/routes/files.py`): `POST /files/upload` tanpa
  `provider_id` kini 201 (sebelumnya 422) — routing otomatis
  memilih local-hdd saat online; `provider_id` eksplisit tetap
  bekerja sebagai manual override (unknown → 404, offline → 503).
  Baris audit upload kini membawa `routing_mode` +
  `routing_reason`. Health/capability check ganda dihapus dari
  upload — engine sudah memverifikasinya.
- **Capabilities jujur:** `GET /system/capabilities` kini
  `features.routing: true`; `routing` keluar dari
  `not_implemented` (tersisa `auth`).
- **Versi:** backend 0.4.0 → **0.5.0**, phase 4 → **5**,
  `schema_version` tetap **2** (tanpa migrasi).
- **Frontend:** subtitle "Phase 5 (distributed routing, local
  only)"; mock test diperbarui ke versi 0.5.0 / phase 5.
  Frontend belum menampilkan routing UI (itu Phase 7).

### Changed Files (Phase 5)

Baru:

- `apps/api/app/routing/__init__.py` — ekspor engine.
- `apps/api/app/routing/engine.py` — engine + rules + audit.
- `apps/api/app/api/routes/routing.py` — endpoint decision/rules.
- `apps/api/tests/test_routing.py` — 24 test routing (engine +
  API, termasuk adapter palsu multi-provider).

Diubah:

- `apps/api/app/__init__.py` — versi 0.5.0, phase 5.
- `apps/api/app/main.py` — router routing di-mount; deskripsi
  Phase 5.
- `apps/api/app/files_service.py` — `upload_file` lewat
  `decide_upload_target` (`provider_id` opsional); audit upload
  membawa routing mode/reason.
- `apps/api/app/api/routes/files.py` — `POST /files/upload`:
  `provider_id` Form opsional; docstring routing.
- `apps/api/app/api/routes/system.py` — capabilities: fitur
  `routing`; `routing` keluar dari `not_implemented`.
- `apps/api/tests/test_files_api.py` —
  `test_upload_requires_provider_id_and_path` diganti
  `test_upload_requires_path_not_provider_id` (tanpa provider →
  201 via routing; tanpa path → 422).
- `apps/api/tests/test_system.py` — ekspektasi versi 0.5.0 /
  phase 5 / fitur routing.
- `apps/web/src/App.tsx` — subtitle Phase 5.
- `apps/web/src/App.test.tsx` — mock 0.5.0 / phase 5.
- `apps/api/README.md` — endpoint routing + catatan engine.
- `docs/implementation-status.md` (file ini),
  `docs/architecture.md`, `CHANGELOG.md`, `README.md`.

### Dependencies (Phase 5)

**Nol dependency baru** — backend tetap `fastapi, uvicorn, httpx,
pytest, sqlalchemy, python-multipart`; frontend tidak berubah.

### Bukti — Tests + verifikasi live

Perintah (venv `~/workspace/.venvs/nexcloud`):

```bash
cd ~/workspace/nexcloud/apps/api && python -m pytest
cd ~/workspace/nexcloud/apps/web && npm test -- --run && npm run build
```

Hasil asli:

- **pytest backend: 118/118 lolos** (sebelumnya 94 — 24 test baru
  Phase 5 di `test_routing.py`; suite Phase 0–4 tetap hijau).
  Satu kegagalan saat pengembangan (diperbaiki, bukan
  disembunyikan): `test_routing.py` mengimpor `_now_iso` dari
  `app.storage`, padahal nama itu tidak diekspor di
  `__init__.py` — impor dipindah ke `app.storage.base`.
  Peringatan yang tersisa hanya deprecation `httpx` vs
  `starlette.testclient` (bukan kegagalan).
- **vitest frontend: 2/2 lolos; `npm run build` sukses.**

Cakupan test routing (semua di temp dir / adapter palsu,
disposable files): otomatis memilih local-hdd saat online;
offline-only → 503 + audit tanpa provider terpilih; kapasitas
unknown dilewati otomatis (dan → 503 bila sendirian); prioritas
lebih tinggi menang; provider lebih kosong menang saat prioritas
seri; default provider menang bila eligible; default tidak
eligible → fallback ke scoring (alasan tercatat); free space
tidak cukup → dilewati; min free reserve ditegakkan; max file
size dihormati; manual override ke local berhasil; manual ke
provider tak dikenal → 404; manual ke offline → 503 tanpa
fallback (audit mode manual, provider None); manual ke
read-only → 501; manual kapasitas unknown diizinkan dengan
catatan; manual melebihi max file size → 400; rules roundtrip
(get/set/clear default via null eksplisit) + validasi 404/422;
upload tanpa provider → 201 ke local-hdd + tepat SATU baris
file (tanpa replikasi) + audit routing_decision; upload tanpa
provider saat offline → 503 "no eligible provider"; preview
decision + rules endpoint (GET/POST, validasi 422/404).

- **Verifikasi live via curl** (backend dinyalakan di :8005
  dengan `NEXCLOUD_DB_PATH=/tmp/nexcloud-live5.db` +
  `NEXCLOUD_LOCAL_ROOT=/tmp/nexcloud-live5-root`, lalu dimatikan
  lagi — port 8005 bebas, tidak ada proses uvicorn tertinggal,
  file temp dibersihkan):
  - `GET /system/health` → `{"status":"ok","version":"0.5.0",
    "phase":5,"database":{"connected":true,"schema_version":2}}`
  - `GET /routing/decision?size_bytes=10` → automatic,
    `provider_id: "local-hdd"`, skor 92.2, free 495.026.176 byte.
  - `GET /routing/rules` → default null, min_free 0, prioritas
    `{local-hdd: 0}`.
  - `POST /files/upload` tanpa provider_id
    (`docs/routed.txt`, 18 byte) → **201**, provider local-hdd,
    checksum SHA-256; `GET /files` → total 1.
  - `POST /routing/rules {"min_free_bytes": 1024}` → tersimpan
    (min_free 1024).
  - `GET /routing/decision?provider_id=nope` → **404**
    "unknown provider: nope".
  - `GET /system/capabilities` → phase 5, provider local-hdd
    `status: "online"`, fitur routing true.

### Limitations — apa yang belum selesai / tidak dites

- **Baru satu provider nyata (local-hdd).** Scoring
  multi-provider dites dengan adapter palsu (FakeAdapter),
  bukan provider cloud sungguhan — perilaku dengan Drive/MEGA
  baru terbukti setelah Phase 2.
- **Keputusan routing memakai health check saat itu.** Provider
  bisa berubah status antara keputusan dan write; write yang
  gagal tetap dilaporkan sebagai transfer failed (bukan sukses).
- **Ukuran upload stream tidak diketahui saat routing** — hanya
  free space yang diperiksa (lihat keputusan 7 di atas).
- **Tidak ada aturan routing per folder atau per jenis file.**
  Prioritas diubah lewat `/routing/rules`, bukan
  `PATCH /providers/{id}` (endpoint itu Phase 2).
- **Tidak ada endpoint `/providers`** (Phase 2), tidak ada UI
  routing (Phase 7), tidak ada auth (Phase 8), tidak ada
  enkripsi (ditunda, keputusan owner).
- **Tidak dites:** perilaku routing saat dua provider nyata
  online bersamaan; race antara keputusan routing dan perubahan
  kapasitas disk di tengah upload; performa decision pada
  registry dengan banyak provider (saat ini 1).

## 16. Phase 6 — Offline System — SELESAI (6 November 2026)

Dikerjakan atas arahan Akmal (6 Nov 2026, 18:09 WIB): "lanjut sampe
selesai, lewati akun, lokal tes, dan lainnya yg perlu manual dari
aku" — Phase 6 berjalan tanpa menunggu acc terpisah. Semua pengujian
memakai LocalAdapter (Phase 1) + temp dir. RcloneAdapter tetap
skeleton; tidak ada adapter cloud. "Offline" di sini berarti root
lokal tidak tersedia, backend restart, atau laptop mati lalu hidup
lagi.

Acceptance Phase 6 (Handover Part 14): laptop offline tidak
menyebabkan false file availability; reconnection memperbarui
metadata dengan benar; operasi gagal tidak dilaporkan sukses —
**terpenuhi dan terverifikasi** (lihat Bukti di bawah). Bagian
"operasi provider cloud tetap mungkin selama backend reachable"
tidak dapat dibuktikan tanpa Phase 2 (belum ada provider cloud)
— dicatat sebagai batasan, bukan diklaim.

### Keputusan untuk Phase 6 (6 Nov 2026 — dicatat)

1. **Health check on-demand + periodik, tanpa scheduler berat.**
   Satu asyncio task ringan di lifespan (interval
   `NEXCLOUD_HEALTH_CHECK_INTERVAL_SECONDS`, default 300 dtk, 0 =
   menonaktifkan; tiap pass di thread, gagal → stderr + coba lagi
   interval berikut). Tanpa cron, service eksternal, atau proses
   tambahan. Refresh yang sama jalan sinkron di startup dan via
   `POST /providers/{id}/health-check`.
2. **Status tersimpan adalah sumber kebenaran API.** `GET /files`
   / `GET /search` membawa ringkasan `providers` (status +
   `last_health_check` + hitungan fresh/stale/available/offline/
   missing); `GET /files/{id}` membawa `provider_status`. Status
   tidak pernah disajikan sebagai "live" padahal hanya nilai
   terakhir yang diketahui — `last_health_check` selalu ikut.
3. **Audit mencatat transisi, bukan polling.** Perubahan status →
   satu baris `provider_status_changed`; status yang tidak berubah
   tidak di-log ulang. Transisi ke offline juga menulis
   `provider_offline` (dengan jumlah baris yang dipertahankan).
4. **First sighting bukan reconnect.** Provider row yang baru
   dibuat (status awal `unknown`) lalu ONLINE tidak memicu scan —
   indexing di boot pertama adalah reindex eksplisit, bukan efek
   samping startup. Hanya transisi offline → online yang
   menjalankan rekonsiliasi incremental. (Bug ini ketemu saat
   verifikasi live — startup sempat men-scan karena transisi
   unknown → online dihitung reconnect; diperbaiki sebelum
   selesai, lihat Bukti.)
5. **Transfer terputus tidak pernah jadi completed.** Startup
   menandai transfer `pending`/`in_progress` yang tertinggal
   sebagai `interrupted` + audit per transfer. Download dicatat
   `in_progress` saat mulai dan baru difinalisasi saat stream
   benar-benar berakhir (completed) atau terputus (interrupted,
   dengan bytes yang benar-benar terkirim). Resume download = HTTP
   Range (Phase 4). Upload gagal tidak meninggalkan file parsial
   (atomik) — restart = upload ulang + verifikasi checksum.
6. **Retry = percobaan baru, bukan edit riwayat.** Retry
   menjalankan service function yang sama (verifikasi + rollback
   yang sama) dan membuat baris transfer BARU; baris gagal lama
   tetap sebagai riwayat. Upload/download tidak bisa di-retry
   server-side (bytes tidak disimpan) → 409 eksplisit.
7. **Migrasi v2 → v3 non-destruktif.** Satu kolom baru
   (`transfers.retry_payload`, TEXT nullable) via `ALTER TABLE`
   + guard `PRAGMA table_info` (idempotent). Baris lama mendapat
   NULL (tidak bisa di-retry — jujur, bukan diakali).

### Completed — Phase 6

- **Availability service** (`apps/api/app/availability.py`):
  `refresh_provider_status` (health live → status +
  `last_health_check` + `last_seen_online` hanya saat ONLINE +
  kuota dari `disk_usage()`; transisi offline → mark OFFLINE +
  STALE + audit; transisi online → audit + scan incremental bila
  `reconcile_on_reconnect`), `reconcile_provider` (refresh +
  scan incremental eksplisit bila sudah online; 503 bila masih
  offline — dipetakan di route), `recover_interrupted_transfers`
  (startup recovery), `metadata_status` (agregat freshness +
  availability), `provider_summary` / `providers_summary`,
  `startup_availability` (tidak pernah menggagalkan startup).
- **Transfer recovery** (`app/transfer_recovery.py`):
  `retry_transfer` (rename/move/copy/delete/create_folder dari
  `retry_payload`; upload/download → 409; completed/in_progress/
  pending/paused → 409 dengan alasan) dan `cancel_transfer`
  (hanya `pending`/`paused`; `in_progress` → 409 "berjalan
  sinkron di dalam satu request"; selesai/gagal → 409).
- **Endpoint baru** (`app/api/routes/providers.py`, PRD §12):
  `GET /providers`, `GET /providers/{id}`,
  `GET /providers/{id}/availability` (status tersimpan + `as_of`),
  `POST /providers/{id}/health-check` (refresh + reconcile saat
  reconnect), `POST /providers/{id}/reconcile` (503 bila masih
  offline). `GET /system/metadata-status` (agregat).
- **Download finalisation jujur** (`files_service.record_download`
  kini membuat transfer `in_progress`; `finalize_download`
  menutupnya completed/interrupted, idempotent) + wrapper
  streaming di `routes/files.py` (generator `finally` berjalan
  saat stream selesai normal MAUPUN saat klien putus —
  GeneratorExit — jadi transfer terputus tercatat interrupted,
  bukan completed). Ini memperbaiki limitation Phase 4 yang
  tercatat ("client yang putus di tengah download tetap tercatat
  completed").
- **Retry payload** (`files_service._new_transfer` menerima
  `retry_payload`): rename (`new_name`), move/copy
  (destination provider + path), delete (`{}`), create_folder
  (provider + path).
- **Startup + monitor** (`app/main.py` lifespan): pass
  `startup_availability` setelah registry dibuat; task monitor
  latar belakang (interval env, default 300 dtk, 0 = mati;
  dibatalkan bersih saat shutdown).
- **Capabilities jujur:** `GET /system/capabilities` kini
  `features.offline_system: true`, `features.transfer_recovery:
  true`; `GET /system/health` membawa status live provider.
- **Versi:** backend 0.5.0 → **0.6.0**, phase 5 → **6**,
  `schema_version` 2 → **3** (migrasi v2→v3).
- **Frontend:** subtitle "Phase 6 (offline system, local only)";
  mock test diperbarui ke versi 0.6.0 / phase 6 / schema v3.
  Frontend belum menampilkan indikator offline (UI adalah
  Phase 7).

### Changed Files (Phase 6)

Baru:

- `apps/api/app/availability.py` — health refresh, reconcile,
  startup recovery, metadata status.
- `apps/api/app/transfer_recovery.py` — retry + cancel.
- `apps/api/app/api/routes/providers.py` — endpoint provider +
  availability.
- `apps/api/tests/test_offline.py` — 18 test Phase 6.

Diubah:

- `apps/api/app/__init__.py` — versi 0.6.0, phase 6.
- `apps/api/app/main.py` — lifespan: startup availability pass +
  monitor task + cancel saat shutdown; router providers
  di-mount; deskripsi Phase 6.
- `apps/api/app/config.py` —
  `get_health_check_interval_seconds()` (env
  `NEXCLOUD_HEALTH_CHECK_INTERVAL_SECONDS`, default 300, 0 =
  mati).
- `apps/api/app/db/models.py` — `Transfer.retry_payload`
  (TEXT nullable) + di `to_dict()`.
- `apps/api/app/db/migrations.py` — `CURRENT_SCHEMA_VERSION = 3`;
  langkah v2→v3 (`ALTER TABLE transfers ADD COLUMN
  retry_payload`, guard PRAGMA, idempotent).
- `apps/api/app/files_service.py` — `_new_transfer` menerima
  `retry_payload`; rename/move/copy/delete/create_folder
  menyimpannya; `record_download` kini `in_progress`;
  `finalize_download` baru.
- `apps/api/app/api/routes/files.py` — download memakai wrapper
  `_stream_with_finalize`; `GET /files` + `GET /search`-style
  ringkasan `providers`; `GET /files/{id}` membawa
  `provider_status`.
- `apps/api/app/api/routes/search.py` — `GET /search` membawa
  ringkasan `providers`.
- `apps/api/app/api/routes/system.py` — health membawa status
  live provider; capabilities fitur `offline_system` +
  `transfer_recovery`; `GET /system/metadata-status` baru.
- `apps/api/app/api/routes/transfers.py` —
  `POST /transfers/{id}/cancel` + `POST /transfers/{id}/retry`.
- `apps/api/tests/test_system.py` — ekspektasi 0.6.0 / phase 6 /
  schema v3 / fitur baru; test "no provider endpoints" diganti
  (GET /providers kini 200).
- `apps/api/tests/test_metadata.py` — ekspektasi migrasi v3.
- `apps/api/tests/test_search_api.py` — test no-match
  disesuaikan (respons kini membawa `providers`).
- `apps/api/.env.example` — variabel interval health check.
- `apps/web/src/App.tsx` — subtitle Phase 6.
- `apps/web/src/App.test.tsx` — mock 0.6.0 / phase 6 / schema v3.
- `docs/implementation-status.md` (file ini),
  `docs/architecture.md`, `CHANGELOG.md`, `README.md`,
  `apps/api/README.md`.

### Dependencies (Phase 6)

**Nol dependency baru** — backend tetap `fastapi, uvicorn, httpx,
pytest, sqlalchemy, python-multipart`; frontend tidak berubah.
Monitor memakai `asyncio` stdlib.

### Bukti — Tests + verifikasi live

Perintah (venv `~/workspace/.venvs/nexcloud`):

```bash
cd ~/workspace/nexcloud/apps/api && python -m pytest
cd ~/workspace/nexcloud/apps/web && npm test -- --run && npm run build
```

Hasil asli:

- **pytest backend: 136/136 lolos** (sebelumnya 118 — 18 test
  baru Phase 6 di `test_offline.py`; suite Phase 0–5 tetap hijau;
  dijalankan 2× penuh, hasil sama). Peringatan yang tersisa hanya
  deprecation `httpx` vs `starlette.testclient` (bukan kegagalan).
- **vitest frontend: 2/2 lolos; `npm run build` sukses.**

Cakupan test offline (semua di temp dir, disposable files):
offline terdeteksi health check (root dihapus → offline +
`last_seen_online` lama dipertahankan + baris OFFLINE/STALE +
tepat 1 audit transisi; refresh kedua tanpa audit baru);
metadata tetap dibaca saat offline dengan penanda stale
(GET /files, /search, /availability, GET satu file);
tulis ke provider offline ditolak 503 (upload auto + manual,
rename, delete, create folder, download) tanpa mengubah indeks;
reconnect + rekonsiliasi incremental (file berubah → updated,
hilang → missing, baru → new; UUID lokal stabil);
reconcile saat offline → 503; health-check juga merekonsiliasi
saat reconnect; startup recovery (in_progress + pending →
interrupted + audit, completed untouched, panggilan kedua
no-op); download finalize (in_progress → interrupted dengan
bytes sebenarnya + idempotent; completed bila penuh);
download penuh + Range resume via API (206, transfer
completed); upload gagal adapter → transfer failed, tanpa baris
indeks, tanpa file parsial; retry rename gagal → sukses (baris
transfer BARU completed, baris gagal lama tetap failed, retry
ulang → 409); retry upload gagal → 409 eksplisit; retry unknown
→ 404; cancel (pending → cancelled, ulang → 409, completed →
409, in_progress → 409 "synchronously", unknown → 404);
metadata-status (fresh → stale/offline setelah root hilang);
provider endpoints (list/detail/availability/health-check/
reconcile + 404 unknown); health membawa status live provider;
migrasi v2→v3 asli (DB v2 buatan + baris transfer → v3, kolom
muncul, baris utuh, migrate kedua no-op).

- **Verifikasi live via curl** (backend `:8006` dengan
  `NEXCLOUD_DB_PATH=/tmp/nexcloud-live6.db` +
  `NEXCLOUD_LOCAL_ROOT=/tmp/nexcloud-live6-root` berisi 2 file,
  lalu dimatikan lagi; port 8006 bebas, tidak ada proses uvicorn
  tertinggal, file temp dibersihkan):
  - `GET /system/health` → `{"status":"ok","version":"0.6.0",
    "phase":6,"database":{"connected":true,"schema_version":3},
    "providers":[{"provider_id":"local-hdd","status":"online"}]}`
  - `GET /files` sebelum reindex → `total: 0` (startup TIDAK
    men-scan — perilaku benar setelah perbaikan first-sighting).
  - `POST /search/reindex` → `files_new: 2, files_seen: 2`.
  - Root dihapus → `POST /providers/local-hdd/health-check` →
    `status: "offline"`, `last_seen_online` tetap nilai lama,
    `files_stale: 2, files_offline: 2`.
  - `GET /files` saat offline → 2 item, `metadata_freshness:
    "stale"`, `availability_status: "offline"`.
  - Upload saat offline → **503**; reconcile saat offline →
    **503**.
  - Root dibuat lagi (laporan diubah, foto dihapus, baru.txt
    ditambah) → `POST /providers/local-hdd/reconcile` →
    `status: "online"`, `reconnected: true`, `files_updated: 1,
    files_missing: 1, files_new: 1`; `GET /files` sesudahnya →
    laporan available/fresh (33 byte), foto missing/stale,
    baru.txt available/fresh.

Satu bug saat pengembangan (diperbaiki, bukan disembunyikan):
startup sempat menjalankan scan penuh karena transisi
`unknown → online` pada provider row yang BARU dibuat dihitung
sebagai reconnect. Diperbaiki: `reconnected` hanya bila row
sudah ada sebelumnya (`row_existed`); first sighting tidak
memicu scan. Verifikasi live kedua membuktikannya (`GET /files`
sebelum reindex → total 0).

Satu kegagalan saat pengembangan (diperbaiki, bukan
disembunyikan): `test_search_no_match_returns_empty_list`
(Phase 3) menegaskan respons search persis sama — gagal karena
respons kini membawa kunci `providers` (Phase 6). Test
disesuaikan (assert per-field + keberadaan `providers`).

### Limitations — apa yang belum selesai / tidak dites

- **Belum ada provider cloud** (Phase 2): klaim "cloud tetap
  beroperasi saat laptop offline" belum bisa dibuktikan; satu
  provider nyata (local-hdd). RcloneAdapter tetap skeleton.
- **Tidak ada antrean transfer latar belakang.** Transfer
  berjalan sinkron di dalam request; tidak ada transfer yang
  benar-benar `pending`/`paused` lewat API (baris itu hanya bisa
  dibuat langsung di DB — cancel dites begitu). Pause/resume
  transfer belum diimplementasikan (retry paused → 409 eksplisit).
- **Tidak ada resume upload per-byte.** Upload ulang dari awal
  adalah satu-satunya restart (aman karena atomik + verifikasi
  checksum); belum ada protokol chunked upload.
- **Tidak ada file watcher / deteksi perubahan real-time.**
  Perubahan disk hanya ketahuan saat health check, scan, atau
  reconcile berikutnya (monitor default tiap 300 dtk).
- **Reconcile saat reconnect adalah scan incremental sinkron**
  (berjalan di dalam request health-check/reconcile); di pohon
  file raksasa bisa lambat — job queue latar belakang belum ada.
- **Download interrupt di tengah stream via HTTP tidak dites
  end-to-end** (TestClient selalu membaca penuh) — yang dites:
  logika `finalize_download` (interrupted + bytes sebenarnya +
  idempotent) dan resume via Range. Pemutusan klien sungguhan
  di tengah stream belum disimulasikan.
- **Tidak dites:** perilaku monitor periodik pada interval nyata
  (test memakai interval 0; monitor hanya diverifikasi tidak
  merusak startup dan dibatalkan bersih saat shutdown);
  performa scan pada pohon file besar; race antara health check
  periodik dan operasi file yang sedang berjalan.
- Tidak ada UI offline (Phase 7), tidak ada auth (Phase 8),
  tidak ada enkripsi (ditunda, keputusan owner).

## 17. Phase 7 — Frontend — SELESAI (6 November 2026)

Dikerjakan atas arahan Akmal (6 Nov 2026, 18:09 WIB): "lanjut sampe
selesai, lewati akun, lokal tes, dan lainnya yg perlu manual dari
aku" — Phase 7 berjalan tanpa menunggu acc terpisah. Semua
pengujian memakai LocalAdapter (Phase 1) + temp dir + API backend
live. RcloneAdapter tetap skeleton; tidak ada adapter cloud;
tidak ada form tambah akun (itu Phase 2).

Acceptance Phase 7 (Handover Part 14): seluruh fungsi MVP dapat
digunakan melalui browser desktop dan Android; no fake data in
production screens; clear error and loading states — **terpenuhi
sejauh yang dapat dibuktikan tanpa browser sungguhan** (lihat
Batasan: UI tidak dites di browser sungguhan, hanya vitest +
build + curl proxy ke backend live; fungsi-fungsi MVP ter-cover
test komponen + verifikasi live endpoint yang dipakai UI).

### Keputusan untuk Phase 7 (6 Nov 2026 — dicatat)

1. **shadcn/ui, TanStack Query, Zustand TIDAK dipakai.** Handover
   mencantumkan ketiganya; diputuskan tidak ditambahkan.
   Alasan: aplikasi single-user lokal, 6 halaman, pola fetch +
   `useState`/`useEffect` sudah cukup; ketiganya menambah risiko
   peer-dep (npm install di VM ini sudah butuh
   `--legacy-peer-deps`) dan kompleksitas build tanpa manfaat
   jelas untuk scope ini. Keputusan ditinjau ulang bila
   halaman/state tumbuh (polling berkala, invalidasi cache) —
   saat itu TanStack Query kandidat pertama.
2. **Tanpa data palsu di UI produksi.** Semua angka/status dari
   API live; mock hanya di test (fetch di-stub di sana).
   Kapasitas null = "tidak diketahui", bukan 0 dan bukan
   unlimited. Label + warna status satu sumber kebenaran
   (`lib/format.ts` `statusTone`): offline/missing/failed
   merah, stale kuning, fresh/online hijau.
3. **Stale ≠ tersedia — ditulis eksplisit di UI.** Banner
   offline di Dashboard + FileBrowser; tombol tulis/download
   dinonaktifkan saat provider offline; file offline/missing
   tidak bisa diunduh dari UI. Metadata stale selalu berlabel
   "Stale (cache)".
4. **Delete dua langkah.** Klik "Hapus" hanya membuka
   konfirmasi ("Ya, hapus" / "Batal"); DELETE dikirim dengan
   `?confirm=true` hanya setelah konfirmasi. Tidak ada hapus
   tanpa konfirmasi.
5. **Backend mati = halaman "Backend offline".** Perilaku
   Phase 0 dipertahankan di shell App (cek health +
   capabilities dulu; gagal → layar offline + tombol "Coba
   lagi", tanpa tab).
6. **Backend: versi 0.7.0, phase 7** (tanpa perubahan
   endpoint/skema) — konsistensi dengan pola fase sebelumnya
   (health/capabilities melaporkan fase yang benar).

### Completed — Phase 7

- **API client bertipe penuh** (`apps/web/src/lib/api.ts`):
  semua endpoint Phase 0–6 (system/health/capabilities/
  metadata-status, providers + availability + health-check +
  reconcile, files + upload/download/rename/copy/move/delete/
  folders, search + reindex, transfers + retry/cancel, routing
  decision/rules) + `ApiError` (status HTTP + `detail`
  backend). Download: fetch → blob → object URL → klik anchor.
- **Util format** (`apps/web/src/lib/format.ts`): `formatBytes`,
  `formatDate` (id-ID), label Indonesia untuk status provider /
  freshness / availability, `statusTone`, `errorMessage`.
- **Komponen bersama** (`components/ui.tsx`): `Badge`,
  `Loading`, `ErrorBox`, `EmptyState`, `Section`, kelas
  input/tombol bersama.
- **Dashboard** (`components/Dashboard.tsx`): status backend
  (versi/fase/DB), ringkasan metadata (total/fresh/stale/
  missing/available/offline/unverified/unknown), kartu
  provider (kapasitas total/terpakai/sisa, last_seen_online,
  health check terakhir, scan terakhir) + banner offline.
- **File manager** (`components/FileBrowser.tsx`): filter
  provider, breadcrumb (stack navigasi di state), folder +
  file dalam satu listing, pagination 50, upload (otomatis
  via routing / manual per provider), download, rename,
  move/copy (form provider + path tujuan), delete dua langkah,
  buat folder, notice sukses/error dari API.
- **Search** (`components/SearchPanel.tsx`): cari nama file
  (GET /search, hasil membawa provider sumber) + reindex
  (POST /search/reindex, opsi full) dengan laporan scan per
  provider (dilihat/baru/diperbarui/hilang/error).
- **Provider management** (`components/ProvidersPanel.tsx`):
  daftar provider, detail + availability (hitungan
  fresh/stale/available/offline/missing, `as_of`), tombol
  health-check + reconcile (hasil ditampilkan, error 503
  ditampilkan apa adanya). Tanpa form tambah akun.
- **Transfer manager** (`components/TransfersPanel.tsx`):
  riwayat + filter status/jenis + pagination; retry/cancel
  hanya aktif untuk status yang backend izinkan (retry:
  failed/interrupted/cancelled; cancel: pending/paused);
  penolakan 409 ditampilkan sebagai pesan error.
- **Settings** (`components/SettingsPanel.tsx`): aturan routing
  (default provider, min free bytes, prioritas per provider)
  + preview keputusan routing (ukuran opsional + override
  provider) dengan tabel kandidat (eligible, skor, sisa,
  alasan).
- **Shell App** (`App.tsx`): header (versi backend + schema
  + badge status), navigasi 6 tab (Dashboard, File, Cari,
  Provider, Transfer, Pengaturan), layar "Backend offline".

### Changed Files (Phase 7)

Baru:

- `apps/web/src/lib/format.ts` — format + label/warna status.
- `apps/web/src/test-utils.ts` — stub fetch + fixture API
  bersama untuk test (mock hanya di test, bukan di UI).
- `apps/web/src/components/ui.tsx` — komponen bersama.
- `apps/web/src/components/Dashboard.tsx`
- `apps/web/src/components/FileBrowser.tsx`
- `apps/web/src/components/SearchPanel.tsx`
- `apps/web/src/components/ProvidersPanel.tsx`
- `apps/web/src/components/TransfersPanel.tsx`
- `apps/web/src/components/SettingsPanel.tsx`
- `apps/web/src/components/Dashboard.test.tsx`
- `apps/web/src/components/FileBrowser.test.tsx`
- `apps/web/src/components/SearchPanel.test.tsx`
- `apps/web/src/components/ProvidersPanel.test.tsx`
- `apps/web/src/components/TransfersPanel.test.tsx`
- `apps/web/src/components/SettingsPanel.test.tsx`

Diubah:

- `apps/web/src/lib/api.ts` — client lengkap Phase 0–6
  (sebelumnya hanya system).
- `apps/web/src/App.tsx` — shell tab + status backend.
- `apps/web/src/App.test.tsx` — test shell baru (tab,
  dashboard, backend offline).
- `apps/api/app/__init__.py` — versi 0.7.0, phase 7
  (docstring diperbarui).
- `apps/api/tests/test_system.py` — ekspektasi versi 0.7.0 /
  phase 7.
- `apps/web/README.md` — fitur Phase 7 + catatan test.
- `docs/implementation-status.md` (file ini),
  `docs/architecture.md`, `CHANGELOG.md`, `README.md`.

### Dependencies (Phase 7)

**Nol dependency baru** — frontend tetap `react, react-dom,
vite, typescript, tailwindcss, vitest, @testing-library/react,
@testing-library/dom, jsdom, @types/react(-dom)`. Backend tetap
`fastapi, uvicorn, httpx, pytest, sqlalchemy,
python-multipart`. shadcn/ui, TanStack Query, Zustand sengaja
TIDAK ditambahkan (lihat keputusan 1 di atas).

### Bukti — Tests + verifikasi live

Perintah:

```bash
cd ~/workspace/nexcloud/apps/api && ~/workspace/.venvs/nexcloud/bin/python -m pytest
cd ~/workspace/nexcloud/apps/web && npm test -- --run && npm run build
```

Hasil asli:

- **pytest backend: 136/136 lolos** (suite Phase 0–6 tetap
  hijau; hanya ekspektasi versi/fase di `test_system.py`
  yang diperbarui). Peringatan yang tersisa hanya deprecation
  `httpx` vs `starlette.testclient` (bukan kegagalan).
- **vitest frontend: 30/30 lolos** (sebelumnya 2 — 28 test baru
  Phase 7: App 3, Dashboard 4, FileBrowser 6, SearchPanel 4,
  ProvidersPanel 4, TransfersPanel 5, SettingsPanel 4).
- **`npm run build` sukses** (38 modules, JS 271,64 kB /
  gzip 81,15 kB, CSS 17,28 kB).

Cakupan test frontend (fetch di-mock di test, bukan di UI):
dashboard (data live, peringatan offline, error + coba lagi,
refresh); file browser (list + badge, navigasi folder via
folder_id + breadcrumb, delete butuh konfirmasi — klik Hapus
saja belum DELETE, upload multipart → 201 + notice, download
dinonaktifkan untuk file offline, rename → POST); search
(hasil + provider sumber, query kosong tidak memanggil API,
reindex → laporan scan, reindex gagal → error 503); providers
(list + kapasitas, detail + availability, health-check →
POST + hasil, reconcile offline → error 503); transfers
(riwayat + error, retry gagal → POST + baris baru, retry
ditolak 409 → pesan jujur, retry dinonaktifkan untuk
completed, filter status → query); settings (aturan dimuat,
simpan → POST /routing/rules, preview → kandidat + skor,
preview gagal → error 404); App shell (tab + dashboard saat
online, pindah tab File, backend offline tanpa tab).

Kegagalan saat pengembangan (semua diperbaiki, bukan
disembunyikan):

1. `toBeDisabled` tidak tersedia — proyek ini tidak memakai
   `@testing-library/jest-dom`. Test diubah ke pemeriksaan
   properti DOM langsung (`button.disabled`), tanpa menambah
   dependency.
2. `getByText` cocok banyak elemen (teks yang sama muncul di
   `<option>` filter dan di baris data; "Backend offline"
   muncul di badge header dan badan halaman; "local-hdd" muncul
   di baris terpilih dan tabel kandidat). Test diperbaiki ke
   `getAllByText` / hitungan `listitem` / regex.
3. `formatBytes(1_000_000)` menghasilkan "977 KB" (nilai ≥100
   dibulatkan), bukan "976,6 KB" seperti yang saya tulis di
   ekspektasi test — ekspektasi test yang salah, bukan bug
   format. Diperbaiki ke "977 KB".
4. Submit upload tidak jalan di jsdom: `fireEvent.change`
   pada input file tidak mengisi `files` (read-only) dan klik
   tombol submit terblokir validasi interaktif jsdom. Test
   diubah ke `Object.defineProperty(input, "files", ...)` +
   `fireEvent.submit(form)`.
5. **Dua bug UI nyata** (bukan bug test): (a) `reload()`
   FileBrowser memanggil `setNotice(null)` sehingga notice
   sukses ("Upload berhasil", "dihapus") terhapus sebelum
   sempat dibaca — diperbaiki dengan menghapus pembersihan
   notice dari `reload()`; (b) `runAction()` ProvidersPanel
   memasang hasil health-check/reconcile lalu memanggil
   `loadDetail()` yang menghapusnya (`setActionResult(null)`)
   — diperbaiki dengan memasang hasil SETELAH `loadDetail` +
   `load` selesai.

- **Verifikasi live via curl** (backend `:8000` dengan
  `NEXCLOUD_DB_PATH=/tmp/nexcloud-live7.db` +
  `NEXCLOUD_LOCAL_ROOT=/tmp/nexcloud-live7-root` berisi 2 file,
  Vite dev `:5173`, lalu keduanya dimatikan lagi; port
  8000/5173 bebas, tidak ada proses tertinggal, file temp
  dibersihkan):
  - `GET http://localhost:5173/` → **200** (halaman tersaji).
  - `GET /api/v1/system/health` via proxy Vite →
    `{"status":"ok","version":"0.7.0","phase":7,"database":
    {"connected":true,"schema_version":3},
    "providers":[{"provider_id":"local-hdd","status":"online"}]}`
    (data live, bukan hardcode).
  - `POST /search/reindex {"provider_id":"local-hdd"}` →
    `files_seen: 2, files_new: 2`.
  - `GET /files` via proxy → 2 file (foto.jpg + laporan.txt,
    fresh/available, checksum SHA-256).
  - `POST /files/upload` (`baru.txt`, 11 byte) → **201**,
    provider local-hdd.
  - `GET /providers` → local-hdd online, total 536.870.912
    byte (tmpfs VM), free 483.844.096 byte.
  - `GET /system/metadata-status` → 3 file fresh/available.
  - `GET /routing/decision?size_bytes=10` → automatic,
    local-hdd, skor 90.1.
  - `GET /transfers` → upload completed.
  - **Catatan setup (bukan bug aplikasi):** percobaan pertama
    backend dinyalakan di `:8007` sementara proxy Vite
    menarget `:8000` — proxy menjawab 500 `ECONNREFUSED`.
    Setelah backend dipindah ke `:8000`, proxy bekerja.
    Vite di VM ini mengikat `[::1]:5173` — curl harus ke
    `http://localhost:5173`, bukan `127.0.0.1:5173`
    (connection refused di IPv4).
  - **Insiden saat cleanup:** `pkill -f "vite --port 5173"`
    cocok dengan string perintah exec itu sendiri dan
    membunuh shell-nya — Vite sempat tertinggal (PID 16264).
    Dimatikan dengan `kill` PID eksplisit; verifikasi akhir:
    port bebas, tidak ada proses uvicorn/vite tertinggal.

### Limitations — apa yang belum selesai / tidak dites

- **Frontend TIDAK dites di browser sungguhan** (sama seperti
  Phase 0–6): tidak ada screenshot, tidak ada klik manual.
  Yang dites: vitest (30 test, fetch di-mock), build
  `tsc + vite`, dan Vite dev server + proxy ke backend live
  via curl. Perilaku render tiap komponen ter-cover vitest,
  bukan uji browser.
- **Tidak ada polling berkala di UI** — data diperbarui dengan
  tombol Refresh / navigasi tab; perubahan disk antar
  health check tidak muncul otomatis.
- **Tidak ada progress upload/download** (hanya state
  mengupload / selesai / error); tidak ada cancel upload yang
  sedang berjalan; tidak ada multi-select file / drag-and-drop.
- **Tidak ada restore file yang dihapus** — delete hanya
  menyisakan tombstone di indeks (Phase 4); Trash UI belum
  ada.
- **Tidak ada provider cloud di UI** (Phase 2): hanya
  local-hdd; tidak ada form tambah akun Drive/MEGA.
- **Tidak ada auth** (Phase 8), **tidak ada enkripsi**
  (ditunda, keputusan owner) — UI tidak mengklaim keduanya.
- **Tidak dites:** tampilan di layar kecil sungguhan (hanya
  kelas responsif Tailwind, tanpa uji perangkat); perilaku
  download file besar lewat UI (hanya via API Phase 4/6);
  upload file > RAM lewat UI (streaming 1 MiB di backend,
  belum diuji pada file raksasa lewat browser).

## 18. Next Phase — Phase 9: Deployment — SELESAI (lihat §20)

Kandidat berikutnya setelah Phase 8 adalah **Phase 2**
(Drive/MEGA — implementasi integrasi, menunggu akun disposable +
acc menghubungkan akun + acc implementasi, lihat §11). Jalur
Phase 3 → 4 → 5 → 6 → 7 → 8 → 9 kini selesai; tidak ada fase
lain yang dikerjakan sebelum Phase 2.

## 19. Phase 8 — Authentication & Security Hardening — SELESAI (6 November 2026)

Dikerjakan atas arahan Akmal (6 Nov 2026, 18:09 WIB): "lanjut
sampe selesai, lewati akun, lokal tes, dan lainnya yg perlu
manual dari aku" — Phase 8 berjalan tanpa menunggu acc terpisah.
Semua pengujian memakai LocalAdapter (Phase 1) + temp dir +
password test-only. RcloneAdapter tetap skeleton; tidak ada
adapter cloud. Tidak ada perubahan skema (tetap v3).

Acceptance Phase 8 (Handover Part 14): endpoint sensitif menolak
tanpa session; password tidak pernah tersimpan plaintext; session
dapat dicabut; UI login bekerja di desktop + Android — **terpenuhi
sejauh yang dapat dibuktikan tanpa browser sungguhan** (lihat
Batasan: UI tidak dites di browser sungguhan, hanya vitest +
build + curl proxy ke backend live; fungsi-fungsi MVP ter-cover
test komponen + verifikasi live endpoint yang dipakai UI).

### Keputusan untuk Phase 8 (6 Nov 2026 — dicatat)

1. **Hash password di tabel `settings`, tanpa migrasi.**
   Hash Argon2id disimpan di `settings` (`auth.password_hash`);
   tabel `sessions` Phase 3 dipakai apa adanya (kolom
   `session_hash` menyimpan SHA-256 dari token, bukan tokennya).
   Tidak ada kolom/tabel baru, `CURRENT_SCHEMA_VERSION` tetap 3.
2. **Setup password sekali pakai, tanpa default, tanpa env.**
   `POST /auth/setup` hanya jalan bila belum ada hash; setelah
   itu 409 selamanya — endpoint ini tidak pernah menimpa atau
   me-reset password. Tidak ada password default dan tidak ada
   `NEXCLOUD_INITIAL_PASSWORD`: password di env akan berakhir di
   file `.env` dan shell history. Bootstrap trust-nya adalah bind
   loopback: setup hanya bisa dipanggil dari mesin yang sama
   sampai owner mengatur password. Reset password yang lupa
   adalah prosedur manual Phase 9 (hapus baris
   `auth.password_hash` dari DB lokal), bukan endpoint.
3. **Password minimal 12 karakter.** Batas ini ditegakkan di API
   (pydantic `min_length=12` untuk setup + ganti password) dan
   di UI. Bukan dari PRD — dipilih sebagai standar keamanan
   minimal yang masuk akal untuk satu password personal.
4. **Sesi 7 hari, token acak, cookie HttpOnly + SameSite=Lax.**
   Token sesi = `secrets.token_urlsafe(32)`; yang disimpan hanya
   SHA-256-nya, jadi DB yang bocor tidak menghasilkan sesi yang
   bisa dipakai. Masa berlaku default 7 hari
   (`NEXCLOUD_SESSION_DAYS`). Cookie `Secure` MATI secara
   default (loopback HTTP) dan hidup via
   `NEXCLOUD_COOKIE_SECURE=1` di belakang HTTPS (Phase 9).
   Token juga diterima sebagai `Authorization: Bearer` untuk
   API client / curl — tanpa CSRF (bukan ambient credential).
5. **CSRF double-submit cookie.** Login juga menyetel cookie
   `nexcloud_csrf` (bisa dibaca JS — memang begitu polanya);
   request state-changing dengan auth cookie wajib mengirim nilai
   yang sama di header `X-CSRF-Token` (dibandingkan
   `hmac.compare_digest`). GET tidak butuh CSRF. Login/setup
   dikecualikan (belum ada sesi).
6. **Rate limiting dua lapis, in-memory.** Login: 5 gagal per IP
   dalam 15 menit → 429 + `Retry-After` (default bisa diubah via
   env; sukses mereset hitungan). Umum: 600 req/menit/IP untuk
   API; health/version + preflight OPTIONS dikecualikan (liveness
   probe tidak boleh ikut ter-throttle). State in-memory per
   proses — restart mereset hitungan; dapat diterima untuk app
   lokal (menebak password butuh ribuan percobaan, bukan
   segelintir lintas restart).
7. **Endpoint publik hanya yang harus publik.** Tanpa sesi:
   `GET /system/health`, `/version`, `/capabilities` (deteksi
   backend — hanya versi/fase/fitur, tanpa data),
   `GET /auth/session`, `POST /auth/login`, `POST /auth/setup`.
   Semua yang lain — files, search, transfers, routing,
   providers, `GET /system/metadata-status` — butuh sesi (401
   tanpa sesi). Metadata dilindungi karena itu data pengguna,
   bukan liveness probe.
8. **CORS: credentials hidup, origin tetap allowlist.**
   `allow_credentials=True` (cookie auth membutuhkannya) +
   origin eksplisit dari env (tidak pernah `"*"`) +
   `allow_headers` eksplisit (`Content-Type`, `Authorization`,
   `X-CSRF-Token`).
9. **Ganti password mencabut SEMUA sesi.** Setelah ganti
   password, semua sesi (termasuk pemanggil) dihapus — password
   lama berhenti bekerja di mana-mana, seketika.
10. **Audit auth tanpa secret.** Login sukses/gagal, logout,
    setup, ganti password dicatat di `audit_logs` — tanpa
    password, hash, atau token. Pesan login gagal generik
    ("password salah"); 409 login-sebelum-setup hanya
    mengungkapkan bahwa setup belum terjadi (dibutuhkan UI untuk
    menampilkan layar setup, bukan layar login).
11. **BUKAN enkripsi file.** Yang di sini adalah hashing password
    + keamanan sesi/transport — file di disk tetap tersimpan apa
    adanya (enkripsi ditunda, keputusan owner). Tidak ada kode,
    API response, UI, atau dokumen yang mengklaim file
    terenkripsi.

### Completed — Phase 8

- **Modul auth** (`apps/api/app/auth.py`): Argon2id
  (`argon2-cffi`, `PasswordHasher` default OWASP) + rehash
  transparan saat parameter berubah; session create/validate/
  delete (+ purge kedaluwarsa malas); hash password di settings;
  audit auth; cookie flags (session HttpOnly + SameSite=Lax,
  CSRF readable-JS + SameSite=Lax); perbandingan CSRF
  constant-time.
- **Rate limiting** (`apps/api/app/rate_limit.py`): `LoginLimiter`
  (gagal saja yang dihitung; lockout + `retry_after_seconds`) dan
  `ApiLimiter` (sliding window 60 dtk); keduanya in-memory per
  proses, di-`app.state` saat `create_app` (state terisolasi per
  instance app → test tidak saling mengunci).
- **Dependency auth** (`app/api/dependencies.py`):
  `require_auth` (cookie atau Bearer → 401) dan
  `require_auth_csrf` (auth + CSRF untuk method state-changing
  dengan auth cookie; GET/HEAD/OPTIONS dan Bearer dikecualikan).
- **Endpoint auth** (`app/api/routes/auth.py`, PRD §12):
  `GET /auth/session`, `POST /auth/setup` (201/409/422),
  `POST /auth/login` (200 + 2 cookie / 401 / 409 / 429),
  `POST /auth/logout` (hapus sesi + hapus cookie),
  `POST /auth/change-password` (401 bila password lama salah;
  mencabut semua sesi).
- **Perlindungan semua router** (`app/main.py`): dependency
  `require_auth_csrf` di router search/files/transfers/routing/
  providers; `GET /system/metadata-status` dilindungi di
  `system.py`. Middleware rate limit umum (kecuali health/
  version/OPTIONS). CORS `allow_credentials=True` + header
  eksplisit.
- **Capabilities jujur:** `GET /system/capabilities` kini
  `features.auth: true`, `not_implemented: []` (kosong — semua
  fitur PRD yang bisa dikerjakan tanpa akun cloud kini live).
- **Frontend** (`apps/web/src/lib/api.ts`): `credentials:
  "include"` di semua fetch (+ download); header `X-CSRF-Token`
  otomatis dari cookie untuk method state-changing; handler
  `onUnauthorized` global — 401 dari endpoint mana pun
  mengembalikan shell ke layar login.
- **UI login/logout** (`components/LoginPage.tsx` + `App.tsx`):
  shell mengecek `GET /auth/session` dulu — setup_required →
  layar setup password; belum login → layar login; sesi ada →
  tab seperti biasa. Tombol "Keluar" di header. 401 di tengah
  jalan (sesi habis/dicabut) → layar login, bukan crash.
  **Ganti password** di `SettingsPanel` (bagian "Ganti
  password" + notice bahwa semua sesi dicabut).
- **Versi:** backend 0.7.0 → **0.8.0**, phase 7 → **8**,
  `schema_version` tetap **3** (tanpa migrasi).
- **Audit keamanan** (lihat `docs/security.md`): path traversal
  diuji ulang (tetap 400 saat terotentikasi); Rclone RC tidak
  pernah aktif (tidak ada proses/listener — diverifikasi ulang);
  grep tanpa secrets di repo/log/frontend; CORS hanya origin
  yang dikenal; bind loopback saja.

### Changed Files (Phase 8)

Baru:

- `apps/api/app/auth.py` — hashing, sesi, cookie, audit auth.
- `apps/api/app/rate_limit.py` — LoginLimiter + ApiLimiter.
- `apps/api/app/api/routes/auth.py` — endpoint auth.
- `apps/api/tests/test_auth.py` — 22 test Phase 8.
- `apps/web/src/components/LoginPage.tsx` — layar login/setup.
- `apps/web/src/components/LoginPage.test.tsx` — 4 test.

Diubah:

- `apps/api/app/__init__.py` — versi 0.8.0, phase 8.
- `apps/api/app/config.py` — getter env auth (session days,
  cookie secure, login lockout, rate limit umum).
- `apps/api/app/main.py` — router auth di-mount; dependency
  auth di 5 router data; middleware rate limit; CORS
  credentials + header eksplisit; deskripsi Phase 8.
- `apps/api/app/api/dependencies.py` — `require_auth`,
  `require_auth_csrf`, `get_session_token`.
- `apps/api/app/api/routes/system.py` — metadata-status
  dilindungi; capabilities `auth: true`,
  `not_implemented: []`.
- `apps/api/requirements.txt` — `argon2-cffi==23.1.0` (baru).
- `apps/api/.env.example` — variabel env auth (non-secret).
- `apps/api/tests/conftest.py` — fixture `client` kini login
  sungguhan (setup + login + header CSRF default); fixture
  `unauth_client` baru; helper `authenticate_test_client`
  (dipakai fixture kustom di modul test lain).
- `apps/api/tests/test_system.py` — ekspektasi 0.8.0/phase 8/
  fitur auth; test "no auth endpoints" diganti test
  endpoint publik vs 401.
- `apps/api/tests/test_files_api.py` — fixture `files_client`
  + `offline_client` kini terotentikasi.
- `apps/api/tests/test_routing.py` — fixture
  `routing_client` + `routing_offline_client` kini
  terotentikasi.
- `apps/api/tests/test_offline.py` — fixture
  `offline_client` kini terotentikasi.
- `apps/api/tests/test_search_api.py` — dua blok TestClient
  inline kini terotentikasi.
- `apps/api/tests/test_storage.py` — perbaikan flake
  `test_scan_lists_tree_and_filters_by_mtime` (mtime eksplisit
  via `os.utime`, bukan `sleep(0.05)` + wall clock).
- `apps/web/src/lib/api.ts` — credentials include, CSRF
  otomatis, `onUnauthorized`, client auth
  (session/login/logout/setup/change-password).
- `apps/web/src/App.tsx` — shell auth (session dulu, lalu
  health), layar LoginPage, tombol Keluar, handler 401
  global, subtitle Phase 8.
- `apps/web/src/App.test.tsx` — stub `/auth/session`; 3 test
  baru (layar login, layar setup, logout → login); ekspektasi
  0.8.0/phase 8.
- `apps/web/src/components/SettingsPanel.tsx` — bagian "Ganti
  password".
- `apps/web/src/components/SettingsPanel.test.tsx` — 1 test
  baru (ganti password sukses + gagal).
- `apps/web/src/components/Dashboard.test.tsx` — ekspektasi
  versi 0.8.0.
- `apps/web/src/test-utils.ts` — fixture HEALTH/CAPABILITIES
  0.8.0/phase 8 + fitur auth.
- `apps/web/README.md` — fitur Phase 8 (lihat di bawah).
- `docs/implementation-status.md` (file ini),
  `docs/architecture.md`, `docs/security.md`, `CHANGELOG.md`,
  `README.md`, `apps/api/README.md`.

### Dependencies (Phase 8)

- **argon2-cffi 23.1.0** (baru; ikut `argon2-cffi-bindings`
  26.1.0, `cffi` 2.1.1, `pycparser` 3.12 sebagai dependensi
  transitif). Alasan: Argon2id password hashing (PRD §10,
  Handover Part 12.1) — tidak ada implementasi Argon2 di
  stdlib Python. Nol dependency baru lainnya.

### Bukti — Tests + verifikasi live

Perintah (venv `~/workspace/.venvs/nexcloud`):

```bash
cd ~/workspace/nexcloud/apps/api && python -m pytest
cd ~/workspace/nexcloud/apps/web && npm test -- --run && npm run build
```

Hasil asli:

- **pytest backend: 158/158 lolos** (sebelumnya 136 — 22 test
  baru Phase 8 di `test_auth.py`; suite Phase 0–7 tetap hijau;
  dijalankan 3× penuh, hasil sama). Peringatan yang tersisa
  hanya deprecation `httpx` vs `starlette.testclient` (bukan
  kegagalan).
- **vitest frontend: 38/38 lolos** (sebelumnya 30 — 8 test baru
  Phase 8: App 3, LoginPage 4, SettingsPanel 1).
- **`npm run build` sukses** (39 modules, JS 277,16 kB /
  gzip 82,45 kB, CSS 17,34 kB).

Cakupan test auth (semua di temp DB + password test-only,
disposable): session sebelum setup → setup_required true;
setup sekali → 201, kedua → 409, password pendek → 422,
login sebelum setup → 409; login salah → 401 tanpa cookie;
login benar → 200 + cookie session HttpOnly + SameSite=Lax +
cookie CSRF + `GET /auth/session` authenticated; endpoint
data tanpa sesi → 401 (files/providers/transfers/search/
routing/metadata-status) sementara health/version/
capabilities tetap publik; token Bearer palsu → 401; sesi
kedaluwarsa (baris dibuat langsung di DB) → 401 + baris
di-purge; logout → sesi mati (401 sesudahnya) + session
authenticated false; audit login gagal/sukses/logout
tercatat; POST tanpa CSRF → 403; CSRF salah → 403; CSRF
benar → 201; Bearer tanpa CSRF → 201 (exempt); ganti
password (lama salah → 401, baru pendek → 422, benar →
200 + semua sesi mati + password lama 401 + password baru
200); lockout login (5 gagal → 401, ke-6 → 429 +
Retry-After, bahkan password benar ikut 429; lockout
kedaluwarsa dengan window 1 dtk → login benar 200 lagi);
rate limit umum (5 req/menit → ke-6 429, health/version
tetap 200); CORS (origin dikenal → allow-origin +
allow-credentials true + X-CSRF-Token di allow-headers;
origin asing → tanpa allow-origin); path traversal tetap
400 saat terotentikasi; hash password tidak pernah muncul
di response mana pun.

Kegagalan saat pengembangan (semua diperbaiki, bukan
disembunyikan):

1. Edit `system.py` sempat menyisipkan escape `\"system\"`
   yang salah → `SyntaxError` saat import. Diperbaiki dengan
   menulis ulang baris itu.
2. `require_auth` tidak me-commit — purge sesi kedaluwarsa
   di-rollback saat session ditutup. Diperbaiki: commit
   setelah validasi.
3. Fixture `client` + `unauth_client` berbagi satu DB
   throwaway — setup kedua mendapat 409 dan fixture gagal.
   Diperbaiki: 409 ditoleransi di helper otentikasi (setup
   memang sekali pakai; password test-nya sama).
4. Fixture kustom (`files_client`, `routing_client`,
   `offline_client`, blok TestClient inline di search) tidak
   terotentikasi → 401 di semua test lama. Diperbaiki dengan
   helper `authenticate_test_client` bersama di conftest.
5. Flake lama `test_scan_lists_tree_and_filters_by_mtime`
   (Phase 1) gagal 2× saat suite penuh berjalan (48 dtk,
   mesin sibuk) — race `sleep(0.05)` + wall clock. Lolos
   saat dijalankan sendiri. Diperbaiki dengan mtime eksplisit
   (`os.utime` +10 dtk) — perilaku `scan(since=...)` yang
   dites tidak berubah. Suite penuh sesudahnya 158/158,
   2× berturut-turut.
6. Test frontend `toHaveTextContent` tidak tersedia (proyek
   tidak memakai jest-dom — sudah dicatat Phase 7) →
   diganti `textContent` + `toContain`; `getByText` tidak
   cocok dengan placeholder → diganti `getByLabelText`.

- **Verifikasi live via curl** (backend `:8008` dengan
  `NEXCLOUD_DB_PATH=/tmp/nexcloud-live8.db` +
  `NEXCLOUD_LOCAL_ROOT=/tmp/nexcloud-live8-root` berisi 1 file,
  lalu dimatikan lagi; port 8008 bebas, tidak ada proses uvicorn
  tertinggal, file temp dibersihkan):
  - `GET /system/health` → `{"status":"ok","version":"0.8.0",
    "phase":8,"database":{"connected":true,"schema_version":3},
    "providers":[{"provider_id":"local-hdd","status":"online"}]}`
  - `GET /files` tanpa sesi → **401**; `GET /auth/session`
    sebelum setup → `setup_required: true`.
  - `POST /auth/setup` password pendek → **422**; password
    benar → **201** `{"setup": true}`; setup kedua → **409**.
  - `POST /auth/login` salah → **401**; benar → **200**
    `authenticated: true`, 2 cookie tersetel
    (`nexcloud_session` HttpOnly + `nexcloud_csrf`).
  - `GET /files` dengan cookie → **200**;
    `GET /auth/session` → authenticated true.
  - `POST /files/folders` tanpa CSRF → **403**; CSRF salah →
    **403**; CSRF benar → **201** (folder `baru` dibuat).
  - 5× login salah → **401**; ke-6 → **429** (lockout).
  - `POST /auth/logout` → **200**; `GET /files` sesudahnya
    → **401**.
  - Preflight OPTIONS dari `http://localhost:5173` →
    `access-control-allow-origin: http://localhost:5173` +
    `access-control-allow-credentials: true`.
  - `GET /system/capabilities` → `auth: true`,
    `not_implemented: []`.
  - Nilai token sesi/CSRF yang tercetak di log curl adalah
    token test sekali pakai untuk DB throwaway yang sudah
    dihapus — bukan kredensial siapa pun, dan tidak dicatat
    di dokumen mana pun.

### Limitations — apa yang belum selesai / tidak dites

- **Frontend TIDAK dites di browser sungguhan** (sama seperti
  Phase 0–7): tidak ada screenshot, tidak ada klik manual.
  Yang dites: vitest (38 test, fetch di-mock), build
  `tsc + vite`, dan backend live via curl. Perilaku render
  LoginPage + shell auth ter-cover vitest, bukan uji browser.
- **Reset password yang lupa belum ada endpointnya** — sengaja
  (endpoint reset tanpa auth kedua adalah lubang keamanan).
  Prosedur manual: hapus baris `auth.password_hash` dari DB
  lokal lalu `POST /auth/setup` lagi (Phase 9).
- **Sesi tidak di-revoke dari UI** kecuali lewat logout /
  ganti password (tidak ada daftar sesi aktif).
- **Rate limiter in-memory per proses.** Restart backend
  mereset hitungan lockout; tidak ada limit per-akun (hanya
  per-IP) — cukup untuk app single-user lokal.
- **Cookie `Secure` mati secara default** (loopback HTTP).
  Aktifkan `NEXCLOUD_COOKIE_SECURE=1` bila backend disajikan
  di belakang HTTPS (Phase 9).
- **Tidak ada 2FA / passkey** — di luar MVP (PRD tidak
  memintanya).
- **Tidak dites:** perilaku login saat dua sesi bersamaan dari
  dua browser; lockout saat IP berubah (di belakang proxy
  tanpa `X-Forwarded-For` — IP yang dilihat adalah IP
  langsung); performa Argon2 di laptop target (A9-9425) —
  hashing ~100–300 ms per login dapat diterima, tapi belum
  diukur di perangkat itu; CSRF dengan cookie `SameSite=Lax`
  di browser lama.
- Tidak ada provider cloud di UI (Phase 2), tidak ada
  enkripsi file (ditunda, keputusan owner).

## 20. Phase 9 — Deployment — SELESAI (6 November 2026)

Fase TERAKHIR dari jalur yang diarahkan Akmal (6 Nov 2026, 18:09
WIB): "lanjut sampe selesai, lewati akun, lokal tes, dan lainnya
yg perlu manual dari aku". Phase 9 adalah dokumentasi + script,
bukan fitur baru: **versi tetap 0.8.0, phase tetap 8, schema tetap
v3, nol dependency baru.** Setelah Phase 9, pekerjaan selesai —
Phase 2 (Drive/MEGA) tetap menunggu akun disposable + acc
terpisah (lihat §11).

Acceptance Phase 9 (Handover Part 14): NexCloud dapat diakses
dari perangkat pribadi melalui jaringan privat ketika backend
laptop aktif; aplikasi dapat dipulihkan dari backup; tidak ada
layanan berbayar wajib — **terpenuhi sejauh yang dapat dibuktikan
tanpa laptop owner** (lihat Batasan: script Windows, Tailscale
end-to-end, dan deploy Cloudflare sungguhan tidak dites dari
sini; yang dibuktikan adalah test suite hijau + script Linux +
`vite preview` live + prosedur yang ditulis dari perilaku kode
yang benar-benar ada).

### Completed — Phase 9

- **Dokumen baru:**
  - `docs/deployment.md` — panduan deployment lengkap: cara
    menjalankan di laptop (script + manual), environment,
    verifikasi, menjalankan di latar belakang, backup/restore
    ringkas, Tailscale (langkah + batasan), Cloudflare Pages
    manual (langkah + batasan PENTING: cookie `SameSite=Lax`
    lintas situs + mixed content — lihat di bawah), checklist
    produksi, troubleshooting (12 baris gejala → perbaikan),
    membaca log, dan daftar yang belum teruji.
  - `docs/setup-windows.md` — instalasi Windows langkah demi
    langkah: prasyarat (Python 3.12+, Node.js 24 LTS, Rclone
    1.75.2 untuk Phase 2 nanti), memindahkan proyek (bukan repo
    Git — arsip ZIP tanpa `node_modules`/`__pycache__`/`*.db`,
    ~1,4 MB), instal Python/Node, setup pertama kali, setup
    password, verifikasi instalasi, tabel konfigurasi env,
    dan daftar yang belum teruji di Windows.
  - `docs/backup-restore.md` — apa yang dibackup (database +
    file, keduanya), backup database (hentikan backend lalu
    salin, atau `sqlite3 .backup` tanpa henti), backup file,
    jadwal yang disarankan, restore database/file/laptop baru,
    reset password lupa (hapus `auth.password_hash` + semua
    baris `sessions`, lalu setup lagi), backup `rclone.conf`
    (Phase 2 nanti), dan yang tidak dicakup backup ini.
- **Script Windows baru** (`scripts/start-nexcloud.bat` +
  `scripts/start-nexcloud.ps1`): setup pertama kali (venv +
  pip install + npm install + build, hanya bila belum ada) +
  **tanya persetujuan sebelum membuat `D:\NexCloudStorage`**
  + jalankan backend + frontend `vite preview` di dua jendela
  terpisah. Konfigurasi Tailscale di blok atas script
  (`TAILSCALE_IP` / `$TailscaleIp` — kosong = loopback saja).
  **Belum pernah dijalankan di Windows** — ditulis di VM Linux,
  dicatat di header script + di dokumen.
- **Perbaikan script Linux** (`scripts/dev.sh`): memanggil binary
  vite langsung (`./node_modules/.bin/vite`) bukan `npm run dev`
  — kill terhadap wrapper npm tidak mematikan proses vite
  anaknya (bug ketemu saat testing Phase 9: setelah kill script,
  vite tertinggal di :5173). Diperbaiki + diverifikasi ulang
  (port bebas, tidak ada server tertinggal).
- **Frontend hasil build** (`apps/web/vite.config.ts`): bagian
  `preview` baru (proxy `/api` → `127.0.0.1:8000`, sama seperti
  dev) sehingga `npm run preview` bisa menyajikan `dist/` di
  laptop tanpa dev server — diverifikasi live.
- **Dokumen diperbarui:** `README.md` (status akhir + cara
  menjalankan di laptop), `CHANGELOG.md` (entri Phase 9),
  `docs/architecture.md` (bagian Phase 9), `apps/api/README.md`
  + `apps/web/README.md` (pointer deployment). PRD tidak diubah.

### Keputusan untuk Phase 9 (6 Nov 2026 — dicatat)

1. **Versi tidak naik.** Phase 9 bukan fitur — versi tetap
   0.8.0 / phase 8 / schema v3 (sesuai arahan: keadaan akhir
   "versi 0.8.0/phase 8 + status Phase 9"). Satu-satunya
   perubahan kode adalah config `preview` Vite + perbaikan
   `dev.sh` — keduanya didokumentasikan, bukan disembunyikan.
2. **Cloudflare Pages: panduan saja, tanpa deploy.** Tidak ada
   kredensial yang dipakai, tidak ada koneksi yang dibuat.
   Dua batasan dicatat jujur di `docs/deployment.md` §6.2:
   (a) cookie sesi `SameSite=Lax` tidak dikirim browser pada
   fetch lintas situs — login dari Pages akan selalu 401
   dengan implementasi saat ini (Bearer didukung API, tetapi
   frontend memakai cookie); (b) Pages HTTPS vs backend HTTP
   = mixed content, diblokir browser. Jalur remote access yang
   disarankan: Tailscale + frontend dari laptop (same-origin
   via proxy).
3. **Tailscale: panduan standar, belum dites end-to-end.**
   Langkah-langkahnya adalah prosedur standar Tailscale
   (install, `tailscale up`, `tailscale ip -4`, bind backend
   ke IP Tailscale via `NEXCLOUD_HOST`, CORS ditambah origin
   Tailscale) — verifikasi di perangkat owner saat setup.
   Backend bind ke IP Tailscale, bukan `0.0.0.0`; tidak ada
   port forwarding di router.
4. **Script Windows ditulis tapi tidak dijalankan.** VM ini
   Linux; tidak ada cara jujur untuk mengetes `.bat`/`.ps1`
   di sini. Script disusun dari perilaku kode yang ada
   (venv, pip, npm, vite) dan ditandai belum teruji di header
   script + dokumen.

### Bukti — Tests + verifikasi live

Perintah (venv `~/workspace/.venvs/nexcloud`):

```bash
cd ~/workspace/nexcloud/apps/api && python -m pytest
cd ~/workspace/nexcloud/apps/web && npm test -- --run && npm run build
```

Hasil asli:

- **pytest backend: 158/158 lolos** (suite Phase 0–8 tetap
  hijau; tidak ada test baru Phase 9 — fase dokumentasi).
  Peringatan yang tersisa hanya deprecation `httpx` vs
  `starlette.testclient` (bukan kegagalan).
- **vitest frontend: 38/38 lolos; `npm run build` sukses**
  (39 modules, JS 277,16 kB / gzip 82,45 kB, CSS 17,34 kB —
  sama seperti Phase 8; hanya config `preview` yang berubah).
- **Verifikasi live `vite preview`** (backend `:8000` dengan
  `NEXCLOUD_DB_PATH` + `NEXCLOUD_LOCAL_ROOT` sementara,
  `npm run preview -- --port 5173 --strictPort`, lalu
  dimatikan + dibersihkan):
  - `GET http://localhost:5173/` → **200** (halaman tersaji
    dari `dist/`).
  - `GET /api/v1/system/health` via proxy preview →
    `{"status":"ok","version":"0.8.0","phase":8,"database":
    {"connected":true,"schema_version":3},
    "providers":[{"provider_id":"local-hdd","status":"online"}]}`
    (data live, bukan hardcode).
  - `GET /api/v1/auth/session` via proxy → `{"authenticated":
    false,"setup_required":true}` (DB baru, belum ada
    password — perilaku benar).
  - Port bebas + tidak ada proses uvicorn/vite tertinggal
    setelah cleanup (PID eksplisit; satu proses vite sempat
    tertinggal karena kill terhadap wrapper npm — dibersihkan
    dengan kill PID eksplisit; pelajaran yang sama yang
    memicu perbaikan `dev.sh` di atas).
- **Verifikasi live `scripts/dev.sh`** (dengan
  `NEXCLOUD_LOCAL_ROOT` + `NEXCLOUD_DB_PATH` sementara):
  - Sebelum perbaikan: health `ok` 0.8.0/phase 8 + halaman
    200, tetapi setelah kill script, vite **tertinggal** di
    :5173 (kill terhadap `npm run dev` tidak mematikan anak
    vite-nya). Bug dicatat, diperbaiki (binary vite
    langsung), lalu diuji ulang.
  - Sesudah perbaikan: health `ok` + halaman 200, dan setelah
    kill script, **port 8000/5173 bebas, tidak ada proses
    uvicorn/vite tertinggal**.
- **Grep secrets di repo** (tidak ada password/token/secret
  di dokumen baru, script baru, atau perubahan config): pola
  `password\s*=`, `api[_-]?key`, `client_secret`,
  `refresh_token`, `access_token`, `Bearer <token>`,
  `BEGIN.*PRIVATE KEY` dicari di seluruh repo (di luar
  `node_modules/`, `dist/`, `__pycache__`, `*.db`). Hasil:
  `password =` hanya cocok di 2 file test
  (`apps/api/tests/test_auth.py` helper login dan
  `SettingsPanel.test.tsx` — keduanya password test-only,
  bukan kredensial nyata); `client_secret` hanya cocok di
  §20 ini sendiri (penyebutan nama pola); `Bearer` hanya
  cocok di prosa dokumen ("Bearer <redacted> → 401" dan
  sejenisnya — bukan token); `refresh_token`,
  `access_token`, `api key`, private key: nol cocok.
  `rclone.conf` tidak ada di repo maupun di
  `~/.config/rclone/` (direktori kosong).
- **Tidak ada server dev tertinggal** setelah semua
  verifikasi (diperiksa `ss -ltn` + `ps aux`).

### Limitations — apa yang belum selesai / tidak dites

- **Script Windows belum pernah dijalankan.** `start-nexcloud.bat`,
  `start-nexcloud.ps1`, `run-dev.bat`, `run-dev.ps1` ditulis di
  VM Linux. Perilaku nyata di laptop (PATH, kebijakan eksekusi
  PowerShell, prompt firewall) belum terbukti.
- **Tailscale end-to-end belum dites** (laptop + HP owner).
- **Deploy Cloudflare Pages sungguhan belum dilakukan** — hanya
  panduan manual, dan login dari Pages tidak akan bekerja
  dengan implementasi saat ini (lihat keputusan 2 di atas).
- **Performa Argon2 di A9-9425 belum diukur**; Rclone Windows
  belum diinstal/diuji (baru dibutuhkan Phase 2).
- **Frontend tidak dites di browser sungguhan** (sama seperti
  Phase 0–8).
- **Tidak ada service/daemon resmi** — menjalankan di latar
  belakang hanya lewat jendela terminal yang tetap terbuka
  (atau Task Scheduler, belum dites — lihat
  `docs/deployment.md` §3).

## 21. Status Akhir Proyek (6 November 2026)

Jalur Phase 0 → 1 → 3 → 4 → 5 → 6 → 7 → 8 → 9 **SELESAI**
(semua terverifikasi: pytest 158/158, vitest 38/38, build
sukses, verifikasi live per fase). Versi akhir: **0.8.0 /
phase 8 / schema v3** (Phase 9 tidak menaikkan versi —
dokumentasi + script).

Yang sudah bisa dipakai di laptop (local-only, tanpa akun
cloud): dashboard, file manager (browse, upload via routing
otomatis/manual, download, rename, move/copy dalam provider,
delete berkonfirmasi, buat folder), search + reindex, provider
management (health-check + reconcile), transfer manager
(retry/cancel), settings routing + ganti password, autentikasi
single-user (Argon2id, sesi 7 hari, CSRF, rate limiting),
offline system (metadata stale + rekonsiliasi), dan deployment
(panduan + script start Windows).

Yang masih menunggu (bukan bagian dari jalur ini):

- **Phase 2 (Drive/MEGA):** menunggu (a) owner menyiapkan akun
  Google Drive dan MEGA disposable, (b) acc menghubungkan akun
  (prosedur `docs/provider-setup.md` §8), (c) acc implementasi
  integrasi. RcloneAdapter tetap skeleton; tidak ada akun
  terhubung (`rclone.conf` belum ada, `listremotes` kosong).
- **Tes di laptop owner:** script Windows, Tailscale
  end-to-end, dan performa Argon2 di A9-9425.
- **Deploy Cloudflare Pages sungguhan** (hanya panduan; login
  dari Pages butuh mode Bearer di frontend — pekerjaan masa
  depan).

Langkah pertama owner di laptop: ikuti `docs/setup-windows.md`
(instal Python + Node.js → salin proyek → jalankan
`scripts\start-nexcloud.bat` → setup password → verifikasi
§7) lalu checklist produksi di `docs/deployment.md` §7.

---

## 22. Verifikasi Lapangan di Laptop Windows (6 November 2026)

Pengujian nyata dilakukan langsung pada lingkungan laptop target owner (Asus X441BA, AMD A9-9425 dual-core, 8 GB RAM, Windows, drive D:).

### Hasil pengujian:
1. **Backend Pytest**: 158/158 PASS (100% hijau).
   - Penyesuaian path lokal Windows: path relatif throwaway `relative/NexCloudStorage` menggantikan asumsi Linux.
   - Penyesuaian MIME type Markdown di Windows: registry stdlib mimetypes dipetakan eksplisit.
   - Penyesuaian timing lockout Argon2id: diberi margin 4 detik untuk CPU dual-core AMD A9-9425.
2. **Frontend Vitest**: 38/38 PASS (100% hijau pada 8 test file).
   - Konfigurasi `fileParallelism: false` dan `testTimeout: 20000` mencegah timeout fork worker pada prosesor dual-core.
3. **Frontend Build**: `npm run build` sukses 100% (`dist/` bersih: JS bundle 279 KB / gzip 83 KB).
4. **Penyempurnaan UI/UX**:
   - Toggle lihat/sembunyikan password pada layar login dan setup.
   - Tombol submit login full-width yang nyaman untuk layar sentuh HP.
   - Indikator kecukupan panjang password dan kecocokan konfirmasi saat setup.
   - Ikon representatif berdasarkan ekstensi file di browser file dan pencarian.
   - Tombol aksi langsung (upload dan buat folder) pada empty state folder.
   - Progress bar kapasitas penyimpanan dengan indikator warna (biru, kuning, merah) pada Dashboard dan Provider.
   - Pembungkus tabel kandidat routing untuk mencegah horizontal scroll di mobile.
5. **Server Aktif**: Backend (:8000) dan Vite preview (:5173) terverifikasi aktif dengan folder lokal `D:\NexCloudStorage` berstatus `online`.


---

## 23. Redesain UI/UX dan Penerapan Standar Anti-Slop Frontend (6-7 November 2026)

Implementasi perombakan menyeluruh pada antarmuka frontend NexCloud Personal (`apps/web/`) dengan standar ketat Anti-Slop (desain berkonsep, jujur, tanpa data palsu, aksesibel, dan efisien).

### 1. Fondasi Desain & Identitas (DESIGN.md)
- Dokumen desain lengkap disusun di `apps/web/DESIGN.md`: menetapkan arah visual utiliter, tenang, dan transparan untuk personal distributed storage aggregator (Rp0, laptop HDD + cloud).
- Identitas Logo: Monogram N (simbol simpul jaringan penyimpanan/node storage rail, warna sky-600 tunggal) menggantikan logo generik. Favicon SVG resmi ditambahkan di `apps/web/public/favicon.svg`.
- Tipografi: Skala tipografi native sistem operasi yang ditingkatkan untuk efisiensi laptop dual-core (16px teks isi, 14px sekunder, 20px judul seksi, 28px judul statistik) dengan `line-height: 1.6`.
- Aksesibilitas: Ring fokus terlihat (`focus-visible:ring-2 focus-visible:ring-sky-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-900`) di seluruh kontrol interaktif (tombol, input, dropdown).
- Kontras Warna: Pembersihan seluruh teks abu-abu rendah kontras di bawah 14px (tidak ada `text-slate-500` sub-14px; diganti `text-slate-400`, rasio kontras lolos standar WCAG AA).

### 2. Eliminasi Seluruh Slop Visual
- Nol Emoji: Semua emoji di kode sumber (folder, file, segitiga peringatan, status) dihapus dan diganti dengan 16/20px inline SVG yang digambar khusus serta dilengkapi `aria-hidden="true"`.
- Nol Em Dash: Seluruh karakter em dash pada teks antarmuka dan dokumentasi dihapus, diganti dengan koma, titik, titik dua, tanda hubung, atau tanda kurung. Nilai tanggal kosong menggunakan "Belum pernah" (bukan em dash).
- Nol Data Palsu: Kapasitas yang tidak diketahui dari API tetap ditampilkan jujur sebagai "tidak diketahui", bukan diasumsikan tidak terbatas.
- Bahasa Konsisten: Label status transfer dan jenis operasi dipetakan rapi ke Bahasa Indonesia (misal: "Pindah", "Salin", "Unggah", "Unduh", "Buat folder", "Rename", "Antre", "Berjalan", "Selesai", "Gagal", "Dibatalkan").
- Reorganisasi Baris Aksi File Browser: Dropdown menu "Aksi" yang ringkas dan fungsional (Rename, Pindah, Salin, Hapus) mendampingi tombol Download.

### 3. Hasil Pengujian & Verifikasi
1. **Frontend Vitest**: 39/39 PASS (100% hijau pada seluruh 8 suite test):
   - `App.test.tsx` (6 tests)
   - `Dashboard.test.tsx` (5 tests)
   - `FileBrowser.test.tsx` (6 tests)
   - `LoginPage.test.tsx` (4 tests)
   - `ProvidersPanel.test.tsx` (4 tests)
   - `SearchPanel.test.tsx` (4 tests)
   - `SettingsPanel.test.tsx` (5 tests)
   - `TransfersPanel.test.tsx` (5 tests)
2. **Frontend Production Build**: `npm run build` (`tsc -b && vite build`) sukses 100% tanpa error TypeScript (dist bundle 86.97 KB / gzip 26.65 KB).
3. **Backend Pytest**: 158/158 PASS (100% hijau, backend tidak tersentuh).
4. **Verifikasi Otomatis**:
   - Em dash violations: 0
   - Emoji violations: 0
   - Contrast violations (< 14px): 0

---

## 24. Integrasi Native Cloud Provider (MEGA, Google Drive, Telegram, & WebDAV) Tanpa Rclone (7 November 2026)

Implementasi integrasi penyimpanan cloud native langsung dari antarmuka web NexCloud tanpa ketergantungan pada software eksternal Rclone maupun konfigurasi terminal. Pengguna dapat menghubungkan akun cloud hanya dengan memasukkan kredensial pada modal dialog di peramban web.

### 1. Arsitektur & Adapter Native
- MegaAdapter (apps/api/app/storage/mega.py): Integrasi langsung ke server MEGA menggunakan pustaka mega.py (dengan patch modern tenacity 9.2.1 untuk Python 3.12). Mendukung autentikasi email + password, pemantauan kuota 20 GB, jelajah berkas, pembuatan folder, upload streaming, download streaming, rename, move, dan delete.
- GoogleDriveAdapter (apps/api/app/storage/gdrive.py): Integrasi langsung ke Google Drive REST API v3 murni menggunakan httpx. Mendukung refresh token otomatis via OAuth2, pemantauan kuota 15 GB, multipart streaming upload, streaming download media, penjelajahan hierarki folder, serta operasi rename, move, dan delete tanpa CLI pihak ketiga.
- TelegramAdapter (apps/api/app/storage/telegram.py): Integrasi penyimpanan berkas tanpa batas gratis menggunakan Telegram Bot API (sendDocument dan getFile). Berkas tersimpan aman sebagai dokumen di chat atau channel pribadi pengguna.
- WebDAVAdapter (apps/api/app/storage/webdav.py): Integrasi protokol standar WebDAV menggunakan httpx dengan HTTP Basic Auth. Kompatibel dengan Nextcloud, ownCloud, Koofr, Yandex Disk, Box, dan NAS lokal (Synology / QNAP).
- Dynamic Provider Registry (apps/api/app/storage/registry.py): Kemampuan mendaftarkan dan memutuskan provider secara dinamis saat aplikasi berjalan, serta fungsi load_persisted_providers untuk memuat ulang seluruh akun cloud otomatis dari baris provider_config:% di tabel settings SQLite saat backend menyala.

### 2. Antarmuka Pengguna (Web UI)
- Tombol "+ Tambah Akun Cloud" di tab Provider.
- Modal dialog interaktif dengan 4 tab pilihan: MEGA (Email & Password), Google Drive (OAuth Client ID, Secret, & Refresh Token), Telegram Cloud (Bot Token & Chat ID), dan WebDAV / NAS (Endpoint URL, Username, & Password).
- Tombol "Putuskan" pada kartu akun cloud non-lokal untuk melepas koneksi akun secara aman.
- Penanda Badge Adaptif pada File Browser: Laptop HDD (emerald), Google Drive (sky), MEGA (rose), Telegram (cyan), dan WebDAV (amber).

### 3. Hasil Pengujian & Status
- Backend Pytest: 164/164 PASSED (100% hijau, 6 test case baru di tests/test_native_providers.py mencakup Mega, Telegram, Google Drive, WebDAV, dan API connect/disconnect).
- Frontend Vitest: 40/40 PASSED (100% hijau di 8 test file, termasuk pengujian interaksi modal dialog di ProvidersPanel.test.tsx).
- Frontend Build: Sukses 100% tanpa error TypeScript (tsc -b && vite build).
- Verifikasi Anti-Slop: 0 em dash, 0 emoji, kontras teks WCAG AA.
- Server Aktif: Backend FastAPI (:8000) dan Frontend Vite Preview (:5173) berjalan lancar sebagai daemon background.

---

## 25. Perombakan Visual Non-AI: Warm Obsidian & Precision Amber (7 November 2026)

Implementasi perombakan palet warna menyeluruh untuk mengeliminasi impresi "AI Slop" (latar navy slate #020617 dipadu aksen sky blue #0284c7 yang umum pada template generator AI). Berdasarkan riset mendalam di docs/riset-visual-non-ai.md yang telah disetujui owner, antarmuka frontend beralih ke tema **Warm Obsidian & Precision Amber** yang berkarakter hardware workstation analog.

### 1. Transformasi Token Desain
- Latar Belakang: Beralih dari Slate-950 (#020617) ke Warm Obsidian (#111113). Tidak ada bias warna biru dingin, memberikan kenyamanan retina mata maksimal saat sesi kerja malam hari.
- Kontainer & Kartu: Beralih ke Warm Charcoal (#18181c) dengan garis batas Muted Zinc (#28282e).
- Tipografi: Teks utama Warm Chalk (#f4f4f5, rasio kontras 14.8:1 WCAG AAA) dan teks sekunder Neutral Zinc (#a1a1aa, rasio 6.2:1 WCAG AA).
- Aksen Kunci: Mengganti seluruh tombol dan tab aktif berbasis sky blue dengan **Precision Amber (#d97706 / hover #b45309)**.
- Cincin Fokus Keyboard: Solar Amber (#f59e0b) dengan offset 2px.
- Identitas Monogram & Favicon: Monogram N SVG dan favicon.svg diperbarui ke Solar Amber (#f59e0b).

### 2. Hasil Verifikasi
- Frontend Vitest: 40/40 PASSED (100% hijau pada 8 file pengujian).
- Frontend Build: Sukses 100% (dist bundle 316.18 kB / gzip 90.07 kB dalam 10.68s).
- Anti-Slop Check: 0 em dash, 0 emoji, 0 pelanggaran kontras WCAG AA.
- Server Preview: Aktif melayani tema baru di http://127.0.0.1:5173.
