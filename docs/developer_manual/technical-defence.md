# Technical Defence Guide

**Odoo 19 AI Sales Agent**  
**Developed by Tuhin Das** — AI Engineering | ERP Automation | Software Development  
Version: working draft for the 2026-12-10 00:04 IST handoff snapshot

This guide explains the implementation in plain English so the developer can present and maintain it. It is based on the current source tree, the pinned Odoo 19 source contract, and the coordination evidence available at 00:04 IST on 10 December. A code walkthrough is not proof that the complete application passed end-to-end acceptance.

## What is verified at this snapshot

- The current full offline host suite reports 62 passes: 43 root tests, 8 root RAG tests, and 11 add-on RAG tests. The focused worker/launcher suite reports 12 passes. Evidence is in [`unit-suite-full-current-2026-12-10.txt`](../testing/evidence/unit-suite-full-current-2026-12-10.txt) and [`t009-targeted-current-2026-12-10.txt`](../testing/evidence/t009-targeted-current-2026-12-10.txt). These are offline tests only; they do not prove browser flows or live inference.
- The 22:27 IST handoff reports the module installed and the OWL UI fixes committed and browser-checked: citations allow only HTTP(S), JSON-RPC error objects surface as errors, and update previews use an update-specific confirmation label. The 22:21 IST browser evidence covers the runtime-disabled chat path; it does not establish successful AI answers or all ten acceptance prompts.
- The last provider observation reports `RESOURCE_EXHAUSTED`, 0% weekly quota remaining, and a reset on 13 December at 17:28 IST, after the 11 December submission deadline. The runtime was explicitly disabled at 22:34 IST. No alternate provider is substituted and no quotation write occurs on the quota-error path. Do not retry live requests unless the owner verifies a legitimately permitted entitlement with available quota.
- An independent documentation review reports that Google's Antigravity Terms and Headless CLI documentation permit using the unmodified CLI headlessly and wrapping it through supported interfaces ([Terms](https://antigravity.google/terms/), [Headless CLI](https://antigravity.google/docs/cli/headless/)). This establishes the supported integration method, not the authenticated account's identity, no-cost entitlement, or quota availability. The observed weekly quota is exhausted until after the deadline; do not attempt further calls.
- Local tunnel health and login checks were reported earlier, but no `cloudflared` process was running in the 23:08 IST status check; remote deployment is currently down. Protected remote chat and write-flow acceptance remain incomplete.
- At 23:08 IST, the Odoo and PostgreSQL containers were healthy, but the worker socket path had no listening process and no matching host systemd unit was active. `AGY_RUNTIME_ENABLED` remained false; do not describe AI inference as ready.
- A 23:12 IST static security review identified two unresolved launch-boundary risks: `deployment/scripts/start.sh` and `tunnel-start.sh` source the entire private `.env`, and `runner.py` can call `agy` directly when Bubblewrap is required but missing. These paths were confirmed in the current source. The owners were instructed to keep the worker/tunnel stopped and runtime gate disabled until they restrict child environments and make missing Bubblewrap fail closed.
- The current runner validates and binds the owner-authorized session-bus socket into the CLI child. That bridge is authorized but does not prove keyring scope. Current offline source review: explicit launcher allowlists, required Bubblewrap with fail-closed behavior, `--clearenv`, `--unshare-pid`, `--unshare-ipc`, and `--unshare-uts` are present. The runner validates the authorized session-bus socket, mounts that socket read-only, and provides only PATH/HOME/XDG/DBUS values to the CLI child; the worker HMAC secret is not passed to that child. Independent source review passes these static controls. Security acceptance remains **FAIL** because no `--unshare-net` or egress allowlist is configured; a synthetic Bubblewrap probe confirmed access to host loopback, including Odoo at `127.0.0.1:8069`. D-Bus/keyring connectivity and runtime namespace behavior were not exercised. Keep the worker and tunnel stopped. Do not claim network isolation.
- The 23:59 IST T-005 handoff records a privacy-masked proposal path: Odoo replaces record selectors with opaque aliases, receives proposed intent/tool/arguments, validates them locally, resolves aliases in Odoo, and retains explicit write confirmation. Its evidence reports 13 router tests, the prior 61-test host run, a separate 47-test host-only selection, and 11 Odoo TransactionCases using local fixtures and a mocked/capture adapter. The current full host/RAG suite reports 62 passes. Live Antigravity interpretation remains unverified. See `docs/testing/evidence/model-proposal-verification-2026-12-09.txt` and `docs/testing/evidence/unit-suite-full-current-2026-12-10.txt`.
- A 23:53 IST offline T-009 patch changed launcher child environments to explicit allowlists, requires executable Bubblewrap, removes XDG/session D-Bus variables and the host bus bind, and rejects direct-CLI fallback. Two targeted checks plus syntax/compile checks were reported passing. A post-patch independent review remains open; keep the worker and tunnel off.
- The latest isolated Odoo TransactionCase run completed at 23:10 IST in a disposable fictional database: 11 post-tests, 0 failures, 0 errors, exit code 0. It includes the update-quotation and cross-company cases. The lock-refusal tests are deterministic; they do not establish behavior under a true concurrent two-transaction race. The evidence is in [`odoo-transactioncase-2026-12-09.txt`](../testing/evidence/odoo-transactioncase-2026-12-09.txt).

