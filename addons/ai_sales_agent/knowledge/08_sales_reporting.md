---
title: Sales Reporting and Analytics in Odoo 19
source: Odoo Community 19.0 Source — Sales Order & Line Reporting Semantics
source_url: https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/addons/sale/models/sale_order_line.py
knowledge_version: 19.0-v1
---

# Confirmed Sales Totals and Timezone Filtering

Accurate Odoo 19 sales reporting distinguishes confirmed orders (`state = 'sale'`) from unconfirmed quotations (`draft`, `sent`) and cancelled orders (`cancel`). Because `date_order` is stored as a UTC timestamp in PostgreSQL, date-range filters such as *yesterday*, *today*, *this month*, or *last month* must compute calendar boundaries in the authenticated user's configured timezone (`res.users.tz`, defaulting to UTC) and convert those bounds to UTC half-open intervals (`>= start_utc` and `< end_utc`).

## Top-Selling Products Ranking

When ranking top-selling products across confirmed sales orders:

1. **Exclude Non-Product Lines**: Filter out structural rows where `display_type` is set (sections, subsections, and notes on `sale.order.line`).
2. **Variant Identity**: Group by `product_id` (`product.product`) so distinct variants are measured accurately.
3. **Unit of Measure Normalization**: Convert each line's `product_uom_qty` from its line `product_uom_id` into the product's base `uom_id` before summing quantities.
4. **Archived Products**: Include historical confirmed order lines for archived products so past sales volume remains accurate.

## Order Value vs. Invoicing

Reported `amount_total` figures represent tax-included confirmed order totals (`sale.order`), which differ from posted customer invoices (`account.move`) and settled payments.
