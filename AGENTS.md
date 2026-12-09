# AGENTS.md — Odoo 19 AI Sales Agent

**Developer & Owner**: Tuhin Das (`tuhindas9073@gmail.com`)  
**Canonical Repo**: `/home/sonu/Projects/Odoo-19-AI-Sales-Agent/`  
**Shared Coordination Directory**: `/home/sonu/Projects/Odoo-19-AI-Sales-Agent-coord/`  
**Private GitHub Repo**: `oooosonuoooo/Odoo-19-AI-Sales-Agent`

## Collaboration Rules
- Use `python3 scripts/coord.py` for atomic registration, coordinator lease management, task claiming, and status messaging against `/home/sonu/Projects/Odoo-19-AI-Sales-Agent-coord/`.
- Respect Odoo 19 Community security boundaries: zero `sudo()` on user business queries/mutations, zero raw SQL for business records, strict input/output validation, and explicit confirmation before quotation creation or updates.
- Never embed secrets, credentials, `.env`, cookies, or tokens in code, docs, or commits.
- Antigravity CLI (`agy`) runs strictly inside the isolated host worker (`runtime/antigravity_worker/`) with `bwrap` sandboxing and zero access to PostgreSQL or personal files.