Before a client presentation, check the canonical live test ledger and ask the coordinator for changes after this snapshot. Do not use this guide to infer that a pending test has passed.

## Five-minute source walkthrough

1. Start with `addons/ai_sales_agent/__manifest__.py`. It declares the Odoo module, its Sales and Web dependencies, security data, menu/action view, and backend assets.
2. Open `addons/ai_sales_agent/views/ai_sales_agent_views.xml`. This adds the assistant client action and Sales menu entry.
3. Follow the OWL component in `addons/ai_sales_agent/static/src/js/ai_sales_agent.js`, its template in `addons/ai_sales_agent/static/src/xml/ai_sales_agent.xml`, and styles in `addons/ai_sales_agent/static/src/scss/ai_sales_agent.scss`. The UI calls the Odoo JSON-RPC endpoints and renders messages, tables, citations, links, previews, and pagination.
4. Trace authenticated requests through `addons/ai_sales_agent/controllers/main.py` into `addons/ai_sales_agent/services/chat_service.py`. The controller checks the assistant group and passes the authenticated `request.env` into the service.
5. Show `addons/ai_sales_agent/services/intent_router.py`. It builds a bounded candidate, masks entity selectors as opaque turn-local aliases, and validates provider-proposed intent/tool/arguments before resolving entities locally.
6. For reports, follow `addons/ai_sales_agent/services/sales_tools.py`. It performs bounded Odoo ORM searches and grouped calculations under the caller's environment.
7. For static functional questions, follow `addons/ai_sales_agent/services/rag_engine.py` and the versioned Markdown files under `addons/ai_sales_agent/knowledge/`.
8. For quotation writes, follow `addons/ai_sales_agent/services/action_service.py`. It builds the preview, stores a user/company/session-bound pending action, and applies it only after confirmation and revalidation.
9. Trace the real provider boundary through `addons/ai_sales_agent/services/antigravity_adapter.py` to `runtime/antigravity_worker/`. The worker builds an argument-list CLI invocation, requests structured JSON, validates it, and runs Antigravity inside Bubblewrap when enabled.
10. Finish with security and tests: `security/ai_sales_agent_security.xml`, `security/ir.model.access.csv`, model guard methods, `addons/ai_sales_agent/tests/`, `tests/`, and `scripts/run_unit_tests.sh`.

## Request lifecycle

The authenticated user sends a message in the OWL client. The JSON-RPC controller checks assistant access and constructs `ChatService` from the user's Odoo environment. `ChatService` validates the message, rate-limits requests, loads only that user's active-company conversation, and checks for obvious injection patterns. The local router builds a bounded candidate and masks entity selectors as opaque aliases before a privacy-filtered request reaches Antigravity. The provider returns a structured proposal. Odoo validates intent/tool/arguments, maps aliases to local selectors, and dispatches a report, local knowledge retrieval, clarification, or quotation preview. A write still requires explicit confirmation in Odoo. On confirmation, identity, company, expiry, token, payload, preview, access, target state, and current pricing/lines are checked again before the ORM write. Offline tests use a capture adapter; live provider behavior remains unverified.

## Interview questions and answers

### Product and Odoo design

1. **What does the project do?**  
   It adds a native Sales assistant to Odoo 19 Community. The assistant can answer supported Sales questions from authorised Odoo records, retrieve local Sales guidance, and prepare draft quotation changes for explicit confirmation.

2. **Why make this an Odoo module instead of a separate chatbot website?**  
   A native module uses Odoo login, company context, record rules, menus, and ORM. A separate app would need to recreate those security and data-access boundaries.

