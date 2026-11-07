@echo off
REM NexCloud API — dev server (Windows cmd). Binds loopback only.
REM Prasyarat: py -m venv .venv  &&  .\.venv\Scripts\pip install -r requirements.txt
cd /d %~dp0
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
