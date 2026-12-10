# Known Limitations and Future Scope

## Current limitations

- The application is still in integration and acceptance work; no release-ready claim is made.
- The current full offline script rerun includes 62 passing host/RAG tests (43 root, 8 root RAG, 11 add-on RAG); an earlier isolated Odoo run reported 11 post-tests while Odoo also printed 14, and the discrepancy is documented. The ten graphical acceptance scenarios have not passed end to end. [Current host evidence](testing/evidence/unit-suite-full-current-2026-12-10.txt).
- The Antigravity runtime is disabled. A single allowlist entry remained configured during the last environment check, but the account identity and entitlement are unverified. The provider returned 429 at 0% weekly quota and the owner directed no further calls.
- Offline tests cover the model-proposed structured-operation flow using a capture adapter and privacy-filtered natural language with opaque entity aliases. Live Antigravity interpretation remains unverified because the runtime is disabled and no further live calls are authorized.
- Current source uses launcher allowlists, requires Bubblewrap, and binds the owner-authorized session bus into the CLI child. Independent static review passes the D-Bus socket bridge, PID/IPC/UTS namespace configuration, and child-secret boundary. Security remains **FAIL** because network isolation/egress filtering is absent; a synthetic probe reached host loopback. D-Bus/keyring connectivity is unverified; keep the worker and tunnel off.
- A Cloudflare Quick Tunnel uses a temporary URL, has no uptime guarantee, and was reported stopped at 23:06 IST. It previously restricted access to the developer account.
- The worker was stopped at the last recorded health check; the Odoo service identity received ECONNREFUSED. The protected tunnel was also stopped at that time.
- The latest redacted Gitleaks scan covered 394 non-ignored files / 16,114,247 bytes and reported zero findings; a separate full-workspace scan reported only ignored local configuration/runtime log matches, without revealing values. Re-run after packaging and before push. [Evidence](testing/evidence/gitleaks-final-2026-12-10.txt).
- Reviewer email and GitHub identity have not been provided, so no reviewer has been invited.
- The time log has incomplete active-development, testing, and documentation splits for several tasks.

## Future work after the acceptance gates

1. Complete and independently review all ten functional cases through Odoo and the real CLI runtime.
2. Complete role, company, stale-preview, replay, injection, XSS, and worker-boundary checks.
3. Capture authentic screenshots and a real demonstration recording after the UI is stable.
4. Produce the full set of branded PDFs, editable slide deck and PDF, installable module ZIP, checksum manifest, and final handover.
5. Add the authorized reviewer to Cloudflare Access and the private GitHub repository when their identity is supplied.
6. Publish a private versioned release only after the designated coordinator closes the verification checklist.