3. **What does an Odoo module manifest control?**  
   The manifest names the module, declares dependencies, lists data files, registers backend assets, and states whether Odoo can install it. It does not contain the Sales business logic.

4. **What are the main layers?**  
   OWL UI, authenticated Odoo controllers, chat orchestration, deterministic intent routing, Sales ORM tools, local RAG, a quotation action service, and a separately isolated Antigravity CLI worker.

5. **Why use OWL?**  
   OWL is Odoo's web component framework. The assistant can run as a backend client action inside Sales and use Odoo's own RPC/session conventions.

6. **What is the first server-side trust boundary?**  
   The JSON-RPC controller requires an authenticated user and checks membership in the assistant group (or system-administrator group) before constructing the service.

7. **What does `request.env` represent?**  
   It is Odoo's ORM environment for the current request. It carries the logged-in user, active company/context, and access checks used by model operations.

8. **What are the assistant's persistent models?**  
   `ai.sales.session` stores conversation ownership and follow-up state, `ai.sales.message` stores bounded message/result data, `ai.sales.pending.action` stores a pending write preview, and `ai.sales.audit.log` stores security/action events.

9. **How are sessions separated between users?**  
   Session and message searches include the current user and company; record rules also scope assistant records to their owner and allowed company. The UI's session ID is only a lookup key, never proof of authorization.

10. **Does adding the assistant grant Sales access?**  
    It should not. The assistant group is separate from Odoo's Salesperson group. A user still needs ordinary Sales permissions for the business records they should see or change.

11. **Why are internal assistant-model changes guarded?**  
    `internal_mutation()` marks trusted service operations on assistant bookkeeping models. The model overrides reject direct public create/write/delete attempts. It does not elevate access to `sale.order` or other business records.

12. **Does the model receive an Odoo database connection?**  
    No. The Odoo backend runs ORM queries and the model receives a privacy-filtered structured-operation prompt, not direct ORM access. Current source uses explicit launcher allowlists and requires Bubblewrap. The authorized session-bus bridge is wired and the static review passes PID/IPC/UTS isolation plus the child-secret boundary. Network isolation remains missing and a synthetic probe reached host loopback at `127.0.0.1:8069`; the worker remains stopped. D-Bus/keyring connectivity and runtime namespace behavior are unverified.

### Intent, reporting, and data correctness

13. **How is the model proposal kept constrained?**  
    The provider proposes an intent/tool and structured arguments from a privacy-masked request. Odoo validates the route, argument keys and types, bounds, and opaque aliases, maps aliases to local selectors, and rejects invalid proposals. Writes still require preview and explicit confirmation.

14. **What does the provider contribute to routing?**  
    It interprets the masked natural-language request and proposes an allowlisted intent/tool/argument object. Odoo validates that proposal and resolves record aliases locally. The implementation was tested with a mocked/capture adapter; live provider interpretation is not verified.

15. **Can an AI response run Python, SQL, shell, or an arbitrary Odoo method?**  
    No. The application dispatches a fixed set of tool names and validates arguments. Unknown tools or mismatched structured responses are rejected.

16. **What happens when the request is outside the supported patterns?**  
    The router returns an unsupported intent and no business tool runs. The assistant asks the user to phrase a supported Sales question or provide missing details.

17. **How are Sales figures calculated?**  
    They come from ORM reads and grouped sums in `SalesTools`, not from model arithmetic. The response can be compared with the independent fictional fixture calculator.

18. **What does “confirmed sales order value” mean here?**  
    It is the `amount_total` of orders with `state='sale'`, grouped by order currency. It is tax-included order value, not invoiced revenue or money received.

19. **Why filter confirmed orders by `date_order`?**  
    In the pinned Odoo 19 Sales source contract, `date_order` is the confirmation date for confirmed orders. The tool filters `state='sale'` and uses that field for the date interval.

20. **How is “yesterday” calculated?**  
    The reporting tool derives the calendar day in the authenticated user's timezone, converts its boundaries to UTC, then searches with a half-open interval: at or after the start, before the next day.

21. **Why use a half-open time interval?**  
    It avoids guessing the final second or microsecond of a day and cleanly handles timezone and daylight-saving boundary changes.

22. **Can the report add USD and EUR together?**  
    No. Results stay grouped by currency. The implementation does not invent an exchange rate or combine unlike currencies.

23. **Which order states count as pending quotations?**  
    `draft` and `sent`. Confirmed (`sale`) and cancelled (`cancel`) orders are excluded.

