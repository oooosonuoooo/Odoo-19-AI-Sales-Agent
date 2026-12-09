"""Focused Odoo TransactionCase coverage for draft quotation updates.

These cases exercise update previews, confirmation, stale-preview rejection,
and lock-refusal handling. The lock-refusal case is deterministic; it does not
claim to be a true two-transaction concurrency stress test.
"""

from unittest.mock import patch
import uuid

from odoo import Command
from odoo.tests import TransactionCase, tagged

from ..models.internal import internal_mutation
from ..services.action_service import QuotationActions


@tagged("post_install", "-at_install")
class TestAiSalesUpdateSecurity(TransactionCase):
    def _make_product(self, label):
        suffix = uuid.uuid4().hex[:8]
        template = self.env["product.template"].create({
            "name": "Update %s %s" % (label, suffix),
            "sale_ok": True,
            "list_price": 21.0,
            "company_id": self.env.company.id,
        })
        return template.product_variant_id

    def _make_session(self):
        with internal_mutation():
            return self.env["ai.sales.session"].create({
                "name": "Fictional quotation update test",
                "user_id": self.env.user.id,
                "company_id": self.env.company.id,
            })

    def _make_draft(self):
        suffix = uuid.uuid4().hex[:8]
        partner = self.env["res.partner"].create({
            "name": "Fictional Update Buyer %s" % suffix,
            "is_company": True,
            "company_id": self.env.company.id,
        })
        product = self._make_product("Existing Product")
        order = self.env["sale.order"].create({
            "partner_id": partner.id,
            "company_id": self.env.company.id,
            "order_line": [Command.create({
                "product_id": product.id,
                "product_uom_qty": 2.0,
                "product_uom_id": product.uom_id.id,
            })],
        })
        line = order.order_line.filtered(lambda row: row.product_id == product)[:1]
        return order, product, line

    @staticmethod
    def _update_args(order, product, *, line_mode):
        return {
            "quotation_query": order.name,
            "product_query": product.display_name,
            "quantity": 5.0,
            "line_mode": line_mode,
        }

    def test_increment_preview_is_read_only_and_confirmation_applies_exact_delta(self):
        order, product, line = self._make_draft()
        session = self._make_session()
        actions = QuotationActions(self.env)
        request_id = str(uuid.uuid4())

        with patch.dict("os.environ", {"AI_ACTION_TOKEN_SECRET": "unit-test-action-secret-0123456789abcdef"}):
            prepared = actions.prepare_update(
                session, request_id, self._update_args(order, product, line_mode="increment")
            )
            self.assertEqual(prepared["status"], "pending_confirmation")
            preview = prepared["pending_action"]["preview"]
            self.assertEqual(preview["target_reference"], order.name)
            self.assertEqual(preview["lines"][0]["quantity"], 7.0)
            self.assertEqual(line.product_uom_qty, 2.0, "Preparing an update must not change the quotation.")
            self.assertEqual(order.state, "draft")

            confirmed = actions.confirm(
                session,
                prepared["pending_action"]["id"],
                prepared["pending_action"]["token"],
            )

        self.assertEqual(confirmed["status"], "executed")
        line.invalidate_recordset()
        order.invalidate_recordset()
        self.assertEqual(line.product_uom_qty, 7.0)
        self.assertEqual(order.state, "draft", "The assistant must not confirm the sales order.")

    def test_stale_draft_change_rejects_update_without_applying_it(self):
        order, existing_product, existing_line = self._make_draft()
        added_product = self._make_product("New Product")
        session = self._make_session()
        actions = QuotationActions(self.env)

        with patch.dict("os.environ", {"AI_ACTION_TOKEN_SECRET": "unit-test-action-secret-0123456789abcdef"}):
            prepared = actions.prepare_update(
                session, str(uuid.uuid4()), self._update_args(order, added_product, line_mode="new_line")
            )
            self.assertEqual(prepared["status"], "pending_confirmation")
            self.assertEqual(len(prepared["pending_action"]["preview"]["lines"]), 2)
            self.assertEqual(len(order.order_line), 1, "The preview must not add a line.")

            # Simulate a user making a legitimate change after preview. The
            # confirmation must preserve this change and reject the stale AI action.
            existing_line.write({"product_uom_qty": 3.0})
            result = actions.confirm(
                session,
                prepared["pending_action"]["id"],
                prepared["pending_action"]["token"],
            )

        self.assertEqual(result["status"], "failed")
        order.invalidate_recordset()
        existing_line.invalidate_recordset()
        self.assertEqual(order.state, "draft")
        self.assertEqual(existing_line.product_uom_qty, 3.0)
        self.assertFalse(order.order_line.filtered(lambda row: row.product_id == added_product))
        self.assertEqual(len(order.order_line), 1)

    def test_update_preview_fails_closed_when_order_lock_is_unavailable(self):
        order, _existing_product, _line = self._make_draft()
        added_product = self._make_product("Lock Refusal Product")
        session = self._make_session()
        actions = QuotationActions(self.env)
        empty_orders = self.env["sale.order"]

        with patch.object(actions, "_lock_order", return_value=empty_orders):
            result = actions.prepare_update(
                session, str(uuid.uuid4()), self._update_args(order, added_product, line_mode="new_line")
            )

        self.assertEqual(result["status"], "conflict")
        self.assertEqual(order.state, "draft")
        self.assertEqual(len(order.order_line), 1)

    def test_confirmation_fails_closed_when_order_lock_is_unavailable(self):
        order, _existing_product, _line = self._make_draft()
        added_product = self._make_product("Confirm Lock Refusal Product")
        session = self._make_session()
        actions = QuotationActions(self.env)

        with patch.dict("os.environ", {"AI_ACTION_TOKEN_SECRET": "unit-test-action-secret-0123456789abcdef"}):
            prepared = actions.prepare_update(
                session, str(uuid.uuid4()), self._update_args(order, added_product, line_mode="new_line")
            )
            self.assertEqual(prepared["status"], "pending_confirmation")
            with patch.object(actions, "_lock_order", return_value=self.env["sale.order"]):
                result = actions.confirm(
                    session,
                    prepared["pending_action"]["id"],
                    prepared["pending_action"]["token"],
                )

        self.assertEqual(result["status"], "failed")
        order.invalidate_recordset()
        self.assertEqual(order.state, "draft")
        self.assertEqual(len(order.order_line), 1)
        self.assertFalse(order.order_line.filtered(lambda row: row.product_id == added_product))
