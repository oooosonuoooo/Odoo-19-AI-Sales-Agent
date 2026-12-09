#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$PROJECT_ROOT"

python3 "$PROJECT_ROOT/scripts/init_env.py"

mkdir -p "$PROJECT_ROOT/runtime/logs" "$PROJECT_ROOT/deployment/state"

# Start isolated Antigravity CLI runtime worker if not already running
WORKER_PID_FILE="$PROJECT_ROOT/deployment/state/antigravity_worker.pid"
if [[ -f "$WORKER_PID_FILE" ]] && kill -0 "$(cat "$WORKER_PID_FILE")" 2>/dev/null; then
  echo "Antigravity worker already running (PID $(cat "$WORKER_PID_FILE"))."
else
  # Start the host worker with only its explicit settings. Compose still reads
  # the project .env file for interpolation when `docker compose up` runs below.
  WORKER_PYTHON="$(command -v python3)"
  WORKER_XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
  WORKER_DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=$WORKER_XDG_RUNTIME_DIR/bus}"
  nohup env -i PATH="/usr/local/bin:/usr/bin:/bin" PYTHONNOUSERSITE=1 \
    XDG_RUNTIME_DIR="$WORKER_XDG_RUNTIME_DIR" \
    DBUS_SESSION_BUS_ADDRESS="$WORKER_DBUS_SESSION_BUS_ADDRESS" \
    "$WORKER_PYTHON" - "$PROJECT_ROOT" \
    > "$PROJECT_ROOT/runtime/logs/antigravity_worker.log" 2>&1 <<'PY' &
from pathlib import Path
import os
import sys

project_root = Path(sys.argv[1]).resolve()
dotenv_path = project_root / ".env"
worker_keys = {
    "AGY_WORKER_SHARED_SECRET",
    "AGY_WORKER_HOST_SOCKET",
    "AGY_WORKER_SOCKET",
    "AGY_WORKER_TCP_HOST",
    "AGY_WORKER_TCP_PORT",
    "AGY_BIN",
    "BWRAP_BIN",
    "AGY_ENABLE_BWRAP",
    "AGY_ISOLATED_HOME",
    "AGY_DEFAULT_MODEL",
    "AGY_COMPLEX_MODEL",
    "AGY_TIMEOUT_SECONDS",
    "AGY_MAX_CONCURRENCY",
    "AGY_RATE_LIMIT_PER_MIN",
}
settings = {}
for line in dotenv_path.read_text(encoding="utf-8").splitlines():
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        continue
    key, value = stripped.split("=", 1)
    key = key.strip()
    if key in worker_keys:
        settings[key] = value.strip()

shared_secret = settings.pop("AGY_WORKER_SHARED_SECRET", "")
if not shared_secret:
    raise SystemExit("AGY_WORKER_SHARED_SECRET is missing; worker was not started.")

isolated_home = settings.get(
    "AGY_ISOLATED_HOME", str(project_root / "runtime" / "antigravity_home")
)
xdg_runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
dbus_address = os.environ.get(
    "DBUS_SESSION_BUS_ADDRESS", f"unix:path={xdg_runtime_dir}/bus"
)
worker_env = {
    "PATH": "/home/sonu/.local/bin:/usr/local/bin:/usr/bin:/bin",
    "HOME": isolated_home,
    "PYTHONNOUSERSITE": "1",
    "PYTHONPATH": str(project_root),
    "XDG_RUNTIME_DIR": xdg_runtime_dir,
    "DBUS_SESSION_BUS_ADDRESS": dbus_address,
    "AGY_WORKER_SHARED_SECRET": shared_secret,
    **settings,
}
os.chdir(project_root)
os.execve(
    sys.executable,
    [sys.executable, "-m", "runtime.antigravity_worker.server"],
    worker_env,
)
PY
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
