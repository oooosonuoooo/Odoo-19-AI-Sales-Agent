# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from .internal import mutation_is_internal


class AiSalesSession(models.Model):
    _name = "ai.sales.session"
    _description = "AI Sales Assistant Conversation Session"
    _order = "write_date desc, id desc"

    name = fields.Char(string="Session Title", required=True, default="New Sales Assistant Chat")
    user_id = fields.Many2one(
        "res.users",
        string="User",
        required=True,
        default=lambda self: self.env.user,
        index=True,
        ondelete="cascade",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
        ondelete="cascade",
    )
    last_quotation_id = fields.Many2one(
        "sale.order",
        string="Last Created/Updated Quotation",
        ondelete="set null",
    )
    last_order_id = fields.Many2one(
        "sale.order",
        string="Last Referenced Order",
        ondelete="set null",
    )
    last_intent = fields.Char(string="Last Intent")
    pending_clarification_json = fields.Text(string="Pending Clarification State")
    last_report_tool = fields.Char(string="Last Paginated Report Tool")
    last_report_args_json = fields.Text(string="Last Paginated Report Arguments")
    active = fields.Boolean(default=True)
    message_ids = fields.One2many("ai.sales.message", "session_id", string="Messages")
    pending_action_ids = fields.One2many("ai.sales.pending.action", "session_id", string="Pending Actions")

    @api.model_create_multi
    def create(self, vals_list):
        if not mutation_is_internal():
            raise AccessError(_("Sessions can only be created through the assistant."))
        return super().create(vals_list)

    def write(self, vals):
        if not mutation_is_internal():
            raise AccessError(_("Sessions can only be changed through the assistant."))
        return super().write(vals)

    def unlink(self):
        if not mutation_is_internal():
            raise AccessError(_("Sessions can only be deleted through the assistant."))
        return super().unlink()
