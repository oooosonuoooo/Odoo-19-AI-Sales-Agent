# Antigravity CLI Runtime Isolation & Boundary Audit (`AGY-001`)

**Owner:** `antigravity-01`  
**Status:** Historical isolated smoke evidence retained; current runtime disabled pending security and architecture fixes  
**Evidence snapshot:** 2026-12-10 11:28 IST; current offline source review at `docs/testing/evidence/t009-security-review-current-2026-12-10.txt` supersedes the older 23:33 snapshot. Runtime remains disabled pending network-boundary review and provider quota availability.  
**Developer Attribution:** Odoo AI Sales Agent — Developed by Tuhin Das

---

## 1. CLI Discovery & Entitlement / Terms Summary

- **Executable & Version:** `/home/sonu/.local/bin/agy`, version `1.5.27`.
- **Available Models (`agy models`):**
  - `gemini-4-hydrogen-low`
  - `gemini-4-hydrogen-medium`
  - `gemini-4-hydrogen-high`
  - `gemini-4-hydrogen-xhigh`
- **Quota Check (`agy usage`):**
  - Earlier observation on 2026-12-09: `Gemini Models Weekly Limit Remaining: 23%` and `Five Hour Limit Remaining: 96%`; this is a historical reading, not the current status.
  - Later agent-reported observation at `2026-12-09 22:14:59 IST`: weekly quota remaining `0%`, reset reported for `2026-12-13 17:28:29 IST`, and the provider returned `RESOURCE_EXHAUSTED` (HTTP 429). The reset is after the 11 December submission deadline. Runtime was confirmed disabled at approximately 23:01 IST. The project owner directed the team to stop further Antigravity calls.
  - **Cost & Quota Caveat:** Recorded additional spend is `₹0`; this does not establish that the account has a no-cost entitlement. Quota is **finite**, and the latest report shows `0%` until after the deadline. Do not make further live calls unless the owner authorizes an eligible account with available quota.
  - **Application Role Caveat:** Current source sends a privacy-masked natural-language request with opaque turn-local record aliases and receives a structured intent/tool/argument proposal. Odoo validates it and resolves aliases locally. Offline mocked tests cover this flow but do not prove live Antigravity interpretation, which remains unrun under the owner's hold.
- **Public Terms Boundary (`docs/research/antigravity-odoo.md`):**
  - Unmodified headless CLI invocation wrapped by a UI/tool is permitted.
  - Extracting OAuth tokens, proxying raw model credentials, sharing individual entitlements with external unverified users, or sending real customer/confidential business figures is prohibited.

---

## 2. Supported Headless Flags & Observed CLI Behavior

Tested flags on `agy 1.5.27`:
- `-p <prompt>` (`--print`), `--model <id>`, `--output-format json`, `--print-timeout <duration>`, `--disable-slash-commands`, `--sandbox`, `--json-schema`.
- **Important Compatibility Findings:**
  - Passing `--settings '{"mcpServers": {}}'` on the CLI returns `Error: --settings: unknown setting "mcpServers"`. Instead, MCP isolation is enforced cleanly by setting `HOME` inside the `bwrap` sandbox to `runtime/antigravity_home` containing `.gemini/settings.json` (`{"mcpServers": {}}`) and `.gemini/antigravity-cli/settings.json` (`{"permissions": {"allow": []}, "trustedWorkspaces": []}`).
  - Running `agy` against the developer's normal `$HOME` loads ~28,468 input tokens (global instructions/skills) and timed out at 45s (`DEADLINE_EXCEEDED`). Running `agy` inside `bwrap` with isolated `runtime/antigravity_home` reduced input tokens to **11,185** and completed in **17.68s** (`200 OK`).

---

## 3. Process, Filesystem, Credential & IPC Isolation (`runtime/antigravity_worker/`)

The Odoo backend has **zero direct shell execution** of `agy`. Current launchers use `env -i` with explicit worker/tunnel allowlists, and the runner fails closed if required Bubblewrap is unavailable. The runner also validates and binds the owner-authorized session D-Bus socket into the CLI child. The current independent read-only review passes the configured PID/IPC/UTS namespaces, D-Bus socket validation/read-only bind, and child-secret boundary. Security remains **FAIL** because there is no network namespace or egress allowlist; a synthetic Bubblewrap probe reached host loopback at `127.0.0.1:8069`. D-Bus/keyring connectivity and runtime namespace behavior were not exercised. Keep the worker and tunnel stopped.

1. **Out-of-Container Host Worker (`runtime/antigravity_worker/server.py`):**
   - The server is designed to listen on a local Unix domain socket (`runtime/sockets/antigravity.sock`). At the 23:08 IST check, the socket file existed but no process was listening; no matching host systemd service was active.
   - Requires HMAC-SHA256 (`X-Worker-Signature`) + timestamp replay window (`±60s`, `X-Worker-Timestamp`) with constant-time `hmac.compare_digest`.
   - Enforces max request body (`131,072` bytes), sliding-window rate limiting, bounded concurrency (`threading.Semaphore`), and prompt length cap (`12,000` chars).
