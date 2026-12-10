# Cloudflare Tunnel Deployment

## Design

Odoo and PostgreSQL run locally in Docker. The public database port is not opened. Cloudflare Tunnel provides an outbound HTTPS path to the loopback-bound Odoo web service, and a Cloudflare email gate restricts access before requests reach the application.

## Current status

The project includes lifecycle scripts in `deployment/scripts/` and operating notes in `deployment/cloudflare/README.md`. The deployment owner reported a live Quick Tunnel guarded by `--allowed-mail` for the developer account on 9 December 2026. The reviewer identity has not been supplied. The current hostname is temporary and may change when the tunnel restarts; do not copy an old URL from notes.

Remote Odoo, chat, and quotation workflows still require final acceptance checks. A local container health check alone does not prove that Access, application login, or the assistant works remotely.

## Start and stop

```bash
./deployment/scripts/tunnel-start.sh
./deployment/scripts/tunnel-stop.sh
./deployment/scripts/status.sh
./deployment/scripts/healthcheck.sh
```

Read the script and Cloudflare README before use. The Quick Tunnel must keep the email gate enabled. Add a reviewer only after the owner supplies and authorizes the exact identity. Do not expose PostgreSQL, Odoo database-management endpoints, worker sockets, or the host Antigravity process.

## Limitations

- A Quick Tunnel URL is not stable and has no uptime guarantee.
- The locally hosted service is unavailable when the workstation or network is off.
- The remote review gate currently allows only the developer's account.
- A free tunnel does not make the application or AI quota unlimited.
- No paid domain, VPS, or hosting service has been authorized.

## Recovery

Check `deployment/scripts/status.sh`, the Odoo and PostgreSQL container health, then the tunnel process and current URL file. Avoid printing `.env`, HMAC values, action secrets, Cloudflare credentials, or browser session data. Restart only this project's named services.

