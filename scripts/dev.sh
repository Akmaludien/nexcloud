#!/usr/bin/env bash
# NexCloud Personal — jalankan backend + frontend dev sekaligus (Linux).
# Backend: http://127.0.0.1:8000 | Frontend: http://127.0.0.1:5173
# Berhenti dengan Ctrl+C (kedua proses ikut berhenti).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VENV="${NEXCLOUD_VENV:-$HOME/workspace/.venvs/nexcloud}"

cleanup() { kill "$API_PID" "$WEB_PID" 2>/dev/null || true; }
trap cleanup EXIT

cd "$ROOT/apps/api"
"$VENV/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000 &
API_PID=$!

cd "$ROOT/apps/web"
# Phase 9: panggil binary vite langsung, BUKAN `npm run dev` — PID
# `npm run dev` adalah wrapper npm; kill terhadap wrapper tidak
# mematikan proses vite anaknya (server tertinggal di :5173).
# Binary vite ada setelah `npm install` (node_modules/.bin/vite).
./node_modules/.bin/vite --host 127.0.0.1 --port 5173 &
WEB_PID=$!

wait
