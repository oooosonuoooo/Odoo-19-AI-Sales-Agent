# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from .internal import mutation_is_internal


class AiSalesMessage(models.Model):
    _name = "ai.sales.message"
    _description = "AI Sales Assistant Message"
    _order = "create_date asc, id asc"

    session_id = fields.Many2one(
        "ai.sales.session",
        string="Session",
        required=True,
        ondelete="cascade",
        index=True,
    )
    user_id = fields.Many2one(
        "res.users",
        string="User",
        related="session_id.user_id",
        store=True,
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        related="session_id.company_id",
        store=True,
        index=True,
    )
    role = fields.Selection(
        selection=[
            ("user", "User"),
            ("assistant", "Assistant"),
            ("system", "System"),
        ],
        required=True,
        default="user",
    )
    body_text = fields.Text(string="Message Text", required=True)
    intent = fields.Char(string="Classified Intent")
    tool_name = fields.Char(string="Executed Tool")
    table_data_json = fields.Text(string="Formatted Table Data (JSON)")
    summary_cards_json = fields.Text(string="Summary Cards (JSON)")
    citations_json = fields.Text(string="Knowledge Citations (JSON)")
    record_links_json = fields.Text(string="Record Links (JSON)")
    pending_action_id = fields.Many2one(
        "ai.sales.pending.action",
        string="Pending Action",
        ondelete="set null",
    )
    model_used = fields.Char(string="Antigravity Model")
    latency_ms = fields.Integer(string="Latency (ms)")
    is_error = fields.Boolean(string="Error Response", default=False)

    @api.model_create_multi
    def create(self, vals_list):
        if not mutation_is_internal():
            raise AccessError(_("Messages can only be created through the assistant."))
        return super().create(vals_list)

    def write(self, vals):
        if not mutation_is_internal():
            raise AccessError(_("Messages are immutable."))
        return super().write(vals)

    def unlink(self):
        if not mutation_is_internal():
            raise AccessError(_("Messages can only be deleted through the assistant."))
        return super().unlink()
