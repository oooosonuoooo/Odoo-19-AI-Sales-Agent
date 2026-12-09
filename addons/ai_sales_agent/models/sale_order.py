"""Small Sales extension used by the versioned local knowledge base."""

from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    x_delivery_priority = fields.Selection(
        selection=[
            ("normal", "Normal"),
            ("high", "High"),
            ("urgent", "Urgent"),
        ],
        string="Delivery Priority",
        default="normal",
        required=True,
        copy=True,
        index=True,
        tracking=True,
        help="Priority used to coordinate delivery planning for this order.",
    )