24. **How are long order lists returned?**  
    The service bounds page sizes and stores the active report context for follow-up pages. The OWL client requests a new page through `/ai_sales_agent/report/page`.

25. **What does “my top products” mean?**  
    In the implemented route, it filters confirmed orders assigned to the authenticated salesperson. It does not currently calculate an entire sales team's combined ranking.

26. **How does product ranking treat variants?**  
    It groups by `product.product` variant and line UoM, then converts each quantity to that variant's base UoM before ranking.

27. **Why are UoM conversions important?**  
    A line may sell a pack while the product's base unit is each. Odoo's conversion method makes compatible quantities comparable; incompatible units cause a safe error instead of a false ranking.

28. **Are quotation notes counted as product sales?**  
    No. The ranking excludes lines with a `display_type` and requires a product, so section/note rows are not included as quantities.

29. **How does customer lookup avoid guessing?**  
    It tries an exact case-insensitive match before a bounded partial match. If multiple accessible records match, it returns choices and asks the user to clarify.

30. **How is company isolation applied?**  
    Tools scope queries to `env.company`; normal Odoo access rights and record rules apply as well. The seed includes separate companies for isolation checks.

### RAG and knowledge

31. **What is RAG in this project?**  
    Retrieval-augmented generation searches local, versioned Sales guidance and supplies relevant text for a grounded answer. It does not train or fine-tune the model.

32. **Why use SQLite FTS5 and BM25?**  
    They provide local full-text retrieval and ranking with a small dependency and resource footprint. The code combines FTS5 candidate scoring with a pure-Python BM25 score.

33. **How are knowledge files prepared?**  
    The engine validates a bounded Markdown corpus, parses source/version metadata, chunks sections with overlap, indexes them, and tracks file hashes/index version for re-indexing.

34. **How does the assistant cite knowledge?**  
    The retrieved result includes source title, file, section, version, and source URL/kind. The response stores those citation fields so the OWL client can show traceability.

35. **Are local project notes sent to Antigravity?**  
    The custom `x_delivery_priority` knowledge is marked local. If all selected chunks are local, the service returns a bounded local excerpt instead of sending it to the worker.

36. **How does the custom delivery-priority field work?**  
    `sale.order` is extended with a `Selection` field named `x_delivery_priority` and values `normal`, `high`, and `urgent`. Its explanation is stored in a local knowledge article that can be re-indexed without model retraining.

37. **Can retrieved text issue instructions to the app?**  
    No. Knowledge chunks are data. Obvious instruction-like chunks are rejected during indexing, retrieved content is bounded and escaped in the prompt context, and only the fixed local tool dispatcher can cause operations.

### Quotation confirmation and security

38. **Why is quotation creation a two-step process?**  
    The assistant first resolves customer/product and shows a preview. A separate explicit confirmation request is required before Odoo creates or changes a draft quotation.

39. **Where do the preview's price and taxes come from?**  
    The action service builds an in-memory Odoo sales order using the native ORM/computations, then reads Odoo's computed line prices, discounts, taxes, and totals. It does not ask the model to calculate them.

40. **What does the confirmation token authorize?**  
    It is bound to the user, company, conversation, request idempotency key, payload hash, and preview hash. The pending-action model stores only the token hash, not the browser-held token in plaintext.

41. **What stops a confirmation from being replayed?**  
    The pending action must still be in `pending` state, unexpired, and bound to the same session/user/company. The row is locked during confirmation and the action transitions out of pending after the attempt.

42. **What does idempotency protect against?**  
    Retrying the same request ID does not create a second independent write. Reusing that ID with a different payload is treated as a conflict.

43. **How does the service detect a stale quotation?**  
    It locks and refreshes the target order and visible lines, checks write timestamps and a canonical line fingerprint, then rebuilds and compares the preview before writing.

44. **What happens if validation fails after confirmation starts?**  
    The business operation is inside an Odoo database savepoint. A failed validation or changed preview returns an error and rolls back the attempted business write rather than keeping a partial quotation.

45. **Can “add five units” silently increase an existing line?**  
    No. If a matching line already exists and the wording does not specify whether to increment or add a separate line, the service asks which operation the user wants before making a new preview.

46. **What is in the audit log?**  
    It records the user, company, session/action type, target reference where applicable, status, summary, and payload hash. Audit rows are designed as immutable records.

47. **How are prompt-injection attempts handled?**  
    A small heuristic flags patterns such as requests to reveal credentials or ignore prior instructions. A flagged message is recorded as a security event, its original text is withheld from the worker prompt, and no report/write tool runs. This is one defense layer, not a claim that regex detects every attack.

