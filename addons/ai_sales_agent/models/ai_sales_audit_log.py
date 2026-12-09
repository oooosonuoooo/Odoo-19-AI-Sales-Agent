# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import AccessError

from .internal import mutation_is_internal


class AiSalesAuditLog(models.Model):
    _name = "ai.sales.audit.log"
    _description = "AI Sales Assistant Confirmation & Security Audit Log"
    _order = "create_date desc, id desc"

    user_id = fields.Many2one(
        "res.users",
        string="User",
        required=True,
        default=lambda self: self.env.user,
        index=True,
        ondelete="restrict",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
        ondelete="restrict",
    )
    session_id = fields.Many2one("ai.sales.session", string="Session", ondelete="set null")
    pending_action_id = fields.Many2one("ai.sales.pending.action", string="Pending Action", ondelete="set null")
    action_type = fields.Char(string="Action Type", required=True)
    target_model = fields.Char(string="Target Model")
    target_res_id = fields.Integer(string="Target Record ID")
    target_ref = fields.Char(string="Target Reference")
    status = fields.Selection(
        selection=[
            ("previewed", "Previewed"),
            ("success", "Executed"),
            ("cancelled", "Cancelled"),
            ("rejected", "Rejected"),
            ("failed", "Failed"),
            ("security_alert", "Security Alert"),
        ],
        required=True,
    )
    summary = fields.Text(string="Summary")
    payload_hash = fields.Char(string="Payload SHA-256")
    error_message = fields.Text(string="Error Details")

    @api.model_create_multi
    def create(self, vals_list):
        if not mutation_is_internal():
            raise AccessError(_("Audit records can only be created through the assistant."))
        return super().create(vals_list)

    def read(self, fields=None, load="_classic_read"):
        values = super().read(fields=fields, load=load)
        if mutation_is_internal():
            return values
        for row in values:
            row.pop("payload_hash", None)
            row.pop("error_message", None)
        return values

    def write(self, vals):
        raise AccessError(_("Audit log records are immutable and cannot be modified."))

    def unlink(self):
        raise AccessError(_("Audit log records are immutable and cannot be deleted."))
