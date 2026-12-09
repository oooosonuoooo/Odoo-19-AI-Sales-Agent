---
title: Odoo 19 Sales Fundamentals
source: Odoo Documentation 19.0 — Sales Application Overview
source_url: https://www.odoo.com/documentation/19.0/applications/sales/sales.html
knowledge_version: 19.0-v1
---

# Sales Application Overview

Odoo 19 Community Sales (`sale` module) manages the commercial cycle from initial customer quotation (`sale.order` in draft or sent state) through order confirmation (`sale` state) and downstream invoicing and delivery handoff.

## Core Sales Objects

- **Customer (`res.partner`)**: Represents companies and individual contacts, linked to quotations and sales orders via `partner_id` and commercial parent resolution via `commercial_partner_id`.
- **Product (`product.product` / `product.template`)**: Defines sellable items, internal references (`default_code`), base Unit of Measure (`uom_id`), list pricing, and invoicing policy.
- **Quotation / Sales Order (`sale.order`)**: A single unified model handles both unconfirmed quotations (`draft`, `sent`) and confirmed sales orders (`sale`) as well as cancelled records (`cancel`).
- **Order Lines (`sale.order.line`)**: Holds product lines, quantities (`product_uom_qty`), units (`product_uom_id`), unit price (`price_unit`), discounts (`discount`), taxes (`tax_ids`), and subtotal/total amounts, alongside optional structural section and note rows (`display_type`).

## Multi-Company and Grounding Principles

Every sales record in Odoo 19 belongs to a company (`company_id`). Order totals (`amount_total`) are stored in the order currency (`currency_id`) and represent tax-included committed order amounts rather than invoiced revenue or collected cash.
