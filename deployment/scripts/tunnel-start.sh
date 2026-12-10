#!/usr/bin/env bash
# Start a Cloudflare Tunnel exposing the local Odoo instance.
#
# Modes:
#   quick  (default) - `cloudflared tunnel --url ...` free Quick Tunnel.
#                      cloudflared >= 2025.x supports --allowed-mail on Quick
#                      Tunnels, which enforces a Cloudflare Access email OTP
#                      gate before traffic reaches Odoo. The URL changes on
#                      every restart and there is no uptime guarantee while
#                      this machine is offline.
#   named  - `cloudflared tunnel run <name>` using a named tunnel created via
#                      `cloudflared tunnel login` + `cloudflared tunnel create`.
#                      Set CLOUDFLARE_TUNNEL_NAME and CLOUDFLARE_TUNNEL_CONFIG
#                      (path to config.yml with ingress rules). Email
#                      restriction is enforced by a Cloudflare Access policy
#                      configured in the Zero Trust dashboard (free tier).
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$PROJECT_ROOT"

dotenv_value() {
  local wanted="$1" line value=""
  [[ -f "$PROJECT_ROOT/.env" ]] || return 0
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ "$line" == "$wanted="* ]] && value="${line#*=}"
  done < "$PROJECT_ROOT/.env"
  value="${value%$'\r'}"
  value="${value#"${value%%[![:space:]]*}"}"
  value="${value%"${value##*[![:space:]]}"}"
  printf '%s' "$value"
}

# Read only the non-secret tunnel settings. Never export the full .env to
# cloudflared; each child receives an explicit environment below.
ODOO_PORT="${ODOO_PORT:-$(dotenv_value ODOO_PORT)}"
CLOUDFLARE_LOCAL_URL="${CLOUDFLARE_LOCAL_URL:-$(dotenv_value CLOUDFLARE_LOCAL_URL)}"
CLOUDFLARE_TUNNEL_NAME="${CLOUDFLARE_TUNNEL_NAME:-$(dotenv_value CLOUDFLARE_TUNNEL_NAME)}"
CLOUDFLARE_TUNNEL_CONFIG="${CLOUDFLARE_TUNNEL_CONFIG:-$(dotenv_value CLOUDFLARE_TUNNEL_CONFIG)}"
CLOUDFLARE_ALLOWED_MAIL="${CLOUDFLARE_ALLOWED_MAIL:-$(dotenv_value CLOUDFLARE_ALLOWED_MAIL)}"

LOCAL_URL="${CLOUDFLARE_LOCAL_URL:-http://127.0.0.1:${ODOO_PORT:-8069}}"
TUNNEL_NAME="${CLOUDFLARE_TUNNEL_NAME:-}"
TUNNEL_CONFIG="${CLOUDFLARE_TUNNEL_CONFIG:-}"
CLOUDFLARED_BIN="$(command -v cloudflared)"
TUNNEL_HOME="$PROJECT_ROOT/runtime/cloudflared_home"
STARTUP_TIMEOUT="${CLOUDFLARE_STARTUP_TIMEOUT:-45}"
PID_FILE="$PROJECT_ROOT/deployment/state/cloudflared.pid"
LOG_FILE="$PROJECT_ROOT/deployment/logs/cloudflared.log"
URL_FILE="$PROJECT_ROOT/deployment/state/tunnel_url.txt"

mkdir -p "$PROJECT_ROOT/deployment/state" "$PROJECT_ROOT/deployment/logs" "$TUNNEL_HOME"
chmod 700 "$TUNNEL_HOME"
if [[ ! "$STARTUP_TIMEOUT" =~ ^[1-9][0-9]*$ ]]; then
  echo "ERROR: CLOUDFLARE_STARTUP_TIMEOUT must be a positive integer." >&2
  exit 2
fi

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
  nohup env -i PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" HOME="$TUNNEL_HOME" \
    "$CLOUDFLARED_BIN" tunnel --config "$TUNNEL_CONFIG" run "$TUNNEL_NAME" \
    --no-autoupdate > "$LOG_FILE" 2>&1 &
else
  # Quick tunnel mode: --allowed-mail enforces Cloudflare Access email OTP.
  ALLOWED_MAIL="${CLOUDFLARE_ALLOWED_MAIL:-tuhindas9073@gmail.com}"
  echo "Quick Tunnel email restriction: $ALLOWED_MAIL" >&2
  nohup env -i PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" HOME="$TUNNEL_HOME" \
    "$CLOUDFLARED_BIN" tunnel \
    --url "$LOCAL_URL" \
    --allowed-mail "$ALLOWED_MAIL" \
    --no-autoupdate \
    > "$LOG_FILE" 2>&1 &
fi
echo $! > "$PID_FILE"

# Quick tunnels print their trycloudflare.com URL on stderr in the log.
for _ in $(seq 1 "$STARTUP_TIMEOUT"); do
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

echo "ERROR: cloudflared did not confirm a tunnel within ${STARTUP_TIMEOUT}s; see $LOG_FILE" >&2
if [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
  kill "$(cat "$PID_FILE")" 2>/dev/null || true
fi
rm -f "$PID_FILE"
exit 1