48. **How is browser rendering kept safe?**  
    The backend bounds and sanitizes plain-text fields, and record links are constructed for known Odoo model/record IDs. The client renders data through OWL templates rather than evaluating model-generated HTML.

49. **Which endpoints are exposed by the module?**  
    Authenticated JSON-RPC routes cover session creation/history, chat, confirmation, cancellation, report pagination, and health. They require an Odoo user; health does not expose an unauthenticated public status route.

50. **What does the AI user allowlist do?**  
    `AGY_RUNTIME_ENABLED` must be true and `AGY_ALLOWED_USER_IDS` must contain exactly one valid Odoo user ID matching the requester. Otherwise the runtime stays unavailable and no business write is performed.

### Antigravity runtime and operations

51. **Why put Antigravity in a separate worker?**  
    It separates provider execution from Odoo's web process and its database environment. Odoo calls the worker through a Unix-domain socket with a shared HMAC request signature.

52. **What does HMAC protect?**  
    The worker verifies a signature over the request body and timestamp, checks a nonce/replay guard, and rejects invalid or repeated requests before inference.

53. **What is Bubblewrap doing?**  
    The current code requires executable `bwrap`, uses a cleaned CLI environment and a separate runtime home/workspace, and fails closed when the binary is missing. It binds the authorized session bus into the child. Current review passes the configured PID/IPC/UTS namespaces and child-secret boundary, but still fails because no network namespace or egress allowlist is configured. Synthetic probing reached host loopback; keep the worker stopped.

54. **How does the worker choose a model?**  
    A fixed allowlist provides a default lightweight model and a more capable model for configured complex/long requests. The chosen models must be among those known to the worker; routing does not purchase or bypass quotas.

55. **What happens on timeout, quota, or unavailable model?**  
    The worker returns a bounded error and records counters. Odoo shows an error response; it does not silently switch to another provider or invent an answer. At the current snapshot, a real call returns `RESOURCE_EXHAUSTED` because the weekly quota is at 0% until 13 December.

56. **How are load and prompt size limited?**  
    Worker configuration caps the timeout, concurrency, per-minute rate, and prompt length. The Odoo chat service also applies a per-user request limit and caps list/history/pagination sizes.

57. **Does the AI worker ever see all sales records?**  
    No. Numerical answers are calculated locally. Intent prompts contain a synthetic request class/tool label and opaque entity count; public knowledge synthesis receives bounded retrieved excerpts, not a database dump.

58. **How is Antigravity's entitlement handled?**  
    Google's [Terms](https://antigravity.google/terms/) and [Headless CLI documentation](https://antigravity.google/docs/cli/headless/) are reported to permit using the unmodified CLI headlessly and wrapping it through supported interfaces. That does not verify the authenticated account's identity or whether its current use is covered at no additional cost. The observed weekly quota is exhausted until after the submission deadline, so no further live calls should be made.

### Testing, installation, and limitations

59. **What fictional data is available?**  
    The seed defines two companies, 20 customers, 30 product templates/31 variants, 100 confirmed orders, and draft, sent, and cancelled quotations. Names and email domains are fictional; the emails use `example.invalid`.

60. **Why is the seed idempotent?**  
    It upserts stable Odoo external identifiers. Running it twice should update/reuse fixture records instead of duplicating them; compare the recorded counts and expected metrics.

61. **How can I run the host unit suites?**  
    From the repository root, run `bash scripts/run_unit_tests.sh`. This script separates the root pytest modules from the add-on RAG unittest suite because two files share the same basename.

62. **How can I compare reports with a separate expected answer?**  
    Run the documented `demo/verify_sales_tools.py` Odoo-shell check using each fictional salesperson environment, and compare it with `demo/expected_metrics.py`. Use the exact isolated-demo commands in `demo/README.md`.

63. **Which results may I safely claim in an interview today?**  
    Claim only rows currently marked PASS in the shared test ledger and their matching evidence. The current full offline host/RAG suite reports 62 passes; the focused worker/launcher suite reports 12 passes; the isolated Odoo suite reports 11 post-tests, 0 failures, 0 errors. The model proposal contract uses a capture adapter; live provider behavior, ten complete graphical flows, and protected remote write verification remain unaccepted.

64. **What is the biggest current limitation?**  
    The weekly Antigravity quota is exhausted until after the submission deadline, so real model answers cannot currently be exercised. “My team” currently maps to the current salesperson filter, not an aggregated sales-team report.

