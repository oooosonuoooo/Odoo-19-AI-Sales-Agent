#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PID_FILE="$PROJECT_ROOT/deployment/state/cloudflared.pid"
if [[ -f "$PID_FILE" ]]; then
  TPID="$(cat "$PID_FILE")"
  if kill -0 "$TPID" 2>/dev/null; then
    kill "$TPID" 2>/dev/null || true
    sleep 1
    kill -9 "$TPID" 2>/dev/null || true
  fi
  rm -f "$PID_FILE"
fi
echo "Cloudflare tunnel stopped."
