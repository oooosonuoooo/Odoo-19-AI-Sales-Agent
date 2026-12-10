# Functional Requirements

## User roles

- **Assistant user:** must already have the separate AI assistant group; this group must not silently grant Sales privileges.
- **Sales user:** uses the assistant under the user's existing Sales access rights and company context.
- **Administrator:** installs the module and configures runtime enablement, the worker endpoint, and protected access.

## Functional capabilities

| ID | Capability | Intended behavior | Current evidence state |
|---|---|---|---|
| FR-01 | Chat session | Create a user-owned, company-bound session and show its history. | Controller and session model exist; browser acceptance pending. |
| FR-02 | Sales total | Show confirmed tax-included order totals, date range, timezone, and separate currencies. | Direct ORM fixture comparison recorded; integrated chat acceptance pending. |
| FR-03 | Order list | List permitted confirmed orders by supported period with bounded pagination. | ORM service exists; app-level acceptance pending. |
| FR-04 | Pending quotations | List draft and sent orders, excluding confirmed and cancelled states. | ORM service exists; app-level acceptance pending. |
| FR-05 | Customer resolution | Resolve exact or bounded partial matches and ask when multiple candidates exist. | ORM service and local routing exist; full chat flow pending. |
| FR-06 | Product resolution | Resolve product templates or variants under the current user's visibility. | ORM service exists; app-level acceptance pending. |
| FR-07 | Top products | Rank variants by quantity after Odoo UoM conversion. | ORM verifier evidence recorded; app-level acceptance pending. |
| FR-08 | Sales knowledge | Retrieve local documentation and return traceable citations. | RAG unit evidence recorded; integrated model response pending. |
| FR-09 | Create quotation | Prepare customer, line, price, tax, currency, and total preview; write only after confirmation. | Action service and test source exist; add-on acceptance pending. |
| FR-10 | Update draft quotation | Resolve target and line behavior; preview, revalidate, then update only after confirmation. | Action service and tests exist; add-on acceptance pending. |
| FR-11 | Error behavior | Show bounded, non-disclosing errors; runtime failure must not modify business records. | Controller and fail-closed configuration exist; full application tests pending. |
| FR-12 | Health status | Report worker availability and configured enablement without exposing secrets. | Service method exists; browser acceptance pending. |

## Supported question shapes

The local router recognizes bounded request forms for yesterday's confirmed order value, current-month confirmed orders, pending quotations, customer orders, top products, quotation creation, draft quotation modification, quotation detail follow-up, and two functional knowledge questions. Unsupported requests should be rejected or clarified instead of being sent to arbitrary tools.

The routed request keeps entity names and values in Odoo. The Antigravity call receives a coarse intent and allowlisted tool label so it can confirm the request class. The backend still validates tool name, arguments, permissions, and write confirmation independently.

## Write workflow

1. Interpret and locally validate the request.
2. Resolve the customer, product, and target quotation through the current user's ORM environment.
3. Ask for clarification if the target or line behavior is ambiguous.
4. Compute a preview using Odoo pricing and tax behavior.
5. Store an immutable, hashed preview bound to user, company, session, and expiry.
6. On confirmation, verify the token, preview hash, record state, and current permission again.
7. Apply the ORM mutation transactionally and write an audit record.
8. Return the actual created or updated quotation reference.

No quotation is automatically confirmed into a final Sales order.

## User-visible scope limits

Do not claim that all ten acceptance scenarios have passed. At the latest recorded status snapshot, integrated add-on and browser acceptance were still pending. The [test status page](../testing/test-status.md) records observed results and gaps.

