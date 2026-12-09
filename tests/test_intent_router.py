"""Privacy masking and model proposal validation tests."""

import importlib.util
from pathlib import Path
import sys
import unittest


PROJECT = Path(__file__).resolve().parents[1]
MODULE_FILE = PROJECT / "addons" / "ai_sales_agent" / "services" / "intent_router.py"
SPEC = importlib.util.spec_from_file_location("intent_router_under_test", MODULE_FILE)
INTENT_ROUTER = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = INTENT_ROUTER
SPEC.loader.exec_module(INTENT_ROUTER)
class IntentRouterTests(unittest.TestCase):
    def test_yesterday_total_passes_natural_language_for_provider_classification(self):
        result = INTENT_ROUTER.classify_request("What was yesterday's confirmed sales order value?")

        self.assertEqual(result.tool_name, "get_confirmed_sales_total")
        self.assertEqual(result.args, {"period": "yesterday"})
        self.assertIn("yesterday's", result.safe_prompt.casefold())
        self.assertNotIn("Expected allowlisted tool", result.safe_prompt)

    def test_month_orders_and_my_top_products(self):
        orders = INTENT_ROUTER.classify_request("Show me this month's confirmed sales orders.")
        products = INTENT_ROUTER.classify_request("What are my top five selling products this month by quantity?")

        self.assertEqual(orders.args["period"], "this_month")
        self.assertEqual(products.args, {"period": "this_month", "limit": 5, "mine_only": True})

    def test_pending_quotations(self):
        result = INTENT_ROUTER.classify_request("Show me all pending quotations.")
        self.assertEqual(result.tool_name, "list_pending_quotations")

    def test_quotation_knowledge_topics_are_static(self):
        create = INTENT_ROUTER.classify_request("How do I create a quotation in Odoo?")
        difference = INTENT_ROUTER.classify_request("What is the difference between a quotation and a confirmed sales order?")

        self.assertEqual(create.args["query"], "quotation_creation")
        self.assertEqual(difference.args["query"], "quotation_vs_confirmed_order")

    def test_create_quote_masks_entities_but_keeps_user_intent_and_quantity(self):
        result = INTENT_ROUTER.classify_request("Create a quotation for ABC Enterprises with 10 units of Product A.")

        self.assertEqual(result.tool_name, "prepare_quotation_creation")
        self.assertEqual(result.args["customer_query"], "ABC Enterprises")
        self.assertEqual(result.args["items"][0]["quantity"], 10.0)
        self.assertNotIn("ABC Enterprises", result.safe_prompt)
        self.assertNotIn("Product A", result.safe_prompt)
        self.assertIn("Create a quotation for [CUSTOMER_1] with 10 units of [PRODUCT_1]", result.safe_prompt)
        self.assertEqual(result.entity_slots["[CUSTOMER_1]"], {"kind": "CUSTOMER", "value": "ABC Enterprises"})
        self.assertEqual(result.entity_slots["[PRODUCT_1]"], {"kind": "PRODUCT", "value": "Product A"})

    def test_update_draft_line_extracts_quantity_without_egress(self):
        result = INTENT_ROUTER.classify_request("Add five units of Product B to a selected draft quotation.")

        self.assertEqual(result.tool_name, "prepare_quotation_line_update")
        self.assertEqual(result.args["quantity"], 5.0)
        self.assertEqual(result.args["product_query"], "Product B")
        self.assertEqual(result.args["quotation_query"], "")
        self.assertNotIn("Product B", result.safe_prompt)
        self.assertIn("Add five units of [PRODUCT_1]", result.safe_prompt)
        self.assertIn("[PRODUCT_1]", result.entity_slots)

    def test_sensitive_details_in_free_text_are_redacted(self):
        result = INTENT_ROUTER.classify_request(
            "How do I create a quotation for Acme Industries? Contact: user@example.test, API key=abc12345."
        )

        self.assertNotIn("Acme Industries", result.safe_prompt)
        self.assertNotIn("user@example.test", result.safe_prompt)
        self.assertNotIn("abc12345", result.safe_prompt)
        self.assertIn("[EMAIL]", result.safe_prompt)
        self.assertIn("[REDACTED_SECRET]", result.safe_prompt)

    def test_model_proposal_is_authoritative_but_aliases_are_resolved_locally(self):
        candidate = INTENT_ROUTER.classify_request(
            "Create a quotation for ABC Enterprises with 10 units of Product A."
        )
        route = INTENT_ROUTER.validate_model_proposal(candidate, {
            "intent": "create_quotation",
            "tool_name": "prepare_quotation_creation",
            "arguments": {
                "customer_query": "[CUSTOMER_1]",
                "items": [{"product_query": "[PRODUCT_1]", "quantity": 10}],
            },
        })

        self.assertEqual(route.intent, "create_quotation")
        self.assertEqual(route.tool_name, "prepare_quotation_creation")
        self.assertEqual(route.args["customer_query"], "ABC Enterprises")
        self.assertEqual(route.args["items"][0], {"product_query": "Product A", "quantity": 10.0})

    def test_model_cannot_invent_raw_entity_or_change_requested_quantity(self):
        candidate = INTENT_ROUTER.classify_request(
            "Create a quotation for ABC Enterprises with 10 units of Product A."
        )
        invalid_args = (
            {"customer_query": "Fictional Buyer", "items": [{"product_query": "[PRODUCT_1]", "quantity": 10}]},
            {"customer_query": "[CUSTOMER_1]", "items": [{"product_query": "[PRODUCT_1]", "quantity": 11}]},
        )
        for arguments in invalid_args:
            with self.assertRaises(ValueError):
                INTENT_ROUTER.validate_model_proposal(candidate, {
                    "intent": "create_quotation", "tool_name": "prepare_quotation_creation", "arguments": arguments,
                })

    def test_provider_can_choose_a_different_valid_route_than_local_candidate(self):
        candidate = INTENT_ROUTER.classify_request("What was yesterday's confirmed sales order value?")
        route = INTENT_ROUTER.validate_model_proposal(candidate, {
            "intent": "knowledge_qa",
            "tool_name": "retrieve_sales_knowledge",
            "arguments": {"query": "quotation_vs_confirmed_order"},
        })

        self.assertEqual(route.tool_name, "retrieve_sales_knowledge")
        self.assertEqual(route.response_kind, "knowledge_difference")

    def test_model_can_choose_clarification_without_dispatching_candidate_action(self):
        candidate = INTENT_ROUTER.classify_request(
            "Create a quotation for ABC Enterprises with 10 units of Product A."
        )
        route = INTENT_ROUTER.validate_model_proposal(candidate, {
            "intent": "clarify", "tool_name": "none", "clarification_needed": True, "arguments": {},
        })

        self.assertEqual(route.response_kind, "clarification")
        self.assertEqual(route.tool_name, "none")

    def test_last_created_quote_requires_session_context(self):
        no_session = INTENT_ROUTER.classify_request("Show me details of the quotation you just created.")
        with_session = INTENT_ROUTER.classify_request(
            "Show me details of the quotation you just created.", has_last_quotation=True
        )

        self.assertEqual(no_session.tool_name, "none")
        self.assertEqual(with_session.args, {"use_last_created": True})

    def test_clarification_resumes_only_known_choices(self):
        increment = INTENT_ROUTER.classify_request("Increase the existing line", has_pending_clarification=True)
        separate = INTENT_ROUTER.classify_request("Please use a separate line", has_pending_clarification=True)
        unknown = INTENT_ROUTER.classify_request("Maybe", has_pending_clarification=True)

        self.assertEqual(increment.args["line_mode"], "increment")
        self.assertEqual(separate.args["line_mode"], "new_line")
        self.assertEqual(unknown.response_kind, "clarification")


if __name__ == "__main__":
    unittest.main()
