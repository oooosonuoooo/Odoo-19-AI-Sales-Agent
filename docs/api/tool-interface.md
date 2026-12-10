# API and Tool Interface

## Controller endpoints

All custom routes use Odoo JSON-RPC, `auth="user"`, and POST. The controller checks the assistant group (or administrator) before delegating to the service.

| Route | Purpose |
|---|---|
| `/ai_sales_agent/session/create` | Create or return the current user's session. |
| `/ai_sales_agent/session/history` | Read permitted session history. |
| `/ai_sales_agent/chat` | Route one message and return a text/table/link/citation/preview response. |
| `/ai_sales_agent/action/confirm` | Confirm the exact stored preview using its action ID and token. |
| `/ai_sales_agent/action/cancel` | Cancel the stored preview. |
| `/ai_sales_agent/report/page` | Continue a bounded paginated report. |
| `/ai_sales_agent/health` | Report assistant and worker readiness without secret values. |

Access errors are translated to generic responses to avoid disclosing the existence of inaccessible records. The OWL client must treat an `{error: ...}` result as a failure, even when JSON-RPC itself completed successfully.

## Allowlisted business operations

The intent router maps recognized language to a fixed set of service operations. The current service includes operations for confirmed totals, confirmed-order lists, pending quotations, customer and product resolution, customer orders, top products, order details, quotation creation previews, quotation line update previews, and local knowledge retrieval.

Model output is not executed as code. The backend controls the selected tool and validates the operation. The accepted tool and argument contract is defined in `services/intent_router.py`, `services/chat_service.py`, `services/sales_tools.py`, and `services/action_service.py`.

## Request constraints

- Natural-language input is length-bounded and locally parsed.
- Report result pages are capped.
- Search candidate counts are bounded.
- Unknown intents or tools are rejected.
- The AI provider receives sanitized request metadata rather than live database rows.
- On worker authentication, quota, timeout, or availability failure, the user sees an error and business records remain unchanged.

## Confirmation payload

An action preview contains the immutable proposed payload and a rendered preview snapshot. Integrity hashes, an expiry, idempotency key, user, company, session, and target record fingerprints bind approval to one exact operation. The confirm endpoint rechecks the stored action and target state before writing through the ORM. Confirmation is not permission to convert the quotation into a confirmed Sales order.

## Status

These contracts are derived from current source. Endpoint installation, browser rendering, full confirmation replay testing, and all ten client scenarios remain subject to the current acceptance run. See [Test Status](../testing/test-status.md).

