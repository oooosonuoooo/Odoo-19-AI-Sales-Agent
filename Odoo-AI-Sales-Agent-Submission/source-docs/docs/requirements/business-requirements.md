# Business Requirements

## Purpose

This document defines the business need and delivery boundaries for the Odoo 19 AI Sales Agent proof of concept. It is written for the client reviewer and project owner, Tuhin Das. The goal is to let an authenticated Sales user ask plain-language questions, receive answers grounded in current Odoo records or documented Sales guidance, and prepare limited quotation changes with explicit approval.

## Business problem

Sales users often need to navigate several lists and reports to answer basic questions about orders, customers, products, and quotations. A natural-language interface can reduce that navigation burden, but it must preserve the ERP's access rules and must not invent business figures or change records without review.

## Objectives

1. Add an assistant directly to Odoo 19 Community Sales.
2. Answer a bounded set of Sales questions from live Odoo records.
3. Explain common Odoo Sales workflows using a local, source-attributed knowledge base.
4. Prepare quotation creation or draft-line changes for review before execution.
5. Keep the AI provider isolated from the database and host credentials.
6. Deliver a reproducible, fictional-data proof of concept with test evidence and maintainable documentation.

## Stakeholders

| Stakeholder | Need |
|---|---|
| Salesperson | Quickly inspect permitted orders, quotations, customers, and products. |
| Sales manager | Review Sales totals and quotation proposals while retaining Odoo controls. |
| System administrator | Install and configure the module, access groups, worker, secrets, and tunnel. |
| Client reviewer | Inspect the working demo, evidence, limitations, and developer handover. |
| Developer, Tuhin Das | Understand, reproduce, explain, and maintain the implementation. |

## Business rules

- Odoo's authenticated user, company context, model ACLs, field permissions, and record rules remain authoritative.
- Confirmed order value is based on confirmed Sales orders and their tax-included `amount_total`; it is not an invoice or payment metric.
- Amounts are grouped by currency and are not added across currencies.
- Pending quotations mean draft or sent quotations; confirmed and cancelled orders are excluded.
- The model may propose an allowlisted operation but cannot directly read or write PostgreSQL or invoke arbitrary Odoo methods.
- Quotation creation and draft quotation updates require an explicit confirmation in the Odoo interface.
- All demo customers, products, orders, addresses, and accounts must be fictional.
- Additional spend must remain ₹0; service quotas and free-tier limits remain applicable.

## In scope

- Odoo 19 Community custom module `ai_sales_agent`.
- OWL chat interface within the Sales app.
- Local deterministic intent routing and bounded ORM tools.
- Local Sales knowledge retrieval with references.
- Isolated Antigravity CLI runtime integration.
- User-bound, expiring quotation previews and confirmation.
- Fictional demo data, automated tests, restricted-user checks, and local documentation.
- Optional custom `x_delivery_priority` Sales field demonstration.
- Free, email-restricted Cloudflare Tunnel for the review environment.

## Out of scope

- Odoo Enterprise features or paid add-ons.
- Paid AI APIs, hosting, databases, domains, or subscriptions.
- Automatic confirmation of quotations into final Sales orders.
- General-purpose database, shell, or arbitrary model access for the AI.
- Use of real customer or confidential business data in model prompts.
- Public publication of private source or documentation.

## Acceptance status

The requirement set is not yet accepted. Recorded unit and fixture checks are not a substitute for the integrated Odoo module, live Antigravity chat, all ten user scenarios, browser evidence, and independent security review. See [test status](../testing/test-status.md) for the current evidence boundary.

