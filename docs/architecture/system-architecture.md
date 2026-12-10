# System Architecture

## Summary

The application is an Odoo add-on with a native OWL client. Odoo remains the policy enforcement point: it queries business records through the authenticated ORM environment and mediates writes through explicit confirmation. A separate host worker communicates with Odoo over a local Unix socket. Current offline source review: explicit launcher allowlists, required Bubblewrap with fail-closed behavior, `--clearenv`, `--unshare-pid`, `--unshare-ipc`, and `--unshare-uts` are present. The runner validates the authorized session-bus socket, mounts that socket read-only, and provides only PATH/HOME/XDG/DBUS values to the CLI child; the worker HMAC secret is not passed to that child. Independent source review passes these static controls. Security acceptance remains **FAIL** because no `--unshare-net` or egress allowlist is configured; a synthetic Bubblewrap probe confirmed access to host loopback, including Odoo at `127.0.0.1:8069`. D-Bus/keyring connectivity and runtime namespace behavior were not exercised. Keep the worker and tunnel stopped.

## Components

| Component | Location | Responsibility |
|---|---|---|
| OWL assistant | `addons/ai_sales_agent/static/src/` | Chat, conversation history, tables, citations, and preview/confirm controls. |
| JSON-RPC controller | `addons/ai_sales_agent/controllers/main.py` | Authenticated session, chat, confirmation, pagination, and health endpoints. |
| Chat service and intent router | `addons/ai_sales_agent/services/chat_service.py`, `intent_router.py` | Privacy-masked request construction, model-proposed structured route validation, session context, orchestration, deterministic response formatting. |
| Sales ORM tools | `addons/ai_sales_agent/services/sales_tools.py` | Bounded reads under the caller's Odoo environment. |
| Quotation action service | `addons/ai_sales_agent/services/action_service.py` | Preview creation, revalidation, confirmation, cancellation, and transactional writes. |
| Local knowledge engine | `addons/ai_sales_agent/services/rag_engine.py` | Ingest and rank bundled Markdown knowledge, return citations. |
| Odoo models and security | `addons/ai_sales_agent/models/`, `security/` | User/company-owned sessions, messages, action previews, audit records, groups, and record rules. |
| Odoo-side worker adapter | `services/antigravity_adapter.py` | HMAC-authenticated HTTP over a Unix socket. |
| Antigravity host worker | `runtime/antigravity_worker/` | Rate-limited path requiring executable `bwrap`; static PID/IPC/UTS isolation and authorized session-bus wiring are present. Network isolation is absent and runtime connectivity is unverified; keep it off. |
| PostgreSQL and Odoo | `compose.yaml` | Local database and application containers; ports are bound to loopback. |
| Cloudflare Tunnel | `deployment/` | Optional protected remote review path to local Odoo. |

## Trust boundaries

1. **Browser to Odoo:** authenticated Odoo JSON-RPC; every route uses `auth="user"`.
2. **Odoo to database:** Odoo ORM under the request user's environment. Business reads and writes must not use `sudo()` or direct SQL.
3. **Odoo to worker:** local Unix socket with HMAC request authentication and bounded payloads.
4. **Worker to Antigravity:** launchers use explicit child environment allowlists and require executable Bubblewrap. The worker validates and binds the owner-authorized session-bus socket into the CLI sandbox. Static review passes the configured PID/IPC/UTS namespaces, D-Bus socket validation/read-only bind, and child-secret boundary. Security review remains **FAIL** because no network namespace or egress allowlist is configured; a synthetic probe reached host loopback at `127.0.0.1:8069`. D-Bus/keyring connectivity was not exercised. Keep the runtime and tunnel stopped.
5. **Odoo to external reviewer:** Cloudflare Access email restriction precedes the local tunnel. Quick Tunnel URLs are temporary.

## Data flow

Current source sends a privacy-masked natural-language request to the provider with customer, product, quotation, and order selectors replaced by opaque turn-local aliases. Quantities and period language remain available to interpret. The provider proposes a structured intent, tool, and arguments; Odoo validates the allowlisted route, argument keys and types, bounds, and aliases, then resolves selectors locally. Create/update proposals must match locally extracted selectors and quantity and still pass the explicit confirmation flow. Invalid proposals fail closed. Offline tests use a mocked/capture adapter; they do not verify live Antigravity behavior. Static knowledge excerpts remain untrusted evidence, not authorization for business actions.

Compose defaults keep the Antigravity runtime disabled and the allowed user list empty. A test configuration was briefly reported enabled for one Odoo user, then reverted after the real model request returned 429 `RESOURCE_EXHAUSTED` at 0% weekly quota. The reported reset is 13 December 2026, after the submission deadline; account identity and terms remain unverified. Do not retry live calls until the owner verifies a permitted no-cost entitlement with available quota.

## Deployment status

The repository contains Docker Compose, worker scripts, and protected Quick Tunnel scripts. The deployment owner reported the Odoo 19 module installed at 22:35 IST and protected-tunnel checks at 22:28 IST on 9 December 2026. These do not establish completion of all ten chat scenarios or remote AI use. Reviewer identity and a stable domain are unavailable, so access remains restricted to the developer account while the tunnel is temporary.

### High-level system

![High-level system architecture](../assets/diagrams/high-level-system.svg)

### Component architecture

![Component architecture](../assets/diagrams/component-architecture.svg)

### AI request processing

![AI request processing flow](../assets/diagrams/ai-request-flow.svg)

Editable Graphviz source files are stored beside the SVG and PNG renders in `docs/assets/diagrams/`.

