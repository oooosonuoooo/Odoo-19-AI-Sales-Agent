#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$PROJECT_ROOT"
WORKER_ONLY=false
if [[ "${1:-}" == "--worker-only" ]]; then
  WORKER_ONLY=true
elif [[ $# -gt 0 ]]; then
  echo "Usage: $0 [--worker-only]" >&2
  exit 2
fi

python3 "$PROJECT_ROOT/scripts/init_env.py"

mkdir -p "$PROJECT_ROOT/runtime/logs" "$PROJECT_ROOT/deployment/state"

# Start isolated Antigravity CLI runtime worker if not already running
WORKER_PID_FILE="$PROJECT_ROOT/deployment/state/antigravity_worker.pid"
WORKER_SOCKET="$PROJECT_ROOT/runtime/sockets/antigravity.sock"
WORKER_STARTED=false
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
  WORKER_STARTED=true
  echo "Started Antigravity worker (PID $(cat "$WORKER_PID_FILE"))."
fi

# Wait for a successful health response; a stale socket file alone is not ready.
WORKER_READY=false
for _ in $(seq 1 20); do
  if python3 -c '
import json, socket, sys
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(1)
try:
    s.connect(sys.argv[1])
    s.sendall(b"GET /health HTTP/1.0\r\nHost: localhost\r\n\r\n")
    response = b""
    while True:
        chunk = s.recv(4096)
        if not chunk: break
        response += chunk
    body = json.loads(response.split(b"\r\n\r\n", 1)[1].decode("utf-8"))
    sys.exit(0 if body.get("ok") is True else 1)
except Exception:
    sys.exit(1)
finally:
    s.close()
' "$WORKER_SOCKET" >/dev/null 2>&1
  then
    WORKER_READY=true
    break
  fi
  if [[ -f "$WORKER_PID_FILE" ]] && ! kill -0 "$(cat "$WORKER_PID_FILE")" 2>/dev/null; then
    break
  fi
  sleep 0.5
done
if [[ "$WORKER_READY" != true ]]; then
  if [[ "$WORKER_STARTED" == true && -f "$WORKER_PID_FILE" ]]; then
    FAILED_WORKER_PID="$(cat "$WORKER_PID_FILE")"
    if [[ "$FAILED_WORKER_PID" =~ ^[0-9]+$ ]] && kill -0 "$FAILED_WORKER_PID" 2>/dev/null; then
      if python3 - "$FAILED_WORKER_PID" <<'PY'
from pathlib import Path
import sys

try:
    args = Path(f"/proc/{sys.argv[1]}/cmdline").read_bytes().split(b"\0")
except OSError:
    raise SystemExit(1)
raise SystemExit(0 if b"runtime.antigravity_worker.server" in args else 1)
PY
      then
        kill "$FAILED_WORKER_PID" 2>/dev/null || true
      fi
    fi
    rm -f "$WORKER_PID_FILE"
  fi
  echo "ERROR: Antigravity worker did not create its socket; see runtime/logs/antigravity_worker.log" >&2
  exit 1
fi

# Start PostgreSQL 18 + Odoo 19 containers
if [[ "$WORKER_ONLY" != true ]]; then
  docker compose up -d
  echo "Started Docker stack (db + odoo19)."
fi
if [[ "$WORKER_ONLY" == true ]]; then
  # Worker supervision must not depend on Compose or Odoo startup ordering.
  # The readiness loop above already received a successful worker /health response.
  echo "Antigravity worker ready (worker-only mode)."
else
  if ! "$PROJECT_ROOT/deployment/scripts/healthcheck.sh"; then
    echo "ERROR: startup health check failed; inspect worker and Odoo logs." >&2
    exit 1
  fi
fi
