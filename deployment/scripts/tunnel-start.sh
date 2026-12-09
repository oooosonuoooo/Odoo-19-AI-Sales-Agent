#!/usr/bin/env bash
# Start a Cloudflare Tunnel exposing the local Odoo instance.
#
# Modes:
#   quick  (default) - `cloudflared tunnel --url ...` free Quick Tunnel.
#                      IMPORTANT: Quick Tunnels CANNOT enforce email/Access
#                      restrictions. Anyone with the URL reaches the Odoo
#                      login page. Protection relies on Odoo authentication.
#                      The URL changes on every restart.
#   named  - `cloudflared tunnel run <name>` using a named tunnel created via
#                      `cloudflared tunnel login` + `cloudflared tunnel create`.
#                      Set CLOUDFLARE_TUNNEL_NAME and CLOUDFLARE_TUNNEL_CONFIG
#                      (path to config.yml with ingress rules). Email
#                      restriction is enforced by a Cloudflare Access policy
#                      configured in the Zero Trust dashboard (free tier).
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$PROJECT_ROOT"

if [[ -f "$PROJECT_ROOT/.env" ]]; then
  set -a
  source "$PROJECT_ROOT/.env"
  set +a
fi

LOCAL_URL="${CLOUDFLARE_LOCAL_URL:-http://127.0.0.1:${ODOO_PORT:-8069}}"
TUNNEL_NAME="${CLOUDFLARE_TUNNEL_NAME:-}"
TUNNEL_CONFIG="${CLOUDFLARE_TUNNEL_CONFIG:-}"
PID_FILE="$PROJECT_ROOT/deployment/state/cloudflared.pid"
LOG_FILE="$PROJECT_ROOT/deployment/logs/cloudflared.log"
URL_FILE="$PROJECT_ROOT/deployment/state/tunnel_url.txt"

mkdir -p "$PROJECT_ROOT/deployment/state" "$PROJECT_ROOT/deployment/logs"

if [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
  echo "Cloudflare tunnel already running (PID $(cat "$PID_FILE"))."
  [[ -f "$URL_FILE" ]] && echo "URL: $(cat "$URL_FILE")"
  exit 0
fi

rm -f "$URL_FILE"
: > "$LOG_FILE"

if [[ -n "$TUNNEL_NAME" ]]; then
  # Named tunnel mode: credentials and Access policy live in Cloudflare.
  if [[ -z "$TUNNEL_CONFIG" ]]; then
    TUNNEL_CONFIG="$PROJECT_ROOT/deployment/cloudflare/config.yml"
  fi
  if [[ ! -f "$TUNNEL_CONFIG" ]]; then
    echo "ERROR: CLOUDFLARE_TUNNEL_CONFIG not found: $TUNNEL_CONFIG" >&2
    echo "See deployment/cloudflare/README.md for named-tunnel setup." >&2
    exit 1
  fi
  nohup cloudflared tunnel --config "$TUNNEL_CONFIG" run "$TUNNEL_NAME" \
    --no-autoupdate > "$LOG_FILE" 2>&1 &
else
  # Quick tunnel mode: no Access/email restriction is possible.
  echo "WARNING: Quick Tunnels cannot restrict by email. The public URL will" >&2
  echo "expose the Odoo login page to anyone who has the URL. For reviewer" >&2
  echo "email restriction, set up a named tunnel + Cloudflare Access policy" >&2
  echo "(see deployment/cloudflare/README.md)." >&2
  nohup cloudflared tunnel \
    --url "$LOCAL_URL" \
    --no-autoupdate \
    > "$LOG_FILE" 2>&1 &
fi
echo $! > "$PID_FILE"

# Quick tunnels print their trycloudflare.com URL on stderr in the log.
for _ in $(seq 1 45); do
  FOUND_URL="$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG_FILE" | head -n 1 || true)"
  if [[ -n "$FOUND_URL" ]]; then
    echo "$FOUND_URL" > "$URL_FILE"
    echo "Cloudflare Quick Tunnel running (PID $(cat "$PID_FILE"))"
    echo "Public URL: $FOUND_URL"
    exit 0
  fi
  # Named tunnel mode: consider it started once cloudflared reports connections.
  if [[ -n "$TUNNEL_NAME" ]] && grep -q "Registered tunnel connection" "$LOG_FILE" 2>/dev/null; then
    echo "Named tunnel '$TUNNEL_NAME' running (PID $(cat "$PID_FILE"))."
    echo "See $TUNNEL_CONFIG for the public hostname."
    exit 0
  fi
  sleep 1
done

echo "Started cloudflared (PID $(cat "$PID_FILE")), waiting for URL in $LOG_FILE"
