---
title: Quotations in Odoo Sales
source: Odoo Documentation 19.0 — Create quotations
source_url: https://github.com/odoo/documentation/blob/19.0/content/applications/sales/sales/sales_quotations/create_quotations.rst
knowledge_version: 19.0-v1
---

# Create a quotation in Odoo Sales

A quotation is a commercial offer prepared for a customer before order confirmation. In the Odoo 19 Sales application, create a new quotation from **Orders > Quotations > New** (which creates a `sale.order` record in `draft` state):

1. **Select the Customer (`partner_id`)**: A customer is required on every quotation; choosing the customer populates default fiscal position, pricelist (`pricelist_id`), and payment terms.
2. **Add Products on Order Lines (`sale.order.line`)**: Add one or more products in the **Order Lines** tab, specifying the quantity (`product_uom_qty`) and Unit of Measure (`product_uom_id`). Optional section, subsection, and note rows (`display_type`) organize proposals without altering product quantity sums.
3. **Review Pricing, Taxes, and Validity**: Odoo computes `price_unit`, `tax_ids`, `price_subtotal`, and `amount_total` using the configured pricelist and tax rules, along with any expiration date (`validity_date`).
4. **Save or Send**: Saving keeps the quotation in `draft` (**Quotation**) state, while emailing or marking it sent moves it to `sent` (**Quotation Sent**). A quotation total is an order proposal amount only; it is not proof of an invoice or a payment.
