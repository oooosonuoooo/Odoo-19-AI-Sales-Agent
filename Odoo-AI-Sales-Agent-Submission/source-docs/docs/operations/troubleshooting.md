# Troubleshooting

## Odoo login is unavailable

Run `./deployment/scripts/status.sh` and `./deployment/scripts/healthcheck.sh`. Confirm the project PostgreSQL and Odoo containers are healthy and use `http://127.0.0.1:8069/web/login`. Check the Odoo logs for this project only. Do not restart unrelated containers.

## Assistant menu is missing

Confirm the `ai_sales_agent` module is installed in the intended demo database, the authenticated user has the separate assistant group, and the user's Sales access is configured independently. Refresh backend assets after a module update. Do not grant administrator access as a workaround.

## Assistant reports that runtime is disabled

This is the expected fail-closed state when `AGY_RUNTIME_ENABLED` is off or the user is not explicitly allowed. Verify the account use and authorized user before changing configuration. Never print the HMAC or action token secret values.

## Antigravity worker is offline

Check project worker status and Unix socket ownership/mode/ACL. Confirm Odoo can access the project socket and that the worker is still running. Check worker logs for error codes, timeout, quota, or authentication failure. Do not run the CLI against the developer's normal home as a shortcut.

## Quotation preview cannot be confirmed

The token may be expired, already used, bound to another user/company/session, or the quotation may have changed. Cancel the old preview and request a new one. A stale-preview rejection protects the transaction and should not be bypassed.

## Tunnel URL fails or redirects

Quick Tunnel hostnames change. Check the current status and URL using the deployment scripts. A redirect to Cloudflare Access is expected for unauthenticated users. Access should remain limited to the currently authorized developer until reviewer identity is approved.

## Report appears incomplete

Check the date range, user timezone, company, currency, order state, and page offset shown in the response. Use the next-page action when available. Do not add different currencies together or interpret confirmed order value as invoiced revenue.

