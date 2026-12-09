#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$PROJECT_ROOT"

SOCK="$PROJECT_ROOT/runtime/sockets/antigravity.sock"
if [[ ! -S "$SOCK" ]]; then
  echo "UNHEALTHY: Antigravity socket missing at $SOCK" >&2
  exit 1
fi

python3 -c '
import socket, json, sys
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(5)
s.connect(sys.argv[1])
s.sendall(b"GET /health HTTP/1.0\r\nHost: localhost\r\n\r\n")
resp = b""
while chunk := s.recv(4096):
    resp += chunk
s.close()
body = json.loads(resp.split(b"\r\n\r\n", 1)[1].decode())
assert body.get("ok") is True and body.get("agy_bin_exists") is True
print("Worker health OK:", body.get("default_model"), "bwrap=", body.get("bwrap_enabled"))
' "$SOCK"

ODOO_PORT="${ODOO_PORT:-8069}"
for _ in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:${ODOO_PORT}/web/health" >/dev/null 2>&1; then
    echo "Odoo 19 health OK at http://127.0.0.1:${ODOO_PORT}"
    exit 0
  fi
  sleep 2
done
echo "UNHEALTHY: Odoo 19 did not respond on http://127.0.0.1:${ODOO_PORT}/web/health" >&2
exit 1
