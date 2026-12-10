# Security Architecture

## Security objective

The assistant must not widen the signed-in user's authority. Odoo remains the source of identity, model access, field access, record rules, company context, and transactional writes. Current source uses a privacy-masked model-proposed route, then validates it locally before dispatch. Offline mocked tests cover this flow; live provider behavior remains unverified. The latest static worker review passes configured PID/IPC/UTS and child-secret controls, but network isolation and D-Bus/keyring behavior remain open; see the current assurance boundary below.

## Controls in the current source

- Authenticated JSON-RPC routes use `auth="user"`.
- A dedicated assistant group is checked separately from Sales permissions.
- Assistant sessions, history, pending actions, and audit records are user/company scoped.
- Business reads use Odoo ORM under the request's user environment.
- Input values, result counts, prompt length, worker concurrency, and timeouts are bounded.
- Odoo validates the model-proposed intent/tool pair, argument names and types, bounds, and aliases against local allowlists; it resolves aliases locally, and rejects invalid proposals.
- The worker socket uses HMAC-SHA256 and time/replay controls; a POSIX ACL grants Odoo access while limiting other local users.
- Current launchers use explicit child environment allowlists and the runner requires executable Bubblewrap without a direct-CLI fallback. The owner-authorized session-bus bridge is wired into the sandbox; this does not prove that Secret Service/keyring access is limited to the approved credential. Current offline source review: explicit launcher allowlists, required Bubblewrap with fail-closed behavior, `--clearenv`, `--unshare-pid`, `--unshare-ipc`, and `--unshare-uts` are present. The runner validates the authorized session-bus socket, mounts that socket read-only, and provides only PATH/HOME/XDG/DBUS values to the CLI child; the worker HMAC secret is not passed to that child. Independent source review passes these static controls. Security acceptance remains **FAIL** because no `--unshare-net` or egress allowlist is configured; a synthetic Bubblewrap probe confirmed access to host loopback, including Odoo at `127.0.0.1:8069`. D-Bus/keyring connectivity and runtime namespace behavior were not exercised. Keep the worker and tunnel stopped.
- Quotation previews bind user, company, session, expiry, payload hash, preview hash, idempotency key, and target record state. Confirmation must revalidate these values.
- User-facing output is sanitized and browser rendering uses text-safe handling.

## Data minimization

Customer, product, quotation, and order selectors are replaced with opaque turn-local aliases before the natural-language request is sent to the provider. Quantities and period language remain available; likely sensitive spans are masked. ORM results and full records stay in Odoo. Odoo resolves aliases locally and validates the provider's proposed route and arguments; masked prompts are not proof of anonymization. Writes still require local preview and explicit confirmation. Knowledge snippets are sent only for static help and do not authorize business actions.

## Runtime enablement gate

`AGY_RUNTIME_ENABLED` defaults to `0`, and `AGY_ALLOWED_USER_IDS` defaults to empty. A one-user test configuration was later reverted to disabled after a real request returned 429 `RESOURCE_EXHAUSTED` at 0% weekly quota. Account identity and terms remain unverified. Keep the runtime disabled until the owner confirms permitted no-cost use and available quota. Do not share OAuth state, extract tokens, bypass quotas, or enable a paid API fallback.

## Current assurance boundary

Recorded offline evidence now includes 13 intent-router tests, a current 62-test host/RAG run, 13 focused worker/launcher tests (8 overlap with the 62), and 11 Odoo 19 TransactionCases. Proposal-specific tests use local fixtures and a mocked/capture adapter. These results do not prove live Antigravity interpretation, all ten browser flows, or remote AI behavior. The current static worker review passes the D-Bus/PID/IPC/UTS and child-secret controls; network isolation remains a security failure. No worker, tunnel, or live inference was started. A clean source scan does not prove the running configuration is secure; do not claim final security acceptance.

