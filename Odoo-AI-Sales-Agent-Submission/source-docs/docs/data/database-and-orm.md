# Database and ORM Reference

## Core relationships

```text
res.users ──< ai.sales.session >── res.company
ai.sales.session ──< ai.sales.message
ai.sales.session ──< ai.sales.pending.action
ai.sales.pending.action ──> res.partner
ai.sales.pending.action ──> sale.order ──< sale.order.line >── product.product
sale.order ──> res.partner / res.company / res.currency
product.product ──> product.template ──> uom.uom
ai.sales.audit.log ──> res.users / res.company / ai.sales.session
```

The relationship sketch describes the module's current model fields and standard Odoo Sales relationships. Consult the model files for the exact field definitions.

## Odoo 19 Sales models used

| Model | Fields used | Purpose |
|---|---|---|
| `res.partner` | `name`, `commercial_partner_id`, company/contact fields | Find customers and include related child contacts where permitted. |
| `product.product` | `display_name`, `product_tmpl_id`, `uom_id`, sale flags | Resolve sellable product variants. |
| `sale.order` | `name`, `partner_id`, `company_id`, `state`, `date_order`, `amount_total`, `currency_id`, `order_line` | Read quotes and confirmed orders; create/update quotations through native ORM. |
| `sale.order.line` | `order_id`, `product_id`, `product_uom_id`, `product_uom_qty`, `price_unit`, `discount`, `tax_ids`, `price_total`, `display_type` | Rank item quantities and review quote lines. |
| `uom.uom` | category and conversion behavior | Convert line quantities to the product's base unit before aggregation. |
| `res.currency` | currency identity and formatting | Preserve currency-specific totals. |

## Reporting semantics

`date_order` is the Odoo 19 confirmation timestamp for confirmed orders; for draft or sent quotations it represents the creation date. Confirmed reports filter `state = "sale"`. The reporting service derives date boundaries from the authenticated user's timezone, converts them to UTC, and uses a half-open interval. The end date for user-specified ranges is inclusive at the interface and converted to an exclusive UTC bound.

`amount_total` is the tax-included order total in the order's currency. Results are grouped by currency. They do not include invoices or payment reconciliations. Product quantities are grouped by variant and UoM, then normalized with Odoo's conversion method before ranking. Product section/note display rows do not contribute.

## Security requirements for ORM access

- Use `request.env` or the equivalent current-user environment.
- Do not use `sudo()` for business reads or writes.
- Do not use raw SQL for business records.
- Bound result pages and input lengths.
- Revalidate record IDs, company, states, and permissions at confirmation time.
- Test restricted users and multi-company record rules against the actual Odoo 19 database.

## Source contract

The implementation audit pins Odoo Community branch `19.0` at commit `b2d91ae393ddf57ebb0acc9e6062cf581a35c983`. Odoo's upstream branch can move; confirm the deployed commit before release. See [the Sales ORM contract](../research/sales-orm-contract.md) for file and line references to `sale.order`, `sale.order.line`, product variants, UoM conversion, and `_read_group`.

