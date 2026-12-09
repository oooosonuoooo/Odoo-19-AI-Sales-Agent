# Cloudflare Tunnel Deployment

**Project**: Odoo 19 AI Sales Agent — Tuhin Das
**Cost**: ₹0 (Cloudflare free tier only; no domain purchase, no paid plan)

## Architecture

```
Reviewer browser ──HTTPS──> Cloudflare edge ──> cloudflared tunnel ──> 127.0.0.1:8069 (Odoo)
                                                                        │
                                              ┌─────────────────────────┘
                                              v
                              Antigravity worker (Unix socket, bwrap sandbox)
                                              │
                                              v
                                        Google AI service (via agy CLI)
```

PostgreSQL (127.0.0.1:5439) and the Antigravity worker socket are **never**
exposed — they bind to localhost inside the Docker/host network only.

## Mode A — Quick Tunnel (default, zero setup)

```bash
deployment/scripts/tunnel-start.sh
```

- Prints a random `https://<random>.trycloudflare.com` URL.
- The URL **changes every restart** and has no uptime guarantee while the
  machine is off.
- **Email restriction (cloudflared ≥ 2025.x)**: `tunnel-start.sh` passes
  `--allowed-mail "$CLOUDFLARE_ALLOWED_MAIL"` (default
  `tuhindas9073@gmail.com`). Cloudflare Access then requires a one-time email
  OTP for that address before any traffic reaches Odoo. Verify in the tunnel
  log: `Allowed recipients: N address`.
- To allow additional reviewers, set `CLOUDFLARE_ALLOWED_MAIL` to a
  comma-separated list before starting the tunnel.
- Do **not** share the URL publicly; share only with the authorised reviewer.

Stop with `deployment/scripts/tunnel-stop.sh`; the current URL is stored in
`deployment/state/tunnel_url.txt`.

## Mode B — Named Tunnel + Cloudflare Access (recommended for review)

Requires a one-time interactive `cloudflared login` (browser) by the project
owner — agents cannot complete this step.

```bash
cloudflared tunnel login                          # authorises your zone/account
cloudflared tunnel create odoo-ai-sales-agent      # creates tunnel + credentials JSON
cloudflared tunnel route dns odoo-ai-sales-agent ai-sales.<your-domain>
```

Then copy `config.example.yml` to `config.yml`, set `tunnel:` UUID and
credentials-file path, and start:

```bash
export CLOUDFLARE_TUNNEL_NAME=odoo-ai-sales-agent
export CLOUDFLARE_TUNNEL_CONFIG=$PWD/deployment/cloudflare/config.yml
deployment/scripts/tunnel-start.sh
```

In the Cloudflare Zero Trust dashboard (free tier):

1. **Access → Applications → Add** → self-hosted app for the hostname.
2. Policy: Allow → Emails → `tuhindas9073@gmail.com` (add reviewer email when supplied).
3. Session duration: e.g. 24h.

This gives the required email-restricted HTTPS endpoint without any cost.

## Verification checklist

- [ ] `deployment/scripts/healthcheck.sh` passes locally (worker + Odoo).
- [ ] Local: `curl -fsS http://127.0.0.1:8069/web/health` → `{"status": "pass"}`.
- [ ] Remote: open tunnel URL in Chrome → Odoo login page loads over HTTPS.
- [ ] Login works; AI Sales Assistant menu is reachable.
- [ ] PostgreSQL port 5439 is **not** reachable through the tunnel (only 8069 is proxied).
- [ ] No tunnel credential files (`cert.pem`, `*.json` tunnel credentials) are committed to git.

## Security notes

- `cloudflared` runs as the local user; it only proxies HTTP to 127.0.0.1:8069.
- Odoo must keep `proxy_mode = True` in `odoo.conf` when behind the tunnel so
  redirects/sessions use the public HTTPS host correctly.
- Quick Tunnel URLs are unguessable and now gated by Cloudflare Access email
  OTP (`--allowed-mail`); still treat them as secrets during the review window
  and re-verify the `Allowed recipients` line in `deployment/logs/cloudflared.log`
  after every restart.
