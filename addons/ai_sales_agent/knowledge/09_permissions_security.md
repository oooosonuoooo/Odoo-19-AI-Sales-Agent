---
title: Permissions, Access Controls, and Multi-Company Security in Odoo 19
source: Odoo Documentation 19.0 — Access Rights, Record Rules, and AI Sales Boundaries
source_url: https://www.odoo.com/documentation/19.0/applications/sales/sales.html
knowledge_version: 19.0-v1
---

# Odoo 19 Sales Security Architecture

Odoo 19 enforces data boundaries through three layered ORM mechanisms evaluated automatically on the caller's environment:

1. **Security Groups (`res.groups`)**: Standard Sales roles include *User: Own Documents Only* (`sales_team.group_sale_salesman`), *User: All Documents* (`sales_team.group_sale_salesman_all_leads`), and *Administrator / Sales Manager* (`sales_team.group_sale_manager`).
2. **Access Control Lists (`ir.model.access`)**: Define model-level read, write, create, and unlink permissions per group. Users without Sales write/create rights cannot generate or modify quotations.
3. **Record Rules (`ir.rule`)**: Restrict row-level visibility—for example, restricting own-document salespersons to records where `user_id` matches their user or is unassigned, and isolating data by allowed `company_id` in multi-company deployments.

## AI Sales Agent Least-Privilege Controls

Within the `ai_sales_agent` module, every deterministic business query and mutation executes strictly using the authenticated HTTP user's `request.env` without `sudo()` escalation or raw SQL over business tables. Write operations (quotation creation or line updates) always stage a two-step confirmation preview before modifying Odoo records and record an immutable audit trail.

The AI Sales Agent group does not grant Odoo Sales permissions. Administrators must assign the normal Sales groups and record access required by each user's role separately; the assistant can use only the permissions already granted to the signed-in user.