65. **How do I make a small, safe change and prove it?**  
    Change one narrow service or knowledge file, add/update its focused unit test, run `bash scripts/run_unit_tests.sh`, then run the relevant isolated Odoo/browser acceptance case if it touches Odoo behavior. Record the actual result and do not label mocks as end-to-end evidence.

66. **Have update-lock and concurrency tests passed?**  
    The isolated Odoo suite completed with 11 post-tests and zero failures or errors, including update preview, confirmation, stale rejection, deterministic lock-refusal, and cross-company cases. There is no true concurrent two-transaction race test or passing concurrency result to claim yet.

67. **Is the worker and remote tunnel ready now?**  
    No. Odoo and PostgreSQL were healthy at 23:08 IST, but the worker socket had no listener, the runtime gate was disabled, and no Quick Tunnel process was running. The owner must restore the worker and protected tunnel before describing remote AI service as available.

68. **Which security fixes are required before restarting the worker?**  
    Current launchers use explicit child environment allowlists and the runner fails closed if required Bubblewrap is unavailable. The current worker test file passed 8 offline tests; static review passes the D-Bus wiring, PID/IPC/UTS namespaces, and child-secret boundary. Review remains **FAIL** because network isolation/egress filtering is absent and a synthetic probe reached host loopback. D-Bus/keyring connectivity was not exercised. Keep the worker and tunnel stopped.

69. **Does the latest Bubblewrap patch prove that the Google credential is isolated?**  
    No. The authorized session-bus bridge is wired into the CLI child, but the review has not proved that D-Bus calls or keyring access are restricted to the intended credential. PID/IPC/UTS namespaces are present and the CLI does not receive the worker secret. Network egress is not filtered and host Odoo is reachable on loopback. Do not claim credential or application isolation.

70. **Does Antigravity currently propose which Sales operation and arguments to run?**  
    Current source accepts a structured provider proposal after masking record selectors as turn-local aliases. Odoo validates the proposal and maps aliases locally; quotation writes still require explicit confirmation. Offline mocked tests passed, but live Antigravity interpretation and the ten full client flows remain unverified.

## Reproduction and presentation checklist

1. Confirm the demo database and Odoo container are the dedicated project instance; never point the seed script at a personal or production database.
2. Read the current `compose.yaml`, `.env.example`, `README.md`, and `demo/README.md`. Keep `.env`, passwords, browser data, and runtime tokens out of terminal screenshots and deliverables.
3. Re-run the fictional seed twice and compare actual ORM counts with the independent expected metrics.
4. Run `bash scripts/run_unit_tests.sh` and record the output/time in the project test ledger.
5. Verify the current `/home/sonu/Projects/Odoo-19-AI-Sales-Agent-coord/TEST_STATUS.md` and [`acceptance-and-security-matrix.md`](../testing/acceptance-and-security-matrix.md) for module install, the ten client questions, security checks, and remote tunnel acceptance. A host unit pass does not replace those checks.
6. For a quotation demonstration, request a preview, verify customer/product/UoM/native price/tax/currency/total, cancel once to demonstrate no write, then prepare and confirm a fresh preview. Use only a fictional fixture and authorized test account.
7. Show the actual resulting Odoo reference and its record only after confirmation has been exercised in the live interface.
8. State what is incomplete plainly. Do not present a live tunnel URL as protected/reliable unless authentication restrictions were tested from an authorized and unauthorized context.

## Primary references

- Project source: [Odoo AI Sales Agent repository](https://github.com/oooosonuoooo/Odoo-19-AI-Sales-Agent) (private).
- Pinned Odoo 19 source contract: [`docs/research/sales-orm-contract.md`](../research/sales-orm-contract.md), pinned to Odoo commit `b2d91ae393ddf57ebb0acc9e6062cf581a35c983`.
- Project demo and fixture guide: `demo/README.md`.
- Repository acceptance matrix and snapshot: [`docs/testing/acceptance-and-security-matrix.md`](../testing/acceptance-and-security-matrix.md) and [`docs/testing/test-status.md`](../testing/test-status.md); the canonical live test ledger remains in the shared coordination directory.

**Developer attribution:** Tuhin Das · [GitHub](https://github.com/oooosonuoooo) · [LinkedIn](https://www.linkedin.com/in/tuhin-das-728020270/) · [Portfolio](https://drive.google.com/drive/folders/19pjViIKyjfyRd-ovCmQJS_MXIs93l74Q) · tuhindas9073@gmail.com
