# Odoo 19 AI Sales Agent

**Project overview and working status**  
Developed by **Tuhin Das** · AI Engineering | ERP Automation | Software Development

The project is a proof of concept for a native Odoo 19 Community Sales assistant. It combines a permission-aware Odoo module, deterministic Sales ORM tools, local Sales knowledge retrieval, a host-side Antigravity CLI worker, and an OWL chat client. Current source validates a privacy-filtered, provider-proposed structured operation; Odoo retains permission checks and explicit confirmation for writes.

## Current status

This is an active development build, not a release. The following snapshot reflects the shared checkout at **10 December 2026, approximately 11:30 IST**.

| Area | Observed status | Evidence boundary |
|---|---|---|
| Odoo 19 and PostgreSQL 18 | Both Docker containers were last reported healthy at 23:06 IST; Odoo and PostgreSQL remain bound to loopback. | Worker and Cloudflare tunnel were reported stopped at that time; recheck before use. |
| Module installation | The deployment owner recorded a successful Odoo 19 module install and creation of four assistant tables at 22:35 IST. | Owner-reported; this does not prove full acceptance. |
| Sales ORM tools and fictional data | Direct ORM fixture comparisons and idempotent seed checks were recorded as passing for two user/company scopes. | Does not prove the chat controller or browser UX. |
| Host and Odoo tests | Current full offline script rerun: 62 passed (43 root, 8 root RAG, 11 add-on RAG); isolated Odoo run: 11 post-tests, 0 failures/errors, exit 0. Odoo also printed a 14-test summary count; the discrepancy is retained. | Neither result completes all ten graphical scenarios or proves live model behavior. [Current host evidence](testing/evidence/unit-suite-full-current-2026-12-10.txt). |
| Antigravity worker | Earlier isolated-worker smoke/unit checks passed. | A prior live request returned 429 `RESOURCE_EXHAUSTED` at 0% weekly quota; reset was reported for 13 December. Per owner instruction, no Antigravity test was performed in this completion pass. Runtime remains disabled; current sandbox findings keep the worker and tunnel off. |
| OWL module | The UI owner marked the responsive client done and pushed commit `741ab13`; desktop/mobile evidence is recorded. | The full set of ten client flows is not accepted. |
| Tunnel | A temporary email-restricted Quick Tunnel was tested historically. | It remains stopped; no live endpoint or reviewer access is provided. |
| Release and submission package | In progress. | Do not claim a release or a successful AI demonstration. See the submission status and test ledger. |

The provider is unavailable under the owner's hold: recorded CLI quota is exhausted, and account identity/terms have not been independently confirmed. Offline capture-adapter tests cover the privacy-filtered model-proposal contract, but live provider interpretation and browser acceptance remain unverified. The current worker patch uses launcher allowlists, an authorized session-bus socket bind, and PID/IPC/UTS namespaces; static review confirms these controls and the child-secret boundary. Security remains **FAIL** because there is no network namespace or egress allowlist, and a synthetic probe reached host loopback at `127.0.0.1:8069`. D-Bus/keyring connectivity was not exercised. Keep the worker and tunnel stopped. The E2E-03 write-path report has an unresolved timestamp discrepancy and remains agent-reported. See [Testing and Quality](testing/test-status.md) for evidence boundaries.

## What the proof of concept is designed to do

- Answer supported Sales questions through Odoo's ORM using the signed-in user's environment.
- Keep monetary totals separate by currency and label order value as tax-included confirmed order value rather than invoiced revenue or cash received.
- Retrieve functional guidance from bundled Odoo Sales notes with source references.
- Prepare quotation changes for user review, bind the confirmation to the user, company, session, payload, and preview, then revalidate before writing.
- Send a coarse request class to the isolated Antigravity worker; customer names, quantities, prices, dates, record references, and ORM results are intended to remain local.

## Project identity

- **Developer:** Tuhin Das
- **GitHub:** [oooosonuoooo](https://github.com/oooosonuoooo)
- **LinkedIn:** [Tuhin Das](https://www.linkedin.com/in/tuhin-das-728020270/)
- **Portfolio:** [Developer portfolio](https://drive.google.com/drive/folders/19pjViIKyjfyRd-ovCmQJS_MXIs93l74Q)
- **Repository:** [Private Odoo-19-AI-Sales-Agent repository](https://github.com/oooosonuoooo/Odoo-19-AI-Sales-Agent)

## Scope and cost

The project targets Odoo 19 Community Edition, PostgreSQL, Docker, Linux, the existing Antigravity CLI entitlement, and a free Cloudflare Quick Tunnel. The recorded additional expenditure is **₹0**. This does not imply unlimited model quota, guaranteed uptime, or a permanent tunnel URL.

## Working locally

Start with the [installation guide](installation/installation-guide.md), then read the [end user manual](user-manual/end-user-manual.md). For implementation details, see [technical design](architecture/technical-design.md), [database and ORM](data/database-and-orm.md), and the [developer project map](developer-manual/project-map.md).

<div class="td-brand">Odoo AI Sales Agent · Developed by Tuhin Das</div>

