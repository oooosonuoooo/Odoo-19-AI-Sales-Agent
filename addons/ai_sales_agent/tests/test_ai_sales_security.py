"""Odoo TransactionCase coverage for assistant-owned data boundaries."""

from unittest.mock import patch
import json
import uuid

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged

from ..models.internal import internal_mutation
from ..services.action_service import QuotationActions
from ..services.chat_service import ChatService
from ..services.intent_router import classify_request
from ..services.sales_tools import SalesTools


@tagged("post_install", "-at_install")
class TestAiSalesSecurity(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ai_group = cls.env.ref("ai_sales_agent.group_ai_sales_agent_user")
        cls.internal_group = cls.env.ref("base.group_user")
        cls.company = cls.env.company
        cls.user_one = cls.env["res.users"].create({
            "name": "Fictional Sales One",
            "login": "fictional-sales-one",
            "company_id": cls.company.id,
            "company_ids": [Command.set([cls.company.id])],
            "group_ids": [Command.set([cls.internal_group.id, cls.ai_group.id])],
        })
        cls.user_two = cls.env["res.users"].create({
            "name": "Fictional Sales Two",
            "login": "fictional-sales-two",
            "company_id": cls.company.id,
            "company_ids": [Command.set([cls.company.id])],
            "group_ids": [Command.set([cls.internal_group.id, cls.ai_group.id])],
        })

    def _fictional_buyer_and_product(self):
        suffix = uuid.uuid4().hex[:8]
        partner = self.env["res.partner"].create({
            "name": "Fictional Buyer %s" % suffix,
            "is_company": True,
            "company_id": self.company.id,
        })
        template = self.env["product.template"].create({
            "name": "Fictional Product %s" % suffix,
            "sale_ok": True,
            "list_price": 21.0,
            "company_id": self.company.id,
        })
        return partner, template.product_variant_id

    def test_assistant_models_reject_public_mutations(self):
        with self.assertRaises(AccessError):
            self.env["ai.sales.session"].create({"name": "Public RPC attempt"})
        with self.assertRaises(AccessError):
            self.env["ai.sales.message"].create({"body_text": "Forged assistant message"})
        with self.assertRaises(AccessError):
            self.env["ai.sales.pending.action"].create({})
        with self.assertRaises(AccessError):
            self.env["ai.sales.audit.log"].create({})

    def test_internal_session_mutation_is_scoped_to_owner(self):
        with internal_mutation():
            session = self.env["ai.sales.session"].with_user(self.user_one).create({
                "name": "Fictional private conversation",
                "user_id": self.user_one.id,
                "company_id": self.company.id,
            })
        visible_to_owner = self.env["ai.sales.session"].with_user(self.user_one).search([("id", "=", session.id)])
        visible_to_other = self.env["ai.sales.session"].with_user(self.user_two).search([("id", "=", session.id)])

        self.assertEqual(visible_to_owner.ids, [session.id])
        self.assertFalse(visible_to_other)

    def test_assistant_group_does_not_grant_salesperson_privileges(self):
        self.assertTrue(self.user_two.has_group("ai_sales_agent.group_ai_sales_agent_user"))
        self.assertFalse(self.user_two.has_group("sales_team.group_sale_salesman"))

    def test_sales_tools_and_assistant_records_respect_company_boundaries(self):
        suffix = uuid.uuid4().hex[:8]
        company_b = self.env["res.company"].create({
            "name": "Fictional Secondary Company %s" % suffix,
            "currency_id": self.company.currency_id.id,
        })
        salesperson_group = self.env.ref("sales_team.group_sale_salesman")
        company_a_seller = self.env["res.users"].create({
            "name": "Fictional Company A Seller %s" % suffix,
            "login": "fictional-company-a-%s" % suffix,
            "company_id": self.company.id,
            "company_ids": [Command.set([self.company.id])],
            "group_ids": [Command.set([
                self.internal_group.id, self.ai_group.id, salesperson_group.id,
            ])],
        })
        company_b_seller = self.env["res.users"].create({
            "name": "Fictional Company B Seller %s" % suffix,
            "login": "fictional-company-b-%s" % suffix,
            "company_id": company_b.id,
            "company_ids": [Command.set([company_b.id])],
            "group_ids": [Command.set([self.internal_group.id, salesperson_group.id])],
        })
        partner_b = self.env["res.partner"].create({
            "name": "Fictional Company B Buyer %s" % suffix,
            "is_company": True,
            "company_id": company_b.id,
        })
        product_b = self.env["product.template"].with_company(company_b).create({
            "name": "Fictional Company B Product %s" % suffix,
            "sale_ok": True,
            "list_price": 19.0,
            "company_id": company_b.id,
        }).product_variant_id
        order_b = self.env["sale.order"].with_company(company_b).create({
            "partner_id": partner_b.id,
            "company_id": company_b.id,
            "user_id": company_b_seller.id,
            "order_line": [Command.create({
                "product_id": product_b.id,
                "product_uom_qty": 1.0,
                "product_uom_id": product_b.uom_id.id,
            })],
        })

        company_a_env = self.env(user=company_a_seller)
        visible_order = company_a_env["sale.order"].search([("id", "=", order_b.id)])
        pending = SalesTools(company_a_env).list_pending_quotations()

        self.assertFalse(visible_order, "Native Odoo record rules must hide another company's quotation.")
        self.assertNotIn(
            order_b.id,
            [row["id"] for row in pending["records"]],
            "SalesTools must query the authenticated user's active company only.",
        )
        self.assertEqual(SalesTools(company_a_env).company_id, self.company.id)

        with internal_mutation():
            other_company_session = self.env["ai.sales.session"].with_company(company_b).create({
                "name": "Fictional cross-company session %s" % suffix,
                "user_id": company_a_seller.id,
                "company_id": company_b.id,
            })
        visible_session = company_a_env["ai.sales.session"].search([
            ("id", "=", other_company_session.id),
        ])
        self.assertFalse(
            visible_session,
            "Assistant session record rules must also enforce active-company isolation.",
        )

    def test_chat_worker_classifies_masked_natural_language_and_maps_slots_locally(self):
        class CaptureAdapter:
            message = None
            context = None

            def infer_intent(self, user_message, session_context=None):
                self.message = user_message
                self.context = session_context
                return {
                    "model": "test-only-capture",
                    "result": {
                        "intent": "create_quotation",
                        "tool_name": "prepare_quotation_creation",
                        "arguments": {
                            "customer_query": "[CUSTOMER_1]",
                            "items": [{"product_query": "[PRODUCT_1]", "quantity": 10}],
                        },
                    },
                }

        adapter = CaptureAdapter()
        with internal_mutation():
            session = self.env["ai.sales.session"].with_user(self.user_one).create({
                "name": "Fictional test session",
                "user_id": self.user_one.id,
                "company_id": self.company.id,
            })
        routed = classify_request("Create a quotation for Fictional Buyer with 10 units of Fictional Product.")
        with patch.dict("os.environ", {"AGY_RUNTIME_ENABLED": "1", "AGY_ALLOWED_USER_IDS": str(self.user_one.id)}):
            result, proposed = ChatService(self.env(user=self.user_one), adapter=adapter)._worker_intent(routed, session)

        self.assertNotIn("Fictional Buyer", adapter.message)
        self.assertNotIn("Fictional Product", adapter.message)
        self.assertIn("Create a quotation", adapter.message)
        self.assertIn("10 units", adapter.message)
        self.assertIn("[CUSTOMER_1]", adapter.message)
        self.assertIn("[PRODUCT_1]", adapter.message)
        self.assertNotIn("Expected allowlisted tool", adapter.message)
        self.assertNotIn("Fictional Buyer", str(adapter.context))
        self.assertEqual(result["result"]["tool_name"], "prepare_quotation_creation")
        self.assertEqual(proposed.args["customer_query"], "Fictional Buyer")
        self.assertEqual(proposed.args["items"][0]["product_query"], "Fictional Product")
        self.assertEqual(proposed.args["items"][0]["quantity"], 10.0)

    def test_chat_dispatches_provider_route_for_unparsed_natural_language(self):
        class ProposalAdapter:
            def infer_intent(self, user_message, session_context=None):
                self.user_message = user_message
                return {
                    "model": "test-only-proposal",
                    "result": {
                        "intent": "read_sales",
                        "tool_name": "get_confirmed_sales_total",
                        "arguments": {"period": "yesterday"},
                    },
                }

        adapter = ProposalAdapter()
        sales_group = self.env.ref("sales_team.group_sale_salesman")
        test_user = self.env["res.users"].create({
            "name": "Fictional Sales Proposal User",
            "login": "fictional-sales-proposal-%s" % uuid.uuid4().hex[:8],
            "company_id": self.company.id,
            "company_ids": [Command.set([self.company.id])],
            "group_ids": [Command.set([self.internal_group.id, self.ai_group.id, sales_group.id])],
        })
        with internal_mutation():
            session = self.env["ai.sales.session"].with_user(test_user).create({
                "name": "Fictional provider-proposal test",
                "user_id": test_user.id,
                "company_id": self.company.id,
            })
        message = "What was our confirmed order value one day ago?"
        candidate = classify_request(message)
        self.assertEqual(candidate.tool_name, "none")

        with patch.dict("os.environ", {"AGY_RUNTIME_ENABLED": "1", "AGY_ALLOWED_USER_IDS": str(test_user.id)}):
            result = ChatService(self.env(user=test_user), adapter=adapter).chat(
                session.id, message, request_id=str(uuid.uuid4())
            )

        assistant = result["messages"][-1]
        self.assertEqual(assistant["tool_name"], "get_confirmed_sales_total")
        self.assertEqual(assistant["intent"], "read_sales")
        self.assertEqual(assistant["is_error"], False)
        self.assertIn("one day ago", adapter.user_message)

    def test_create_preview_cancel_confirm_and_replay_protection(self):
        partner, product = self._fictional_buyer_and_product()
        with internal_mutation():
            session = self.env["ai.sales.session"].create({
                "name": "Fictional quotation test",
                "user_id": self.env.user.id,
                "company_id": self.company.id,
            })
        actions = QuotationActions(self.env)
        args = {
            "customer_query": partner.name,
            "items": [{"product_query": product.display_name, "quantity": 2.0}],
        }
        initial_count = self.env["sale.order"].search_count([("company_id", "=", self.company.id)])
        with patch.dict("os.environ", {"AI_ACTION_TOKEN_SECRET": "unit-test-action-secret-0123456789abcdef"}):
            cancelled = actions.prepare_create(session, str(uuid.uuid4()), args)
            self.assertEqual(cancelled["status"], "pending_confirmation")
            preview = cancelled["pending_action"]["preview"]
            self.assertEqual(preview["lines"][0]["quantity"], 2.0)
            self.assertEqual(preview["lines"][0]["unit_price"], 21.0)
            self.assertGreaterEqual(preview["amount_total"], preview["amount_untaxed"])
            self.assertEqual(
                self.env["sale.order"].search_count([("company_id", "=", self.company.id)]),
                initial_count,
                "Preview must not create a quotation.",
            )
            oversized_cancel = actions.cancel(
                session, cancelled["pending_action"]["id"], "x" * 129
            )
            self.assertEqual(oversized_cancel["status"], "invalid_request")
            cancel_result = actions.cancel(
                session, cancelled["pending_action"]["id"], cancelled["pending_action"]["token"]
            )
            self.assertEqual(cancel_result["status"], "cancelled")
            self.assertEqual(
                self.env["sale.order"].search_count([("company_id", "=", self.company.id)]),
                initial_count,
            )

            prepared = actions.prepare_create(session, str(uuid.uuid4()), args)
            confirmation = prepared["pending_action"]
            result = actions.confirm(session, confirmation["id"], confirmation["token"])
            self.assertEqual(result["status"], "executed")
            self.assertEqual(result["record"]["status"], "draft")
            self.assertEqual(
                self.env["sale.order"].search_count([("company_id", "=", self.company.id)]),
                initial_count + 1,
            )
            replay = actions.confirm(session, confirmation["id"], confirmation["token"])
            self.assertEqual(replay["status"], "invalid_request")
            self.assertEqual(
                self.env["sale.order"].search_count([("company_id", "=", self.company.id)]),
                initial_count + 1,
            )

    def test_modified_preview_is_rejected(self):
        partner, product = self._fictional_buyer_and_product()
        with internal_mutation():
            session = self.env["ai.sales.session"].create({
                "name": "Fictional tamper test",
                "user_id": self.env.user.id,
                "company_id": self.company.id,
            })
        args = {
            "customer_query": partner.name,
            "items": [{"product_query": product.display_name, "quantity": 1.0}],
        }
        initial_count = self.env["sale.order"].search_count([("company_id", "=", self.company.id)])
        with patch.dict("os.environ", {"AI_ACTION_TOKEN_SECRET": "unit-test-action-secret-0123456789abcdef"}):
            prepared = QuotationActions(self.env).prepare_create(session, str(uuid.uuid4()), args)
            confirmation = prepared["pending_action"]
            action = self.env["ai.sales.pending.action"].browse(confirmation["id"])
            with internal_mutation():
                action.write({"preview_json": json.dumps({"amount_total": 0})})
            result = QuotationActions(self.env).confirm(session, confirmation["id"], confirmation["token"])

        self.assertEqual(result["status"], "tampered")
        self.assertEqual(
            self.env["sale.order"].search_count([("company_id", "=", self.company.id)]),
            initial_count,
        )
