# NexCloud API — dev server (Windows PowerShell). Binds loopback only.
# Prasyarat: py -m venv .venv ; .\.venv\Scripts\pip install -r requirements.txt
Set-Location $PSScriptRoot
& .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
