#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$PROJECT_ROOT"

echo "=== Antigravity Worker ==="
WORKER_PID_FILE="$PROJECT_ROOT/deployment/state/antigravity_worker.pid"
if [[ -f "$WORKER_PID_FILE" ]] && kill -0 "$(cat "$WORKER_PID_FILE")" 2>/dev/null; then
  echo "RUNNING (PID $(cat "$WORKER_PID_FILE"))"
  python3 -c '
import socket, json, sys
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(3)
s.connect(sys.argv[1])
s.sendall(b"GET /health HTTP/1.0\r\nHost: localhost\r\n\r\n")
resp = b""
while chunk := s.recv(4096):
    resp += chunk
s.close()
print(resp.split(b"\r\n\r\n", 1)[1].decode())
' "$PROJECT_ROOT/runtime/sockets/antigravity.sock" 2>/dev/null || echo "Socket health check pending"
else
  echo "STOPPED"
fi

echo "=== Docker Services ==="
docker compose ps

echo "=== Cloudflare Tunnel ==="
TUNNEL_PID_FILE="$PROJECT_ROOT/deployment/state/cloudflared.pid"
TUNNEL_URL_FILE="$PROJECT_ROOT/deployment/state/tunnel_url.txt"
if [[ -f "$TUNNEL_PID_FILE" ]] && kill -0 "$(cat "$TUNNEL_PID_FILE")" 2>/dev/null; then
  echo "RUNNING (PID $(cat "$TUNNEL_PID_FILE"))"
  [[ -f "$TUNNEL_URL_FILE" ]] && echo "URL: $(cat "$TUNNEL_URL_FILE")"
else
  echo "STOPPED"
fi
