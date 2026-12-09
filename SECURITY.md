# Security Policy — Odoo 19 AI Sales Agent

## Supported Security Controls
- All Odoo ORM reads/writes execute strictly inside the authenticated user's `request.env` context (`ir.model.access`, `ir.rule` record rules, multi-company rules, and field-level permissions enforced).
- Zero `sudo()` escalation for AI-triggered business queries or writes.
- Zero raw SQL execution for business operations.
- Two-stage transactional confirmation via `ai.sales.pending.action` with cryptographic action tokens, SHA-256 immutable payload hashing, expiry checks, stale `write_date` detection, user/company binding, and idempotency keys.
- Antigravity CLI runtime isolation via dedicated host worker over Unix domain socket (`0660`), HMAC-SHA256 authentication, Linux `bwrap` namespace isolation, `--clearenv`, `--sandbox`, `--disable-slash-commands`, and strict data minimization (no business DB rows sent to external AI).

## Reporting Vulnerabilities
Contact Tuhin Das at `tuhindas9073@gmail.com`. Never commit `.env` files, credentials, or tokens.
