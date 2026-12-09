---
title: Sales Order States and Lifecycle in Odoo 19
source: Odoo Community 19.0 Source — sale.order Selection States
source_url: https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/addons/sale/models/sale_order.py
knowledge_version: 19.0-v1
---

# Order States on `sale.order`

In Odoo 19 Community, the `sale.order` model tracks lifecycle progress using four primary `state` selection values:

| Technical State | UI Label | Meaning |
|---|---|---|
| `draft` | Quotation | Initial unconfirmed offer created internally; lines and customer details can be edited. |
| `sent` | Quotation Sent | Quotation has been emailed or marked as sent to the customer, still awaiting confirmation. |
| `sale` | Sales Order | Confirmed sales order committed by the customer; included in confirmed sales totals. |
| `cancel` | Cancelled | Voided quotation or cancelled order; excluded from active pending quotations and confirmed sales totals. |

## Pending Quotations vs. Confirmed Orders

- **Pending Quotations**: Both `draft` and `sent` records are unconfirmed pending quotations.
- **Confirmed Sales Orders**: Only records with `state = 'sale'` count as confirmed sales orders.
- **Locking and Editing**: Confirmed orders may optionally be locked (`locked = True`) depending on Odoo settings. Modifying an existing quotation is standard while `state` is `draft` or `sent`; modifying a confirmed or locked sales order requires unlocking or issuing a revision/credit workflow according to company policy.
