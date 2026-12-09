---
title: Delivery Priority Custom Field (x_delivery_priority)
source: Odoo 19 AI Sales Agent — Custom Extension Documentation (Project-Specific)
source_url: odoo-addon://ai_sales_agent/knowledge/11_delivery_priority_field.md
knowledge_version: 19.0-ext-v1
---

# Custom Field Overview: `x_delivery_priority`

> **Note**: `x_delivery_priority` is a **custom `ai_sales_agent` extension field** added to `sale.order` for this project; it is not a built-in standard Odoo 19 field.

The `x_delivery_priority` field allows sales representatives and the AI Sales Assistant to classify fulfillment urgency directly on quotations and sales orders (`sale.order`) before confirmation.

## Allowed Selection Values

| Technical Value | Display Label | Operational Meaning |
|---|---|---|
| `normal` | Normal | Default standard dispatch queue and normal warehouse scheduling. |
| `high` | High | Prioritized picking and packing ahead of standard `Normal` orders. |
| `urgent` | Urgent | Expedited immediate / same-day dispatch handling requiring priority fulfillment attention. |

## Usage in Quotations and AI Assistant Workflows

- **Default Value**: New quotations default to `normal` (`Normal`) unless specified otherwise.
- **Form View Visibility**: Displayed on the `sale.order` form header/summary so sales users can inspect or adjust delivery urgency on `draft`, `sent`, or confirmed records according to standard write permissions.
- **AI Quotation Creation**: When a user requests a quotation with high or urgent delivery priority (for example, *"Create an urgent priority quotation for Acme Corp"*), the staged confirmation preview explicitly shows `Delivery Priority: Urgent` (`x_delivery_priority = 'urgent'`) before writing the `sale.order` record.
