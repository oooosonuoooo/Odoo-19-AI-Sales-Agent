---
title: Common Sales Workflows and Quote Updates in Odoo 19
source: Odoo Documentation 19.0 — Sales Workflows and Quotation Management
source_url: https://www.odoo.com/documentation/19.0/applications/sales/sales.html
knowledge_version: 19.0-v1
---

# End-to-End Quote-to-Order Workflow

A typical Odoo 19 Sales workflow moves cleanly through four stages:

1. **Identify Customer & Products**: Verify the active customer (`res.partner`) and active sellable products (`product.product`), resolving any ambiguous partial names before proceeding.
2. **Create or Update Quotation**: Create a `draft` quotation or revise an existing `draft`/`sent` quotation by adding product lines, adjusting quantities (`product_uom_qty`), or applying customer-approved updates.
3. **Send & Confirm**: Share the quotation (`sent`) and, once accepted by the customer, confirm it (`sale`) to trigger fulfillment and invoicing readiness.
4. **Track Customer History & Reporting**: Review confirmed sales orders (`state = 'sale'`), pending quotations (`state in ('draft', 'sent')`), and currency-separated totals.

## Modifying an Existing Quotation

When updating an existing `draft` or `sent` quotation with an additional product or quantity change, confirm whether to increment an existing line for the same product or append a separate order line. Confirmed (`sale`) or cancelled (`cancel`) orders cannot be altered through draft-quotation update flows without explicit unlocking or revision workflows.
