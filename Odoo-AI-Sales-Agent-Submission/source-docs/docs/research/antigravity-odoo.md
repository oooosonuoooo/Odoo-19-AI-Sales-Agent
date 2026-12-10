# Antigravity and Odoo 19 Documentation Research

**Research method:** Public official documentation opened in a new background tab in the existing Chrome DevTools session. Existing Chrome tabs, profile data, cookies, and account contents were not inspected.  
**Observed:** 2026-12-09 (Asia/Kolkata).  
**Browser lease:** Released after this research.

## Antigravity CLI

- The installed CLI is version 1.5.27. The coordinator's local checks found print mode, JSON output, JSON schema, sandbox, and per-session settings flags. The model listing returned four Gemini 4 Hydrogen variants. These are local environment observations, not a claim about the user's paid/free plan.
- The official [CLI reference](https://antigravity.google/docs/cli/reference/) describes headless/print use and settings.json. The [quota command page](https://antigravity.google/docs/cli/commands/usage/) says agy usage can report model-group limits, remaining quota, and reset timing; JSON output is supported for scripts from CLI v1.5.22. It does not establish the account's plan or guarantee free/unlimited usage.
- The official [authentication page](https://antigravity.google/docs/install/) says personal Google Accounts may use Free, Pro, or Ultra plans, and local Antigravity surfaces share authentication. It also describes separate enterprise/pay-as-you-go arrangements. Therefore the local model list alone does not prove zero-cost eligibility.
- The account plan, account identity, service terms, and no-additional-cost eligibility remain **unverified**. A later CLI observation reported 0% weekly quota and a real request returned `RESOURCE_EXHAUSTED`; the current runtime is disabled. Do not enable production calls until the owner verifies a permitted entitlement with available quota; do not retry or use another provider to bypass this state.
- The official [Antigravity Terms](https://antigravity.google/terms/) permit using the unmodified Antigravity CLI in headless mode and wrapping the CLI with another UI/tool. They prohibit using Antigravity OAuth tokens directly in third-party software, modifying/bypassing its runtime as a raw model proxy, or sharing/pooling/reselling individual entitlements. Any implementation must call the supported CLI itself and must not extract/reuse its token.
- The Terms also say service interactions are stored and used to provide and improve services; telemetry preference does not prevent processing needed to provide the service. They advise against submitting confidential information. This directly blocks sending real customer names, commercial figures, or other confidential sales records. Prompts must contain only synthetic/demo data or strictly minimized, locally pseudonymized references; raw records and business totals should remain in Odoo.
- The official [terminal sandbox guide](https://antigravity.google/docs/sandbox/?tab=cli) documents an OS-level CLI terminal boundary, the sandbox flag, and enableTerminalSandbox. The sandbox mounts workspace paths by permission configuration; sandbox network is off by default. The page warns sandbox controls have no effect when OS sandbox support is unavailable. It also explains that requests outside the sandbox can trigger approval/evaluation depending on mode.
- The official [permissions guide](https://antigravity.google/docs/permissions/?tab=cli) documents allow/ask/deny rules for file access, URLs, commands, and MCP tools, with deny taking precedence. Explicit deny rules can block wildcard tool classes, but the docs do not claim that this makes a CLI process a dedicated service identity or prove that an unmodified CLI's complete runtime data boundary is safe for a production Odoo service.
- **Runtime decision:** Headless CLI use is permitted by the public Terms, but the current machine/user plan is unresolved, and sandbox/tool restrictions need an end-to-end test in a dedicated process identity before exposure. Never use the dangerous permission-skip flag; never grant direct DB, filesystem, Chrome, or service credentials. If account entitlement or isolation cannot be demonstrated, document the blocker and keep the feature unavailable rather than faking AI.

## Odoo 19 Sales knowledge references

- The Odoo hosted manual returned **403 Forbidden** from Chrome in this environment.
- The official Odoo documentation source repository was accessible. Its [Odoo 19 quotation creation page source](https://github.com/odoo/documentation/blob/19.0/content/applications/sales/sales/sales_quotations/create_quotations.rst) says Sales can create and send quotations, and that confirming a quotation turns it into a sales order; sales orders can then be invoiced and paid. It describes the native creation flow (Sales → New, select a customer, add products and quantities on Order Lines).
- Use the source-repository URL above as a traceable RAG citation while the published Odoo documentation host is blocked. Do not claim the hosted manual page was tested or opened.

## Sources

- [Antigravity CLI reference](https://antigravity.google/docs/cli/reference/)
- [Antigravity terminal sandbox](https://antigravity.google/docs/sandbox/?tab=cli)
- [Antigravity CLI permissions](https://antigravity.google/docs/permissions/?tab=cli)
- [Antigravity quota command](https://antigravity.google/docs/cli/commands/usage/)
- [Antigravity authentication](https://antigravity.google/docs/install/)
- [Antigravity Terms of Service](https://antigravity.google/terms/)
- [Odoo 19 quotation creation documentation source](https://github.com/odoo/documentation/blob/19.0/content/applications/sales/sales/sales_quotations/create_quotations.rst)
