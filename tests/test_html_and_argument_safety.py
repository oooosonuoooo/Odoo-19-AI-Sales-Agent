"""Pure helper tests for output encoding and typed record/tool arguments."""

import importlib.util
from pathlib import Path
import sys
import unittest


PROJECT = Path(__file__).resolve().parents[1]
MODULE_FILE = PROJECT / "addons" / "ai_sales_agent" / "services" / "security.py"
SPEC = importlib.util.spec_from_file_location("html_argument_safety_under_test", MODULE_FILE)
SECURITY = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = SECURITY
SPEC.loader.exec_module(SECURITY)


class OutputAndArgumentSafetyTests(unittest.TestCase):
    def test_html_text_is_escaped(self):
        text = '<script>alert("x")</script> & customer'

        escaped = SECURITY.escape_html_text(text)

        self.assertEqual(escaped, "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; customer")

    def test_record_urls_allow_only_fixed_odoo_models(self):
        self.assertEqual(
            SECURITY.safe_record_url("sale.order", 12),
            "/web#id=12&model=sale.order&view_type=form",
        )
        with self.assertRaises(ValueError):
            SECURITY.safe_record_url("javascript:alert(1)", 12)

    def test_record_ids_reject_bool_float_string_and_nonpositive_values(self):
        for value in (True, False, 1.0, "1", 0, -1):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    SECURITY.validate_positive_int(value)

    def test_quantities_reject_boolean_and_out_of_range_numbers(self):
        for value in (True, False, 0, -1, 100001, float("inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    SECURITY.validate_positive_float(value)

    def test_canonical_payload_hash_is_order_independent(self):
        first = {"customer_id": 12, "quantity": 5}
        second = {"quantity": 5, "customer_id": 12}

        self.assertEqual(SECURITY.canonical_json_hash(first), SECURITY.canonical_json_hash(second))


if __name__ == "__main__":
    unittest.main()
