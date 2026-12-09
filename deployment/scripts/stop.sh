#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$PROJECT_ROOT"

"$PROJECT_ROOT/deployment/scripts/tunnel-stop.sh" || true
docker compose down

WORKER_PID_FILE="$PROJECT_ROOT/deployment/state/antigravity_worker.pid"
if [[ -f "$WORKER_PID_FILE" ]]; then
  WPID="$(cat "$WORKER_PID_FILE")"
  if kill -0 "$WPID" 2>/dev/null; then
    kill "$WPID" 2>/dev/null || true
    sleep 1
    kill -9 "$WPID" 2>/dev/null || true
  fi
  rm -f "$WORKER_PID_FILE"
fi
rm -f "$PROJECT_ROOT/runtime/sockets/antigravity.sock"
echo "Stopped Odoo 19, PostgreSQL, Antigravity worker, and Cloudflare tunnel."
