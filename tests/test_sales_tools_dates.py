"""Small standard-library tests for Odoo-local date range conversion."""

import importlib.util
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace


PROJECT = Path(__file__).resolve().parents[1]
MODULE_FILE = PROJECT / "addons" / "ai_sales_agent" / "services" / "sales_tools.py"
SPEC = importlib.util.spec_from_file_location("sales_tools_under_test", MODULE_FILE)
SALES_TOOLS_MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SALES_TOOLS_MODULE)
SalesTools = SALES_TOOLS_MODULE.SalesTools


def make_tools(tz):
    env = SimpleNamespace(
        user=SimpleNamespace(tz=tz),
        company=SimpleNamespace(id=1, display_name="Fictional Co."),
    )
    return SalesTools(env)


class FakeRecordset:
    def __init__(self, records=()):
        self.records = list(records)
        self.ids = [record.id for record in self.records]

    def __len__(self):
        return len(self.records)

    def __getitem__(self, index):
        value = self.records[index]
        return FakeRecordset(value) if isinstance(index, slice) else value

    def __or__(self, other):
        by_id = {record.id: record for record in self.records}
        by_id.update({record.id: record for record in other.records})
        return FakeRecordset(by_id.values())

    def sorted(self, key):
        return FakeRecordset(sorted(self.records, key=key))

    def read(self, fields):
        return [{"id": record.id, **{field: record.values[field] for field in fields if field in record.values}}
                for record in self.records]


class FakeProduct:
    def __init__(self, product_id, values):
        self.id = product_id
        self.values = values
        self.display_name = values["display_name"]


class FakeProductModel:
    def __init__(self, variant):
        self.variant = variant
        self.search_calls = []

    def search(self, domain, **kwargs):
        self.search_calls.append((domain, kwargs))
        if any(
            isinstance(term, tuple) and term[0] == "product_template_attribute_value_ids"
            for term in domain
        ):
            return FakeRecordset([self.variant])
        return FakeRecordset()


class FakeEnv:
    def __init__(self, models, user, company):
        self.models = models
        self.user = user
        self.company = company

    def __getitem__(self, model_name):
        return self.models[model_name]


class FakeOrderModel:
    def __init__(self):
        self.search_domain = None

    def search(self, domain, **kwargs):
        self.search_domain = domain
        return FakeRecordset()


class TestSalesPeriodBounds(unittest.TestCase):
    def test_yesterday_uses_user_timezone_and_half_open_utc_range(self):
        tools = make_tools("Asia/Kolkata")
        now = datetime(2026, 12, 10, 5, 0, tzinfo=timezone.utc)

        result = tools._period_bounds("yesterday", now=now)

        self.assertEqual(result["start_date"], "2026-12-09")
        self.assertEqual(result["end_date"], "2026-12-09")
        self.assertEqual(result["start_utc"], datetime(2026, 12, 8, 18, 30))
        self.assertEqual(result["end_utc"], datetime(2026, 12, 9, 18, 30))

    def test_month_bounds_follow_local_calendar(self):
        tools = make_tools("Asia/Kolkata")
        now = datetime(2026, 12, 10, 5, 0, tzinfo=timezone.utc)

        result = tools._period_bounds("this_month", now=now)

        self.assertEqual((result["start_date"], result["end_date"]), ("2026-12-01", "2026-12-31"))
        self.assertEqual(result["start_utc"], datetime(2026, 11, 30, 18, 30))
        self.assertEqual(result["end_utc"], datetime(2026, 12, 31, 18, 30))

    def test_model_period_alias_matches_current_month(self):
        tools = make_tools("Asia/Kolkata")
        now = datetime(2026, 12, 10, 5, 0, tzinfo=timezone.utc)

        result = tools._period_bounds("current_month", now=now)

        self.assertEqual(result["period"], "this_month")
        self.assertEqual((result["start_date"], result["end_date"]), ("2026-12-01", "2026-12-31"))

    def test_all_time_has_no_date_cutoff(self):
        tools = make_tools("UTC")

        result = tools._period_bounds("all", now=datetime(2026, 12, 10, tzinfo=timezone.utc))

        self.assertEqual(result["period"], "all_time")
        self.assertIsNone(result["start_utc"])
        self.assertIsNone(result["end_utc"])

    def test_all_time_top_products_omits_date_predicates(self):
        user = SimpleNamespace(tz="UTC", id=7)
        company = SimpleNamespace(id=1, display_name="Fictional Co.")
        orders = FakeOrderModel()
        tools = SalesTools(FakeEnv({"sale.order": orders}, user, company))

        result = tools.top_selling_products(period="all_time")

        domain_fields = [term[0] for term in orders.search_domain if isinstance(term, tuple)]
        self.assertNotIn("date_order", domain_fields)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["period"]["period"], "all_time")

    def test_variant_attribute_search_uses_bounded_orm_any_domain(self):
        variant = FakeProduct(41, {
            "name": "Product A",
            "display_name": "Product A (Red)",
            "default_code": "",
            "active": True,
            "product_tmpl_id": [12, "Product A"],
            "uom_id": [1, "Units"],
            "lst_price": 100.0,
        })
        product_model = FakeProductModel(variant)
        env = FakeEnv({"product.product": product_model}, user=SimpleNamespace(tz="UTC"), company=SimpleNamespace(id=1))

        result = SalesTools(env).find_product("Product A Red", limit=5)

        self.assertEqual(result["status"], "found")
        self.assertEqual(result["record"]["display_name"], "Product A (Red)")
        self.assertEqual(len(product_model.search_calls), 3)
        attr_domain, kwargs = product_model.search_calls[-1]
        self.assertEqual(kwargs["limit"], 6)
        self.assertTrue(any(
            isinstance(term, tuple)
            and term[0] == "product_template_attribute_value_ids"
            and term[1] == "any"
            and term[2] == [("name", "ilike", "Red")]
            for term in attr_domain
        ))

    def test_dst_change_produces_a_23_hour_local_day(self):
        tools = make_tools("America/New_York")
        now = datetime(2026, 3, 9, 5, 0, tzinfo=timezone.utc)

        result = tools._period_bounds("yesterday", now=now)

        self.assertEqual(result["start_date"], "2026-03-08")
        self.assertEqual(result["start_utc"], datetime(2026, 3, 8, 5, 0))
        self.assertEqual(result["end_utc"], datetime(2026, 3, 9, 4, 0))

    def test_custom_date_range_end_is_inclusive(self):
        tools = make_tools("UTC")

        result = tools._period_bounds("custom", "2026-01-01", "2026-01-02")

        self.assertEqual(result["start_utc"], datetime(2026, 1, 1, 0, 0))
        self.assertEqual(result["end_utc"], datetime(2026, 1, 3, 0, 0))

    def test_custom_range_cannot_exceed_366_days(self):
        tools = make_tools("UTC")

        with self.assertRaises(ValueError):
            tools._period_bounds("custom", "2025-01-01", "2026-01-02")

    def test_unknown_timezone_is_rejected(self):
        tools = make_tools("Not/A_Real_Timezone")

        with self.assertRaises(ValueError):
            tools._period_bounds("yesterday")


if __name__ == "__main__":
    unittest.main()
