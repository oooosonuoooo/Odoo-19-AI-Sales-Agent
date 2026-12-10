# Installation and Configuration Guide

## Supported setup

The project targets Linux, Odoo 19 Community, PostgreSQL 18, Docker Compose, Git, and the isolated Antigravity worker. The shared project checkout is `/home/sonu/Projects/Odoo-19-AI-Sales-Agent`. Use only the project's fictional demonstration database; do not point this configuration at an unrelated Odoo database.

## Before installation

1. Confirm Docker and Compose are installed and the host has enough free memory for Odoo, PostgreSQL, and the runtime worker.
2. Confirm that ports 8069 and 5439 are available on loopback.
3. Read the repository `AGENTS.md`, `README.md`, and `SECURITY.md`.
4. Confirm Docker volumes and the selected database are project-specific.
5. Check current Antigravity account terms and remaining quota. Do not share OAuth state or use a paid API as a fallback.

## Initialize local configuration

Use `scripts/init_env.py` to create or verify the private `.env` file. Keep `.env` outside Git and do not display its values in logs, screenshots, or support messages. The project expects separate database, worker HMAC, and action-token secrets. Runtime is deliberately disabled unless explicitly configured, and the allowed Odoo user list is empty by default.

Do not copy the authenticated Antigravity profile into the runtime sandbox. The current runner uses a separate runtime home and an owner-authorized session-bus bridge, but the keyring boundary is unverified. Current offline source review: explicit launcher allowlists, required Bubblewrap with fail-closed behavior, `--clearenv`, `--unshare-pid`, `--unshare-ipc`, and `--unshare-uts` are present. The runner validates the authorized session-bus socket, mounts that socket read-only, and provides only PATH/HOME/XDG/DBUS values to the CLI child; the worker HMAC secret is not passed to that child. Independent source review passes these static controls. Security acceptance remains **FAIL** because no `--unshare-net` or egress allowlist is configured; a synthetic Bubblewrap probe confirmed access to host loopback, including Odoo at `127.0.0.1:8069`. D-Bus/keyring connectivity and runtime namespace behavior were not exercised. Keep the worker and tunnel stopped. See [the isolation audit](../research/antigravity-isolation-audit.md).

## Start the local stack

```bash
cd /home/sonu/Projects/Odoo-19-AI-Sales-Agent
./deployment/scripts/start.sh
./deployment/scripts/healthcheck.sh
```

The expected local entry point is `http://127.0.0.1:8069/web/login`. PostgreSQL is bound to `127.0.0.1:5439` and should not be exposed to the network. The app's add-on path is mounted read-only from `addons/`.

## Install the add-on

The app container must discover `ai_sales_agent` in `/mnt/extra-addons`. Install it only into the dedicated fictional demonstration database through an Odoo administrator account. The deployment owner recorded a successful install at 22:35 IST on 9 December 2026; recheck the current module registry and refresh backend assets before relying on the latest UI build.

## Seed fictional data

Use the documented seed workflow in `demo/README.md` and verify the fixture with `demo/verify_sales_tools.py`. The seed script is intended to be idempotent. Never load real customer data into the proof-of-concept database.

## Enable runtime access

The runner fails closed when required Bubblewrap is disabled or unavailable, but the current sandbox still fails independent isolation review. Do not enable it. A test configuration was reverted after the actual model call returned a quota error. Weekly quota is reported at 0%, with reset after the submission deadline; account identity and terms remain unverified. Do not enable or retry until the owner confirms a permitted no-cost entitlement with available quota and the security review passes. Never enable the runtime for all users or disable Bubblewrap restrictions.

## Stop and recover

Use `./deployment/scripts/status.sh`, `./deployment/scripts/stop.sh`, or `./deployment/scripts/restart.sh` as appropriate. See [Cloudflare deployment](../deployment/cloudflare-deployment.md) for the separate tunnel lifecycle and [Troubleshooting](../operations/troubleshooting.md) for diagnosis.

