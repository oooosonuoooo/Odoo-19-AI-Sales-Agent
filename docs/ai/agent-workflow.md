# AI Agent Workflow

## Separation of responsibilities

The model proposes a constrained operation, but it does not grant itself access to business data or permissions. Current source sends a privacy-masked natural-language request with record selectors replaced by opaque turn-local aliases, then receives a proposed intent, tool, and arguments. Odoo independently validates the proposal, resolves aliases locally, and executes only through the authenticated user's ORM environment. Offline mocked tests cover this proposal path; live Antigravity interpretation remains unverified.

## Request stages

1. Receive a bounded user message in the authenticated Odoo controller.
2. Check assistant group access and resolve the user-owned conversation session.
3. Build a privacy-masked natural-language prompt. Customer, product, quotation, and order selectors become opaque turn-local aliases; quantities and period language remain available, while likely sensitive spans are masked.
4. Ask the provider to propose a structured intent, tool, and arguments, or request clarification.
5. Validate the proposal locally: require an allowlisted intent/tool pair, permitted argument names and types, valid bounds and aliases, and locally matched selectors/quantity for quotation writes. Resolve aliases inside Odoo. Invalid proposals fail closed; writes still require explicit confirmation.
6. For live Sales data, query Odoo ORM and format facts deterministically.
7. For functional help, retrieve and cite static local knowledge, then synthesize a concise grounded answer.
8. For a requested change, resolve records and produce a preview; do not write until the user confirms.
9. On confirmation, revalidate ownership, company, expiry, token, hashes, current record state, and permissions before the ORM write.
10. Return the actual result and audit the operation.

## Antigravity runtime boundary

The Odoo process does not execute an arbitrary model-generated command. It sends an HMAC-signed JSON request through a Unix socket. Current launchers use explicit environment allowlists and the runner requires executable Bubblewrap with no direct-CLI fallback. The owner-authorized session-bus bridge is wired into the child sandbox, but keyring scope is unverified. Current offline source review: explicit launcher allowlists, required Bubblewrap with fail-closed behavior, `--clearenv`, `--unshare-pid`, `--unshare-ipc`, and `--unshare-uts` are present. The runner validates the authorized session-bus socket, mounts that socket read-only, and provides only PATH/HOME/XDG/DBUS values to the CLI child; the worker HMAC secret is not passed to that child. Independent source review passes these static controls. Security acceptance remains **FAIL** because no `--unshare-net` or egress allowlist is configured; a synthetic Bubblewrap probe confirmed access to host loopback, including Odoo at `127.0.0.1:8069`. D-Bus/keyring connectivity and runtime namespace behavior were not exercised. Keep the worker and tunnel stopped. Do not claim accepted isolation or retry live inference.

Compose defaults keep the runtime off. A one-user test configuration was later reverted to disabled after the real model request returned 429 `RESOURCE_EXHAUSTED` with 0% weekly quota remaining and a reported reset on 13 December 2026. The account identity and terms are unverified. Stop live calls until the owner verifies a permitted no-cost entitlement with quota available. There is no provider fallback and no simulated success response.

## Failure behavior

Worker offline, authentication failure, malformed JSON, unsupported intent, timeout, quota exhaustion, or a tool mismatch returns an explicit error. The write path remains unchanged. Business numbers are generated from Odoo ORM data, not model arithmetic.

