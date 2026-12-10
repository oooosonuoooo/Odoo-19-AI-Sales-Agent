# Client submission email draft

**Status:** Draft only. Do not send. This is a progress update, not a final handover.

**Snapshot:** 10 December 2026, 19:32 IST

**To:** [Client contact and authorized reviewer]

**Subject:** Odoo 19 AI Sales Agent — proof-of-concept status and open acceptance gates

Dear [Client Name],

The Odoo 19 Community AI Sales Agent proof of concept and submission packet are available for review as a private candidate. They are not ready for final acceptance or external reviewer access. The exact submission ZIP has installed successfully in two disposable Odoo 19/PostgreSQL 18.7 databases, but live AI behavior, application security boundaries, authenticated browser workflows, and protected deployment have not passed acceptance.

## Verified work

- The private GitHub repository is `oooosonuoooo/Odoo-19-AI-Sales-Agent`. The latest pre-refresh source snapshot was `f8c57c5f4c3ed7c792678671528d1062221240fb`; the packet is kept on the private repository and no GitHub release has been published.
- The offline host suite recorded 62 passing tests (43 root, 8 root RAG, 11 add-on RAG). A separate focused launcher/worker run recorded 13 passing tests, with eight worker tests overlapping the 62-test suite. An isolated Odoo 19 fixture run recorded 11 TransactionCases with no failures or errors; Odoo also printed 14, and that count discrepancy remains documented. These checks do not establish live AI or complete browser acceptance.
- The docs packet includes 18 PDFs, a 15-slide editable presentation and PDF, two genuine runtime-disabled interface screenshots, diagrams, test evidence, and an installation ZIP. Strict MkDocs and PDF structural/text checks passed on the previous package snapshot; the final metadata refresh rebuild and integrity results are recorded with the package evidence.
- The canonical package inventory uses `release-manifest.json` and `SHA256SUMS`. The last verified package snapshot contained 436 inventoried payload files and 437 checksum rows, with no alternate manifest pair.

## Acceptance gates still open

- **Live AI:** The previous Antigravity request reported exhausted quota. No live inference was made during this finalization, as directed. All ten required live scenarios remain unverified.
- **Runtime security:** Security acceptance remains **FAIL / conditional**. The production worker does not have a verified network egress boundary; a prior synthetic probe reached host Odoo, and direct database access has not been proven blocked. A separate `bwrap --unshare-net` smoke blocked loopback probes to Odoo and PostgreSQL, but that was not the production runner and also blocks provider egress. D-Bus method filtering, keyring/authentication scope, and an allowlisted provider path remain unresolved. Keep the worker and Cloudflare Tunnel stopped.
- **Browser:** No authenticated Sales/chat flow, restricted-user or multi-company behavior, quotation confirmation flow, mobile acceptance, or reviewer session has passed. The current computer-use inventory exposed no browser; Chrome DevTools timed out opening the local URL. No tab was inspected and no credentials were entered.
- **Install ZIP:** The exact 43-entry archive (SHA-256 `acd24297f9fc8847c1bb1c74e2c5bfc86f0fc1741b0f247b52f11dfbf37ba19e`) installed successfully in two disposable Odoo 19/PostgreSQL 18.7 test databases. Odoo exited 0 and read-only PostgreSQL checks confirmed `ai_sales_agent=installed`. Earlier recovery and timeout attempts are retained as historical; this pass does not establish full application acceptance.
- **Delivery:** No protected external deployment URL or GitHub release exists. No genuine demonstration MP4 has been recorded. Reviewer access is pending an authorized reviewer identity. Actual development time and expenditure still require reconciliation; the assignment budget is zero additional spend.

The submission packet is a working candidate and preserves these limitations. No passwords or authentication credentials are included. The private repository will remain private, and no access invitation or external endpoint is enabled by this draft.

## Final handover fields — complete only after acceptance

- Release URL: [only after a private release is intentionally published and verified]
- Protected reviewer URL: [only after security review and remote verification]
- Local application URL: `http://127.0.0.1:8069` (login route observed previously; authenticated acceptance is pending)
- Submission packet: `Odoo-AI-Sales-Agent-Submission/` in the private repository
- Demonstration video: [only if a genuine accepted-flow recording is produced]
- Reviewer access: [arrange only after authorized identity and secure channel are confirmed]
- Actual development duration and expenditure: [reconcile from the project ledger and receipts]

Please share the authorized reviewer identity through the agreed secure channel when access is ready to be arranged. This draft is not an access invitation or a release announcement.

Regards,  
Tuhin Das  
AI Engineering | ERP Automation | Software Development
