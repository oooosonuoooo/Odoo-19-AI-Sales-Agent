# Developer Manual

## Repository layout

| Path | Role |
|---|---|
| `addons/ai_sales_agent/` | Odoo custom module: models, controllers, services, security, views, OWL assets, and knowledge corpus. |
| `runtime/antigravity_worker/` | Isolated host-side worker and Bubblewrap process launcher. |
| `runtime/configuration/` | Worker runtime settings and isolated home files; do not commit local auth state. |
| `deployment/scripts/` | Local stack and Cloudflare Tunnel lifecycle scripts. |
| `deployment/cloudflare/` | Example tunnel configuration and operating notes. |
| `demo/` | Fictional seed data, expected metrics, and read-only verifiers. |
| `tests/` | Host-side unit and security checks. |
| `docs/` | Product, research, security, and test documentation. |

## Module responsibilities

- `controllers/main.py` exposes authenticated JSON-RPC methods.
- `services/intent_router.py` is the deterministic allowlisted intent classifier; entity text stays local.
- `services/chat_service.py` owns conversation orchestration and response formatting.
- `services/sales_tools.py` implements bounded, permission-respecting ORM reads and date semantics.
- `services/action_service.py` prepares immutable quotation previews, validates confirmation, and writes via ORM.
- `services/rag_engine.py` builds a lightweight local retrieval index over the bundled knowledge corpus.
- `services/antigravity_adapter.py` signs requests to the host worker over a Unix socket.
- `models/` stores user/company-scoped session state, messages, actions, audits, and the optional `x_delivery_priority` field.
- `security/` defines the assistant group, record rules, and model access.
- `static/src/` contains the OWL JavaScript, templates, and SCSS.

## Local development sequence

1. Read `AGENTS.md` and confirm ownership in the project coordination directory.
2. Keep the existing in-progress changes from other agents intact; the current branch may be dirty.
3. Run targeted host unit tests for the files you changed. Full integrated testing must use the project database and be serialized with Odoo test owners.
4. Use only synthetic fixture data.
5. Do not commit `.env`, runtime credentials, temporary logs, Odoo filestore contents, or tunnel tokens.
6. Record actual commands, results, timestamps, and blockers in the canonical test and coordination ledgers.

## Security invariants

- No `sudo()` or raw SQL for AI-requested business reads/writes.
- User permissions and company context are rechecked at action confirmation.
- The model receives no unrestricted tool executor or database credentials.
- Worker requests are signed and bounded; sandbox subprocesses use argument arrays and a timeout.
- Do not expose the local Chrome profile or its credentials to the runtime.
- Keep the runtime disabled until entitlement and allowlist settings are explicitly verified.

## Source walkthrough and interview questions

The [technical defence guide](../developer_manual/technical-defence.md) contains the detailed file-by-file walkthrough, implementation trade-offs, reproduction steps, and interview questions. It must be reviewed again after the final code and test handoff.

