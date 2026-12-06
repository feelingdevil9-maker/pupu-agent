#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  PYTHON_BIN="${PYTHON_BIN:-$(command -v python3.12 || command -v python3)}"
  "$PYTHON_BIN" -m venv .venv
fi
.venv/bin/python -m pip install -q -r backend/requirements.txt
if [ ! -d frontend/node_modules ]; then npm ci --prefix frontend --no-audit --no-fund; fi
npm run build --prefix frontend
LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || true)"
printf '\n应用已启动（本机）：http://127.0.0.1:%s\n' "${PORT:-8000}"
if [ -n "$LAN_IP" ]; then
  printf '同局域网其他电脑可访问：http://%s:%s\n' "$LAN_IP" "${PORT:-8000}"
fi
exec .venv/bin/python -m uvicorn backend.main:app --host "${HOST:-0.0.0.0}" --port "${PORT:-8000}"
