#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cleanup() {
  echo ""
  echo "Stopping ChargeWise AI servers..."
  if [[ -n "${BACKEND_PID:-}" ]]; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi
  if [[ -n "${FRONTEND_PID:-}" ]]; then
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

echo "Starting FastAPI backend on port 8000 ..."
(
  cd "$ROOT_DIR/backend"
  .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
) &
BACKEND_PID=$!

# Wait briefly for backend to bind
sleep 1.5

echo "Starting Vite frontend on port 5173 ..."
(
  cd "$ROOT_DIR/frontend"
  npm run dev
) &
FRONTEND_PID=$!

get_lan_ip() {
  local lan_address
  for interface in en0 en1; do
    lan_address="$(/usr/sbin/ipconfig getifaddr "$interface" 2>/dev/null || true)"
    if [[ -n "$lan_address" ]]; then
      printf '%s' "$lan_address"
      return
    fi
  done
}

LAN_ADDRESS="$(get_lan_ip)"
echo "Open on this Mac: http://localhost:5173"
if [[ -n "$LAN_ADDRESS" ]]; then
  echo "Open on a phone on the same Wi-Fi: http://$LAN_ADDRESS:5173"
else
  echo "Open on a phone using this Mac's Wi-Fi address on port 5173."
fi

wait
