---
title: Product Management and Variants in Odoo 19 Sales
source: Odoo Community 19.0 Source — product.product and product.template
source_url: https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/addons/product/models/product_product.py
knowledge_version: 19.0-v1
---

# Product Templates and Variants

Odoo 19 separates shared product definitions in `product.template` from sellable variants in `product.product`. Each `product.product` delegates shared attributes (such as `name`, `uom_id`, and `list_price`) from its `product_tmpl_id` while maintaining its own variant identity, internal reference (`default_code`), and attribute values.

## Sales Eligibility and Archiving

- **Sellable Flag (`sale_ok`)**: Only products enabled for sale should be proposed on new customer quotations.
- **Active vs. Archived Products (`active`)**: Archived product variants (`active = False`) cannot be added to new quotations, whereas historical sales order lines referencing those variants remain preserved and reportable in sales analysis.

## Units of Measure (UoM)

On Odoo 19 `sale.order.line` records, the line unit of measure is stored in `product_uom_id` (replacing legacy `product_uom`), while the template's base unit is `uom_id`. When comparing or ranking quantities sold across multiple orders—for example, units sold in boxes versus individual pieces—quantities must be converted from each line's `product_uom_id` into the product's base `uom_id` before summing.
