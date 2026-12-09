---
title: Sales Order Confirmation in Odoo 19
source: Odoo Community 19.0 Source — sale.order Confirmation Workflow
source_url: https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/addons/sale/models/sale_order.py
knowledge_version: 19.0-v1
---

# Confirming a Quotation into a Sales Order

Confirming a quotation converts a commercial offer into a binding sales order. In Odoo 19, clicking **Confirm** (invoking `action_confirm()` on `sale.order`) transitions the record's `state` from `draft` or `sent` to `sale`.

## What Changes Upon Confirmation

- **Quotation vs. Confirmed Sales Order**: Before confirmation (`draft` or `sent`), a record is an unconfirmed quotation (an offer that can still be freely edited or cancelled). Once confirmed (`sale`), it becomes an official **Sales Order** committed by the customer.
- **Confirmation Timestamp (`date_order`)**: For draft and sent quotations, `date_order` reflects creation timing; upon confirmation, Odoo updates `date_order` to record the confirmation date/time used in confirmed sales reporting.
- **Downstream Fulfillment and Invoicing**: Confirming a sales order triggers delivery orders (when inventory/stock is installed and storable products are ordered) and enables invoice creation according to each product's invoicing policy (ordered quantities vs. delivered quantities).

## Order Total vs. Invoiced and Paid Amounts

A confirmed sales order's `amount_total` reflects the committed order value including taxes. It does not automatically mean an invoice has been posted (`account.move`) or payment has been received.
