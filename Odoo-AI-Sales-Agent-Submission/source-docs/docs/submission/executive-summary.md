# Executive Summary

## Project purpose

The Odoo 19 AI Sales Agent is a client proof of concept for helping authenticated Sales users ask natural-language questions about their permitted Sales data and prepare quotation changes inside Odoo. The project is being developed for Tuhin Das, who is responsible for explaining and maintaining the result.

## Proposed solution

The solution uses an Odoo 19 Community add-on named `ai_sales_agent`. A native OWL interface sends authenticated JSON-RPC requests to Odoo. Current source sends privacy-filtered natural language with opaque, turn-local entity aliases to Antigravity, validates its structured intent/tool/arguments proposal, resolves aliases locally, and executes bounded ORM tools under the signed-in user's permissions. Static functional knowledge comes from a bundled corpus, and quotation changes still require explicit Odoo confirmation. Offline capture-adapter tests cover the proposal contract; live Antigravity behavior remains unverified because the runtime is held off.

## Business value

For supported requests, the interface can reduce navigation through Sales lists, help users find permitted records, explain common quotation workflows, and make a proposed change easier to review before it is written. Reporting semantics are explicit: confirmed order value is tax-included order value, grouped by currency, and distinct from invoiced revenue and payments.

## Delivery status

This is not a release-ready application. The latest complete offline script run passed 62 tests (43 root, 8 root RAG, and 11 add-on RAG). A focused launcher/worker run passed 13 tests, with 8 overlapping the 62; an earlier isolated Odoo 19 run reported 11 post-tests and also printed a total of 14, a discrepancy retained in its evidence. The ten full graphical client scenarios, live provider behavior, worker security boundary, readiness, and remote tunnel acceptance remain open. A prior provider request returned 429 RESOURCE_EXHAUSTED at 0% weekly quota; the runtime is disabled and the owner directed the team to make no further Antigravity calls. Current worker source uses launcher allowlists, requires Bubblewrap, and wires the owner-authorized session-bus bridge. Static review accepts the PID/IPC/UTS controls, validated read-only D-Bus socket bind, and child-secret boundary. Security review remains **FAIL; T-009-D2 is conditional** because no network namespace or egress allowlist is configured; a synthetic probe reached host loopback at `127.0.0.1:8069`, direct database reachability is unproven, and Secret Service/keyring scope is not verified. Keep the worker and tunnel stopped.

The exact submission ZIP (`18-ai_sales_agent.zip`, SHA-256 `acd24297f9fc8847c1bb1c74e2c5bfc86f0fc1741b0f247b52f11dfbf37ba19e`) was installed successfully in two disposable Odoo 19/PostgreSQL 18.7 test databases. Both Odoo commands exited 0, and read-only PostgreSQL checks confirmed `ai_sales_agent=installed`. Earlier recovery and timeout attempts are retained as historical records. This validates installation of the exact archive in the tested environment; the remaining live AI, browser, security, and deployment gates remain open.

No genuine application demonstration video or versioned GitHub release is claimed complete. The current evidence does not support a successful live AI workflow claim.

## Cost and access

The project targets ₹0 additional expenditure using local open-source components and existing free/authorized services. Existing quotas are finite, and the Cloudflare Quick Tunnel has a temporary hostname and no uptime guarantee. The private GitHub repository remains private. Reviewer identity is still needed before reviewer access can be granted.

## Developer

**Tuhin Das**  
AI Engineering | ERP Automation | Software Development  
[GitHub](https://github.com/oooosonuoooo) · [LinkedIn](https://www.linkedin.com/in/tuhin-das-728020270/) · [Portfolio](https://drive.google.com/drive/folders/19pjViIKyjfyRd-ovCmQJS_MXIs93l74Q) · tuhindas9073@gmail.com

