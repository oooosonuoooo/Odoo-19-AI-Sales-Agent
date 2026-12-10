# Technical Design

## Add-on packaging

The custom module is `addons/ai_sales_agent`. Its manifest declares Odoo 19 module version `19.0.1.0.0`, LGPL-3, and dependencies on `sale_management` and `web`. It loads security groups and rules, model access definitions, a client action/menu, and OWL assets in `web.assets_backend`.

## Request lifecycle

1. The browser calls a JSON-RPC endpoint in `controllers/main.py`; routes require an authenticated user.
2. The controller checks membership in the dedicated assistant group (or system administrator) and builds a service with `request.env`.
3. `classify_request()` performs deterministic local classification. Entity text and arguments stay in Odoo.
4. `ChatService` asks the worker to confirm the locally expected intent/tool using only a sanitized request class. A mismatch or worker failure returns an explicit error.
5. For data requests, `SalesTools` uses Odoo ORM with bounded domains, pages, and the current user's company/timezone context.
6. For knowledge requests, `KnowledgeBase` searches the bundled Sales knowledge and returns source metadata.
7. For writes, `QuotationActions` resolves records and calculates a native Odoo preview, then waits for an explicit user decision.
8. The response is stored in a user-owned session and rendered as text, tables, citations, links, or a confirmation card.

## State and records

The add-on defines models for sessions, messages, pending actions, audit events, and the optional Sales delivery-priority field. Sessions, history, actions, and audit records are scoped by user and company through model security and record rules. Pending action data includes hashes for payload and preview integrity, an expiry, an idempotency key, and references to the target order/line when updating an existing quotation.

## Reporting contract

- Confirmed Sales orders use `sale.order.state == "sale"` and Odoo 19 `date_order` confirmation-date semantics.
- The order total uses `amount_total` and `currency_id`; different currencies remain separate.
- Date filters use the user's timezone and half-open UTC ranges.
- Pending quotations use `draft` and `sent` states.
- Product sales are grouped by variant and converted from line UoM to the variant's base UoM before ranking.
- The displayed confirmed order value is tax-included gross order value, not invoiced revenue or payments.

The field and query contract is documented with the pinned Odoo 19 source references in [Database and ORM](../data/database-and-orm.md).

## Antigravity integration

The Odoo service does not invoke a shell. It calls an HTTP endpoint over a Unix socket; the adapter signs the timestamp and JSON body using HMAC-SHA256. The host worker validates request size, timestamp, HMAC, rate and concurrency, invokes `agy` without `shell=True`, and kills the process group after timeout. The runner requires executable Bubblewrap, clears the CLI environment, uses a separate runtime home, and binds the owner-authorized session D-Bus socket. Static review passes the configured PID/IPC/UTS namespaces, D-Bus socket validation/read-only bind, and child-secret boundary. Security acceptance remains **FAIL** because there is no `--unshare-net` or egress allowlist; a synthetic probe reached host loopback at `127.0.0.1:8069`. D-Bus/keyring connectivity and runtime namespace behavior were not exercised. Keep the worker and tunnel off.

The actual runtime path must remain disabled by default until the account's permitted usage and the allowed user are confirmed. The model's output remains untrusted and cannot select arbitrary tools, methods, SQL, shell commands, or record IDs.

## Dependencies and cost

The application uses Odoo 19 Community, PostgreSQL 18, Python standard library components, Docker, Linux Bubblewrap, Antigravity CLI, and Cloudflare Tunnel. An existing CLI entitlement and free tunnel are used; no extra purchase is authorized. Quotas, free service conditions, and availability are finite and must be rechecked before final submission.

