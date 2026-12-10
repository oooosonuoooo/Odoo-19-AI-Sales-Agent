# Odoo 19 Sales ORM Contract

**Source checked:** Odoo Community branch `19.0`, commit [`b2d91ae393ddf57ebb0acc9e6062cf581a35c983`](https://github.com/odoo/odoo/commit/b2d91ae393ddf57ebb0acc9e6062cf581a35c983). The upstream branch moves; re-check the deployed Odoo commit before release.

## Verified model fields and semantics

| Model | Odoo 19 field | Use |
|---|---|---|
| `sale.order` | `state` | Selection values are `draft`, `sent`, `sale`, `cancel`. This module treats only `sale` as confirmed and `draft`/`sent` as pending quotations. |
| `sale.order` | `date_order` | Field help says it is creation date for draft/sent and confirmation date for confirmed orders. Filter confirmed orders by `date_order` with `state='sale'`. |
| `sale.order` | `amount_total`, `currency_id` | `amount_total` is the tax-included order total in the order currency. It is neither invoiced revenue nor payments received. Totals stay grouped by currency. |
| `sale.order` | `company_id`, `partner_id` | Every Sales query is scoped to `env.company.id`; standard ORM access rights and record rules still apply. Customer lookup uses the commercial partner to include child contacts. |
| `sale.order.line` | `product_id`, `product_uom_id`, `product_uom_qty` | Odoo 19 uses `product_uom_id`, not legacy `product_uom`. Quantity is converted to the variant's base unit before ranking. |
| `sale.order.line` | `display_type` | Only product rows with no display type contribute to quantity ranking; section, subsection, and note rows are excluded. |
| `sale.order.line` | `price_unit`, `discount`, `tax_ids`, `price_total` | Present on Odoo 19 lines. This read tool does not calculate quotation prices; write previews should use native Odoo order-line pricing/taxes. |
| `product.product` | `_inherits = {'product.template': 'product_tmpl_id'}` | A variant has its own identity and inherits template fields. The top products report ranks variants separately. |
| `product.template` | `uom_id` | Base product unit. Conversion is delegated to Odoo's UoM method with rounding disabled before aggregation. |
| ORM | `_read_group(domain, groupby, aggregates, having=(), offset=0, limit=None, order=None)` | Odoo 19's ORM source is under `odoo/orm/models.py`; bounded grouping is used for currency totals and quantities. |

## Implemented reporting rules

- `confirmed_sales_total` reports confirmed (`sale`) order **tax-included value**, grouped by currency. It never adds unlike currencies.
- Date filters use half-open UTC intervals (`>= start`, `< end`) derived from the authenticated user's timezone. Custom end dates are inclusive and custom ranges are capped at 366 days.
- `list_confirmed_sales_orders` and `list_pending_quotations` use pages of up to 100 records. Pending quotations mean `draft` and `sent`, excluding confirmed and cancelled orders.
- `customer_sales_orders` returns confirmed orders for the selected customer and its commercial partner, excluding cancelled orders and pending quotations.
- `top_selling_products` groups by product variant and line UoM; it converts quantities to the variant's base UoM with Odoo's converter, then ranks. It includes historical lines for archived products, excludes display rows, and refuses reports exceeding 5,000 product/UoM groups.
- Name resolution tries an exact case-insensitive match first, then a bounded substring match. More than one match returns `clarification_required`; `%`, `_`, and backslash are rejected as pattern syntax.
- ORM operations use the provided environment and never call `sudo()` or raw SQL. Odoo `AccessError` propagates to the controller for a generic, non-disclosing response.

## Source references

- [`addons/sale/models/sale_order.py`](https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/addons/sale/models/sale_order.py#L29-L99): state constants, company/customer, and `date_order` field.
- [`addons/sale/models/sale_order.py`](https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/addons/sale/models/sale_order.py#L192-L239): currency and monetary totals.
- [`addons/sale/models/sale_order.py`](https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/addons/sale/models/sale_order.py#L1181-L1190): confirmation action documentation.
- [`addons/sale/models/sale_order_line.py`](https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/addons/sale/models/sale_order_line.py#L63-L201): display rows, product, UoM, quantity, price, discount, and totals.
- [`addons/product/models/product_product.py`](https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/addons/product/models/product_product.py#L16-L53): product variant model and template delegation.
- [`addons/product/models/product_template.py`](https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/addons/product/models/product_template.py#L123-L128): product base `uom_id`.
- [`odoo/orm/models.py`](https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/odoo/orm/models.py#L1867-L1876): Odoo 19 `_read_group` signature.

## Limits

This is a source contract, not proof of complete product acceptance. SalesTools reporting and company-scope methods were exercised against fictional records in a disposable Odoo 19 database; see [isolated fixture integration](../testing/evidence/isolated-fixture-integration-2026-12-09.txt). That check does not establish live Antigravity chat, all browser flows, or every listed currency, DST, UoM, and archived-variant edge case.
