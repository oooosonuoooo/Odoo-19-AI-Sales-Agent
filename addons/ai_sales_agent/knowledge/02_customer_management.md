---
title: Customer Management in Odoo 19 Sales
source: Odoo Documentation 19.0 — Contacts and Sales Customers
source_url: https://www.odoo.com/documentation/19.0/applications/sales/sales.html
knowledge_version: 19.0-v1
---

# Customer Records and Contacts

In Odoo 19 Sales, customers are stored in the `res.partner` model. A partner record can represent either a legal company (`is_company = True`) or an individual contact (`is_company = False`) associated with a parent company via `parent_id`.

## Commercial Partner Hierarchy

Odoo resolves commercial ownership through the `commercial_partner_id` field. When a quotation or sales order is placed for an individual contact under a parent company, `commercial_partner_id` links invoicing, payment terms, and customer-level order history to the parent commercial entity.

## Searching and Disambiguating Customers

When looking up a customer for reporting or quotation creation:

1. Check exact case-insensitive matches on `name` or `display_name` first.
2. Fall back to partial substring matching when no exact match exists.
3. Ask the user for clarification whenever multiple customers share a similar name (for example, regional branches or distinct companies with overlapping prefixes).
4. Respect `company_id` visibility and archived status (`active = False`); archived partners are excluded from new quotation creation while historical sales orders remain intact for reporting.
