# Dependency Register

The register records project technology, version evidence, licence basis, and additional cost. Version strings reflect the 9 December 2026 local environment checks and can drift. Recheck them before release. Cost `₹0` means no additional payment was made or authorized; it does not imply unlimited quotas or service availability.

| Component | Observed version | Licence / terms | Additional cost | Notes |
|---|---|---|---|---|
| Odoo Community Edition | `19.0` Docker image tag | LGPL-3.0 | ₹0 | Tag is not pinned to an image digest in this snapshot. |
| PostgreSQL | `18.7` host client; `18-alpine` Docker image tag | PostgreSQL Licence | ₹0 | Dedicated fictional demo database. |
| Host Python | `3.14.10` default `python3`; `3.11.15` used for docs environment | PSF Licence | ₹0 | Odoo image has its own Python runtime. |
| Antigravity CLI (`agy`) | `1.5.27` (recorded in isolation audit) | Google service terms | ₹0 additional | Existing account entitlement; finite quota; owner must confirm the intended use is covered. |
| Bubblewrap (`bwrap`) | Installed system executable | LGPL-2.0-or-later | ₹0 | Sandbox for the host worker process. |
| SQLite FTS5 / Python `sqlite3` | Standard library / system build | Public domain (SQLite) | ₹0 | Local lexical retrieval index; fallback implementation is included. |
| Cloudflared | `2026.12.0` | Apache-2.0 | ₹0 | Quick Tunnel with email restriction; temporary hostname and no uptime guarantee. |
| MkDocs | `1.6.1` | BSD-2-Clause | ₹0 | Pinned local documentation-site dependency in `docs/requirements.txt`; installed into an isolated temporary environment for this build. |
| Graphviz | `14.1.2` | EPL-1.0 | ₹0 | Editable `.dot` files plus SVG/PNG architecture diagrams. |
| WeasyPrint | `68.1` | BSD-3-Clause | ₹0 | Used in an isolated uv environment to regenerate the branded submission PDFs locally. |
| Docker / Docker Compose | `28.5.2` / `2.40.3` | Apache-2.0 | ₹0 | Local containers; use only project-specific services and volumes. |
| Git / GitHub CLI | Git `2.53.0`; `gh` authenticated | GPL-2.0 / MIT | ₹0 additional | Private repository; no public visibility change. |
| Google Chrome | System installation | Google Chrome terms | ₹0 | Existing personal profile; use only with serialized project browser access. |
| FFmpeg / OBS Studio | Installed system tools | LGPL/GPL family | ₹0 | Available for later genuine screen recording and editing. |

## Licensing and cost notes

- No paid AI API, hosting, database, domain, or GitHub plan is part of the design.
- The Odoo and PostgreSQL image tags should be pinned to digests for a final reproducible release.
- The Antigravity CLI uses an existing authenticated account. Do not copy its credentials, exceed quotas, or treat existing quota as a guaranteed free entitlement.
- MkDocs is a build-time documentation tool and is not an Odoo module runtime dependency.