2. **Bubblewrap Namespace Sandbox (`runtime/antigravity_worker/runner.py`):**
   - `shell=False` and `start_new_session=True` with process-group `SIGKILL` cleanup on timeout.
   - When Bubblewrap runs, `--clearenv` strips unrelated host variables from the CLI child and sets a narrow environment including `PATH`, `HOME`, `XDG_RUNTIME_DIR`, and `DBUS_SESSION_BUS_ADDRESS`. The worker retains its HMAC secret in the parent process; the reviewed bwrap/agy child environment does not receive it, and a separate PID namespace is configured.
   - `--ro-bind` only system OS trees (`/usr`, `/lib`, `/lib64`, `/bin`, `/sbin`, `/etc`), `--proc /proc`, `--dev /dev`, and `--tmpfs /tmp`. The current command includes `--unshare-pid`, `--unshare-ipc`, and `--unshare-uts`, but not `--unshare-net`; PID/IPC/UTS isolation is configured, while network isolation and egress filtering are not established.
   - Mounts `/home/sonu/.local/bin/agy` read-only at `/sandbox_bin/agy` and binds only `runtime/antigravity_home` at `/sandbox_home/runtime` (`--chdir /sandbox_home/runtime/sandbox_workspace`).
   - **Historical Probe:** `/home/sonu`, `~/.ssh`, `~/.config/google-chrome`, `~/.cloudflared`, and `.env` returned `No such file or directory` in the earlier sandbox check. This does not establish the D-Bus credential boundary below.
   - **Required Bubblewrap:** Current source rejects disabled, missing, or non-executable Bubblewrap and no longer falls through to direct `agy`. Offline checks passed for these cases. PID/IPC/UTS namespace flags and the child-secret boundary are now present; the remaining security failure is missing network isolation/egress filtering and synthetic-confirmed host-loopback reachability. D-Bus/keyring scope and live authentication remain unverified.
3. **Host Environment and D-Bus Credential Boundary (Unverified):**
   - `start.sh` and `tunnel-start.sh` now launch children through explicit environment allowlists. The worker allowlist includes the authorized session-bus address and `AGY_WORKER_SHARED_SECRET`; values must never be printed or copied into evidence.
   - A prior probe without `/run/user/1000/bus` failed with `Please sign in to view account usage`; the current source now validates and binds the bus socket. This wires the authorized bridge but does not prove that Secret Service/keyring access is restricted to the intended credential.
   - Independent review passes the D-Bus/PID/IPC/UTS static controls and child-secret boundary, but remains **FAIL** because no `--unshare-net` or egress allowlist is configured and a synthetic probe reached host loopback. Keep `AGY_RUNTIME_ENABLED=false`; do not start the worker or tunnel.
4. **Untrusted Output & Data Minimization:**
   - User input is wrapped in `<UNTRUSTED_USER_INPUT>` tags; RAG excerpts are wrapped in `<KNOWLEDGE_CONTEXT>`.
   - Output is parsed strictly as JSON and allowlist-validated against `ALLOWED_INTENTS` and `ALLOWED_TOOLS` (`runner.py:20-47,188-227`).
   - The current proposal prompt masks customer/product/order selectors as opaque aliases and masks likely sensitive spans. Quantities and period language remain available to the model; live ORM records and results stay in Odoo PostgreSQL. This masking is not proof of anonymization, and live provider behavior remains unverified.

---

## 4. Verification Evidence

- **Historical Worker Unit Tests (`pytest tests/test_antigravity_worker.py`):** **6/6 PASSED** at an earlier implementation snapshot (HMAC replay, routing, schema/tool allowlist, `bwrap` `--clearenv`, timeout/auth/quota/malformed JSON and socket rate-limit cases). They do not cover the current launcher environment leak or missing-Bubblewrap fail-open.
- **Historical Standalone Worker Smoke Test (`python3 scripts/test_worker_live.py`):** **PASSED (HTTP 200, 17,681 ms, 11,356 total tokens)** in an earlier quota window with `bwrap_enabled=true` and `gemini-4-hydrogen-low`. This was not an Odoo UI acceptance flow or current health check; later quota evidence reports `RESOURCE_EXHAUSTED` and no further inference is authorized.
- **Current Odoo TransactionCases:** 11 post-tests, 0 failures, 0 errors, exit 0, including update and cross-company cases: [`odoo-transactioncase-2026-12-09.txt`](../testing/evidence/odoo-transactioncase-2026-12-09.txt).
- **Current Host Unit Suites:** 55 passed, including worker and RAG unit tests; these are not live Antigravity tests: [`unit-suite-current-2026-12-09.txt`](../testing/evidence/unit-suite-current-2026-12-09.txt).
- **Current Runtime State (23:08 IST check):** Odoo/PostgreSQL healthy; worker socket has no listener; runtime gate is disabled; no `cloudflared` process is running; no worker systemd service was found. No live AI call was made for these checks.
