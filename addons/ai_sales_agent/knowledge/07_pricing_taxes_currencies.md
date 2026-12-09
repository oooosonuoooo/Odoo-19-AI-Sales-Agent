---
title: Pricing, Taxes, and Multi-Currency Handling in Odoo 19 Sales
source: Odoo Documentation 19.0 — Pricelists, Taxes, and Currencies
source_url: https://www.odoo.com/documentation/19.0/applications/sales/sales.html
knowledge_version: 19.0-v1
---

# Pricing and Pricelists

In Odoo 19 Sales, product pricing on a quotation (`sale.order`) is driven by the selected `pricelist_id` (`product.pricelist`) together with each product's base `list_price` and line-level quantities. Pricelists determine both dynamic price computation rules (such as fixed overrides, percentage discounts, or quantity tiers) and the currency of the quotation.

## Line Taxes and Totals (`sale.order.line`)

Each product row on `sale.order.line` carries `price_unit`, `discount` (percentage), and `tax_ids` (`account.tax`), which Odoo's native pricing engine combines into:

- **`price_subtotal`**: Untaxed line amount after discount.
- **`price_total`**: Tax-included line amount.
- **`amount_untaxed`, `amount_tax`, `amount_total`**: Order-level totals aggregated across lines in the order currency.

## Multi-Currency Reporting Policy

Every `sale.order` stores its monetary totals in a specific `currency_id` (derived from the pricelist or company currency). When reporting confirmed sales across multiple currencies (for example, INR, USD, and EUR), totals should be grouped and presented separately per currency rather than adding unlike currency figures without an explicit conversion rate and valuation date.
