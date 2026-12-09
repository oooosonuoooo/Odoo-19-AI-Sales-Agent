# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from .internal import mutation_is_internal


class AiSalesPendingAction(models.Model):
    _name = "ai.sales.pending.action"
    _description = "Pending AI Sales Write Confirmation"
    _order = "create_date desc, id desc"

    # Store only SHA-256(token), never the browser-held one-time token itself.
    action_token = fields.Char(string="Confirmation Token Hash", required=True, index=True, copy=False)
    user_id = fields.Many2one(
        "res.users",
        string="Requested By",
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
    session_id = fields.Many2one(
        "ai.sales.session",
        string="Session",
        required=True,
        ondelete="cascade",
        index=True,
    )
    action_type = fields.Selection(
        selection=[
            ("create_quotation", "Create Draft Quotation"),
            ("add_quotation_lines", "Add Lines to Draft Quotation"),
            ("increment_quotation_line", "Increment Existing Quotation Line"),
        ],
        required=True,
    )
    partner_id = fields.Many2one("res.partner", string="Customer", ondelete="set null")
    target_order_id = fields.Many2one("sale.order", string="Target Quotation", ondelete="set null")
    target_write_date = fields.Datetime(string="Target Quotation Write Timestamp")
    target_order_line_id = fields.Many2one("sale.order.line", string="Target Quotation Line", ondelete="set null")
    target_line_write_date = fields.Datetime(string="Target Line Write Timestamp")
    payload_json = fields.Text(string="Immutable Action Payload (JSON)", required=True)
    payload_hash = fields.Char(string="Payload SHA-256", required=True)
    preview_json = fields.Text(string="Action Preview Snapshot (JSON)", required=True)
    preview_hash = fields.Char(string="Preview SHA-256", required=True)
    state = fields.Selection(
        selection=[
            ("pending", "Pending Confirmation"),
            ("executed", "Confirmed & Executed"),
            ("cancelled", "Cancelled"),
            ("expired", "Expired"),
            ("rejected", "Rejected"),
            ("failed", "Execution Failed"),
        ],
        required=True,
        default="pending",
        index=True,
    )
    expires_at = fields.Datetime(string="Expires At", required=True)
    idempotency_key = fields.Char(string="Idempotency Key", required=True, index=True, copy=False)
    executed_order_id = fields.Many2one("sale.order", string="Result Quotation", ondelete="set null")
    executed_at = fields.Datetime(string="Executed At")
    error_message = fields.Text(string="Failure Reason")

    _unique_token = models.Constraint("UNIQUE(action_token)", "Confirmation token hash must be unique.")
    _unique_idempotency = models.Constraint("UNIQUE(idempotency_key)", "Idempotency key must be unique.")

    @api.model_create_multi
    def create(self, vals_list):
        if not mutation_is_internal():
            raise AccessError(_("Pending actions can only be created through the assistant."))
        return super().create(vals_list)

    def write(self, vals):
        if not mutation_is_internal():
            raise AccessError(_("Pending actions can only be changed through the assistant."))
        return super().write(vals)

    def unlink(self):
        if not mutation_is_internal():
            raise AccessError(_("Pending actions can only be deleted through the assistant."))
        return super().unlink()

    def read(self, fields=None, load="_classic_read"):
        values = super().read(fields=fields, load=load)
        if mutation_is_internal():
            return values
        for row in values:
            row.pop("action_token", None)
            row.pop("payload_json", None)
            row.pop("payload_hash", None)
            row.pop("idempotency_key", None)
            row.pop("preview_hash", None)
            row.pop("error_message", None)
        return values
