#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$PROJECT_ROOT"

python3 "$PROJECT_ROOT/scripts/init_env.py"
set -a
source "$PROJECT_ROOT/.env"
set +a

mkdir -p "$PROJECT_ROOT/runtime/logs" "$PROJECT_ROOT/deployment/state"

# Start isolated Antigravity CLI runtime worker if not already running
WORKER_PID_FILE="$PROJECT_ROOT/deployment/state/antigravity_worker.pid"
if [[ -f "$WORKER_PID_FILE" ]] && kill -0 "$(cat "$WORKER_PID_FILE")" 2>/dev/null; then
  echo "Antigravity worker already running (PID $(cat "$WORKER_PID_FILE"))."
else
  nohup python3 -m runtime.antigravity_worker.server \
    > "$PROJECT_ROOT/runtime/logs/antigravity_worker.log" 2>&1 &
  echo $! > "$WORKER_PID_FILE"
  echo "Started Antigravity worker (PID $(cat "$WORKER_PID_FILE"))."
fi

# Wait briefly for Unix socket readiness
for _ in $(seq 1 20); do
  if [[ -S "$PROJECT_ROOT/runtime/sockets/antigravity.sock" ]]; then
    break
  fi
  sleep 0.5
done

# Start PostgreSQL 18 + Odoo 19 containers
docker compose up -d
echo "Started Docker stack (db + odoo19)."
"$PROJECT_ROOT/deployment/scripts/healthcheck.sh" || true
