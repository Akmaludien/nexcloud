@echo off
REM ============================================================================
REM NexCloud Personal — start backend + frontend (Windows, cmd.exe)
REM Jalankan dari folder root proyek:  scripts\start-nexcloud.bat
REM
REM Yang dilakukan script ini (setup pertama kali + setiap start):
REM   1. Periksa Python + Node.js sudah terinstal.
REM   2. Buat venv backend (.venv) bila belum ada + install requirements.
REM   3. Install dependency frontend (node_modules) bila belum ada.
REM   4. Build frontend (dist/) bila belum ada.
REM   5. TANYA DULU sebelum membuat D:\NexCloudStorage bila belum ada
REM      (backend tidak pernah membuat root diam-diam).
REM   6. Jalankan backend (uvicorn, :8000) + frontend (vite preview,
REM      :5173) di dua jendela terpisah. Tutup kedua jendela untuk berhenti.
REM
REM KONFIGURASI — ubah bila perlu (lihat docs/deployment.md):
REM   TAILSCALE_IP : isi IP Tailscale laptop (mis. 100.64.1.23) bila ingin
REM                  diakses dari HP via Tailscale. Kosongkan = hanya
REM                  dari laptop ini (127.0.0.1).
REM   NEXCLOUD_LOCAL_ROOT : folder penyimpanan lokal (default D:\NexCloudStorage).
REM
REM CATATAN: script ini BELUM PERNAH dijalankan di Windows (ditulis di VM
REM Linux, 6 Nov 2026) — bila ada error, lihat docs/deployment.md §8
REM (troubleshooting) dan laporkan baris errornya.
REM ============================================================================
setlocal EnableDelayedExpansion

set "TAILSCALE_IP="
set "NEXCLOUD_LOCAL_ROOT=D:\NexCloudStorage"
set "BACKEND_PORT=8000"
set "FRONTEND_PORT=5173"

REM --- Tentukan host + CORS dari konfigurasi di atas ---
set "BACKEND_HOST=127.0.0.1"
set "FRONTEND_HOST=127.0.0.1"
set "CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173"
if not "%TAILSCALE_IP%"=="" (
  set "BACKEND_HOST=%TAILSCALE_IP%"
  set "FRONTEND_HOST=%TAILSCALE_IP%"
  set "CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://%TAILSCALE_IP%:5173"
)

cd /d %~dp0..

REM --- 1. Prasyarat ---
py --version >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python tidak ditemukan. Instal Python 3.12+ dari python.org
  echo         (centang "Add python.exe to PATH" saat instalasi), lalu ulangi.
  pause
  exit /b 1
)
node --version >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Node.js tidak ditemukan. Instal Node.js 24 LTS dari nodejs.org,
  echo         lalu ulangi.
  pause
  exit /b 1
)
echo [OK] Python + Node.js ditemukan.

REM --- 2. Venv backend ---
if not exist "apps\api\.venv\Scripts\uvicorn.exe" (
  echo [SETUP] Membuat venv backend + install requirements...
  py -3.12 -m venv apps\api\.venv 2>nul || py -m venv apps\api\.venv
  if errorlevel 1 ( echo [ERROR] Gagal membuat venv. & pause & exit /b 1 )
  apps\api\.venv\Scripts\pip install -r apps\api\requirements.txt
  if errorlevel 1 ( echo [ERROR] pip install gagal. & pause & exit /b 1 )
) else (
  echo [OK] Venv backend sudah ada.
)

REM --- 3. Dependency frontend ---
if not exist "apps\web\node_modules\vite\bin\vite.js" (
  echo [SETUP] Install dependency frontend (npm install, bisa beberapa menit)...
  cd apps\web
  call npm install --legacy-peer-deps
  if errorlevel 1 ( echo [ERROR] npm install gagal. & pause & exit /b 1 )
  cd ..\..
) else (
  echo [OK] node_modules frontend sudah ada.
)

REM --- 4. Build frontend ---
if not exist "apps\web\dist\index.html" (
  echo [SETUP] Build frontend...
  cd apps\web
  call npm run build
  if errorlevel 1 ( echo [ERROR] npm run build gagal. & pause & exit /b 1 )
  cd ..\..
) else (
  echo [OK] Frontend sudah di-build (dist/ ada).
)

REM --- 5. Folder penyimpanan lokal (TANYA DULU, tidak pernah diam-diam) ---
if not exist "%NEXCLOUD_LOCAL_ROOT%" (
  echo.
  echo Folder penyimpanan %NEXCLOUD_LOCAL_ROOT% belum ada.
  echo NexCloud hanya akan membaca/menulis DI DALAM folder ini, tidak pernah
  echo mengindeks seluruh drive D:.
  set /p "BUAT=Buat folder %NEXCLOUD_LOCAL_ROOT% sekarang? (Y/N): "
  if /i "!BUAT!"=="Y" (
    mkdir "%NEXCLOUD_LOCAL_ROOT%"
    if errorlevel 1 ( echo [ERROR] Gagal membuat folder. & pause & exit /b 1 )
    echo [OK] Folder dibuat.
  ) else (
    echo [BATAL] NexCloud tetap bisa jalan, tapi provider local-hdd akan
    echo         berstatus offline sampai folder dibuat. Lanjutkan start? 
    set /p "LANJUT=Lanjutkan start tanpa folder? (Y/N): "
    if /i not "!LANJUT!"=="Y" ( echo Dibatalkan. & pause & exit /b 0 )
  )
) else (
  echo [OK] Folder penyimpanan %NEXCLOUD_LOCAL_ROOT% sudah ada.
)

REM --- 6. Jalankan backend + frontend (jendela terpisah) ---
echo.
echo [START] Backend  : http://%BACKEND_HOST%:%BACKEND_PORT% (API)
echo [START] Frontend : http://%FRONTEND_HOST%:%FRONTEND_PORT%
echo         Tutup kedua jendela "NexCloud" untuk berhenti.
echo.

REM Backend: uvicorn langsung (bukan wrapper) supaya prosesnya bersih.
REM NEXCLOUD_LOCAL_AUTO_CREATE tidak diset (default 0 = tidak pernah
REM membuat root diam-diam).
start "NexCloud API" /D "%CD%\apps\api" cmd /c "set NEXCLOUD_HOST=%BACKEND_HOST%&& set NEXCLOUD_PORT=%BACKEND_PORT%&& set NEXCLOUD_LOCAL_ROOT=%NEXCLOUD_LOCAL_ROOT%&& set NEXCLOUD_CORS_ORIGINS=%CORS_ORIGINS%&& .\.venv\Scripts\uvicorn.exe app.main:app --host %BACKEND_HOST% --port %BACKEND_PORT%"

REM Frontend: node langsung ke vite.js (bukan `npm run preview`, yang
REM wrapper-nya menyulitkan proses dimatikan bersih). `vite preview`
REM menyajikan hasil build dist/ + proxy /api ke backend.
start "NexCloud Web" /D "%CD%\apps\web" cmd /c "node node_modules\vite\bin\vite.js preview --port %FRONTEND_PORT% --strictPort --host %FRONTEND_HOST%"

echo Selesai. Buka http://%FRONTEND_HOST%:%FRONTEND_PORT% di browser.
echo Setup password pertama kali lewat layar setup yang muncul di sana.
endlocal
