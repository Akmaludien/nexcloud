#!/usr/bin/env bash
# NexCloud API — dev server (Linux). Binds loopback only.
set -euo pipefail
cd "$(dirname "$0")"
VENV="${NEXCLOUD_VENV:-$HOME/workspace/.venvs/nexcloud}"
exec "$VENV/bin/uvicorn" app.main:app --host "${NEXCLOUD_HOST:-127.0.0.1}" --port "${NEXCLOUD_PORT:-8000}"
