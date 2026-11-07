# NexCloud Personal — start backend + frontend (Windows, PowerShell)
# Jalankan dari folder root proyek:  .\scripts\start-nexcloud.ps1
#
# Yang dilakukan script ini (setup pertama kali + setiap start):
#   1. Periksa Python + Node.js sudah terinstal.
#   2. Buat venv backend (.venv) bila belum ada + install requirements.
#   3. Install dependency frontend (node_modules) bila belum ada.
#   4. Build frontend (dist/) bila belum ada.
#   5. TANYA DULU sebelum membuat D:\NexCloudStorage bila belum ada
#      (backend tidak pernah membuat root diam-diam).
#   6. Jalankan backend (uvicorn, :8000) + frontend (vite preview,
#      :5173) di dua jendela terpisah. Tutup kedua jendela untuk berhenti.
#
# KONFIGURASI — ubah bila perlu (lihat docs/deployment.md):
#   $TailscaleIp : isi IP Tailscale laptop (mis. 100.64.1.23) bila ingin
#                  diakses dari HP via Tailscale. Kosongkan = hanya
#                  dari laptop ini (127.0.0.1).
#   $LocalRoot   : folder penyimpanan lokal (default D:\NexCloudStorage).
#
# CATATAN: script ini BELUM PERNAH dijalankan di Windows (ditulis di VM
# Linux, 6 Nov 2026) — bila ada error, lihat docs/deployment.md §8
# (troubleshooting) dan laporkan baris errornya.

$ErrorActionPreference = "Stop"

# --- Konfigurasi (ubah bila perlu) ---
$TailscaleIp = ""                      # contoh: "100.64.1.23"
$LocalRoot   = "D:\NexCloudStorage"
$BackendPort = 8000
$FrontendPort = 5173

$BackendHost = "127.0.0.1"
$FrontendHost = "127.0.0.1"
$CorsOrigins = "http://localhost:5173,http://127.0.0.1:5173"
if ($TailscaleIp -ne "") {
    $BackendHost = $TailscaleIp
    $FrontendHost = $TailscaleIp
    $CorsOrigins = "http://localhost:5173,http://127.0.0.1:5173,http://${TailscaleIp}:5173"
}

Set-Location $PSScriptRoot\..

# --- 1. Prasyarat ---
try { $null = py --version } catch {
    Write-Host "[ERROR] Python tidak ditemukan. Instal Python 3.12+ dari python.org (centang 'Add python.exe to PATH'), lalu ulangi." -ForegroundColor Red
    exit 1
}
try { $null = node --version } catch {
    Write-Host "[ERROR] Node.js tidak ditemukan. Instal Node.js 24 LTS dari nodejs.org, lalu ulangi." -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Python + Node.js ditemukan."

# --- 2. Venv backend ---
if (-not (Test-Path "apps\api\.venv\Scripts\uvicorn.exe")) {
    Write-Host "[SETUP] Membuat venv backend + install requirements..."
    try { py -3.12 -m venv apps\api\.venv } catch { py -m venv apps\api\.venv }
    & "apps\api\.venv\Scripts\pip.exe" install -r apps\api\requirements.txt
} else {
    Write-Host "[OK] Venv backend sudah ada."
}

# --- 3. Dependency frontend ---
if (-not (Test-Path "apps\web\node_modules\vite\bin\vite.js")) {
    Write-Host "[SETUP] Install dependency frontend (npm install, bisa beberapa menit)..."
    Push-Location apps\web
    npm install --legacy-peer-deps
    Pop-Location
} else {
    Write-Host "[OK] node_modules frontend sudah ada."
}

# --- 4. Build frontend ---
if (-not (Test-Path "apps\web\dist\index.html")) {
    Write-Host "[SETUP] Build frontend..."
    Push-Location apps\web
    npm run build
    Pop-Location
} else {
    Write-Host "[OK] Frontend sudah di-build (dist/ ada)."
}

# --- 5. Folder penyimpanan lokal (TANYA DULU, tidak pernah diam-diam) ---
if (-not (Test-Path $LocalRoot)) {
    Write-Host ""
    Write-Host "Folder penyimpanan $LocalRoot belum ada."
    Write-Host "NexCloud hanya akan membaca/menulis DI DALAM folder ini, tidak pernah mengindeks seluruh drive D:."
    $buat = Read-Host "Buat folder $LocalRoot sekarang? (Y/N)"
    if ($buat -eq "Y" -or $buat -eq "y") {
        New-Item -ItemType Directory -Path $LocalRoot | Out-Null
        Write-Host "[OK] Folder dibuat."
    } else {
        Write-Host "[INFO] NexCloud tetap bisa jalan, tapi provider local-hdd akan berstatus offline sampai folder dibuat."
        $lanjut = Read-Host "Lanjutkan start tanpa folder? (Y/N)"
        if ($lanjut -ne "Y" -and $lanjut -ne "y") { Write-Host "Dibatalkan."; exit 0 }
    }
} else {
    Write-Host "[OK] Folder penyimpanan $LocalRoot sudah ada."
}

# --- 6. Jalankan backend + frontend (jendela terpisah) ---
Write-Host ""
Write-Host "[START] Backend  : http://${BackendHost}:${BackendPort} (API)"
Write-Host "[START] Frontend : http://${FrontendHost}:${FrontendPort}"
Write-Host "        Tutup kedua jendela 'NexCloud' untuk berhenti."
Write-Host ""

$env:NEXCLOUD_HOST = $BackendHost
$env:NEXCLOUD_PORT = "$BackendPort"
$env:NEXCLOUD_LOCAL_ROOT = $LocalRoot
$env:NEXCLOUD_CORS_ORIGINS = $CorsOrigins

# Backend: uvicorn langsung. NEXCLOUD_LOCAL_AUTO_CREATE tidak diset
# (default 0 = tidak pernah membuat root diam-diam).
Start-Process -FilePath "apps\api\.venv\Scripts\uvicorn.exe" `
    -ArgumentList "app.main:app", "--host", $BackendHost, "--port", "$BackendPort" `
    -WorkingDirectory "$PWD\apps\api" -WindowStyle Normal

# Frontend: node langsung ke vite.js (bukan `npm run preview`, yang
# wrapper-nya menyulitkan proses dimatikan bersih). `vite preview`
# menyajikan hasil build dist/ + proxy /api ke backend.
Start-Process -FilePath "node" `
    -ArgumentList "node_modules\vite\bin\vite.js", "preview", "--port", "$FrontendPort", "--strictPort", "--host", $FrontendHost `
    -WorkingDirectory "$PWD\apps\web" -WindowStyle Normal

Write-Host "Selesai. Buka http://${FrontendHost}:${FrontendPort} di browser."
Write-Host "Setup password pertama kali lewat layar setup yang muncul di sana."
