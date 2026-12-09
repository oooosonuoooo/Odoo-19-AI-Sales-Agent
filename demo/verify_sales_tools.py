"""Compare SalesTools output with the independent demo fixture calculator.

Run from the Odoo shell using the command documented in demo/README.md. The
checks use each seeded salesperson's ordinary Odoo environment and read only.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from odoo.api import Environment


sys.path.insert(0, os.environ.get("AI_SALES_DEMO_PATH", "/mnt/demo"))
from fixture_spec import PRODUCT_NAMES, confirmed_order_rows, expected_metrics  # noqa: E402


sales_tools_path = "/mnt/extra-addons/ai_sales_agent/services/sales_tools.py"
sales_tools_spec = importlib.util.spec_from_file_location("sales_tools_seed_verification", sales_tools_path)
sales_tools_module = importlib.util.module_from_spec(sales_tools_spec)
sales_tools_spec.loader.exec_module(sales_tools_module)
SalesTools = sales_tools_module.SalesTools


def _assert_equal(actual, expected, label):
    if actual != expected:
        raise AssertionError(f"{label}: expected {expected!r}, got {actual!r}")


reference_day = datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Kolkata")).date()
expected = expected_metrics(reference_day)
company_results = {}
customer = env["res.partner"].search([("name", "=", "ABC Enterprises")], limit=1)
if not customer:
    raise AssertionError("The seeded ABC Enterprises customer is missing.")
month_start = reference_day.replace(day=1)
product_j_index = PRODUCT_NAMES.index("Product J")

for company_key in ("east", "west"):
    company = env.ref(f"ai_sales_agent_demo.company_{company_key}")
    user = env.ref(f"ai_sales_agent_demo.salesperson_user_{company_key}")
    _assert_equal(user.company_id.id, company.id, f"{company_key} salesperson primary company")
    _assert_equal(sorted(user.company_ids.ids), [company.id], f"{company_key} salesperson allowed companies")
    if not user.has_group("sales_team.group_sale_salesman"):
        raise AssertionError(f"{company_key} salesperson lacks the standard Salesperson group.")
    if not user.has_group("ai_sales_agent.group_ai_sales_agent_user"):
        raise AssertionError(f"{company_key} salesperson lacks the AI Sales Agent group.")
    user_env = Environment(env.cr, user.id, {"allowed_company_ids": [company.id]})
    foreign_order = user_env["sale.order"].search([("company_id", "!=", company.id)], limit=1)
    _assert_equal(bool(foreign_order), False, f"{company_key} foreign-company order visibility")
    tools = SalesTools(user_env)
    expected_company = expected["companies"][company_key]

    yesterday = tools.confirmed_sales_total("yesterday")
    _assert_equal(len(yesterday["currencies"]), 1, f"{company_key} yesterday currency count")
    currency_row = yesterday["currencies"][0]
    _assert_equal(currency_row["currency_code"], expected_company["currency"], f"{company_key} currency")
    _assert_equal(round(currency_row["amount_total"] * 100), expected_company["yesterday_confirmed"]["amount_total_cents"], f"{company_key} yesterday total cents")
    _assert_equal(currency_row["order_count"], expected_company["yesterday_confirmed"]["order_count"], f"{company_key} yesterday order count")

    month_orders = tools.list_confirmed_sales_orders(period="this_month", limit=100)
    _assert_equal(len(month_orders["records"]), expected_company["this_month_confirmed"]["order_count"], f"{company_key} month order count")
    if any(record["status"] != "sale" for record in month_orders["records"]):
        raise AssertionError(f"{company_key} month report returned a non-confirmed order.")

    pending = tools.list_pending_quotations(limit=100)
    _assert_equal(len(pending["records"]), expected_company["pending_quotations"]["count"], f"{company_key} pending count")
    if any(record["status"] not in {"draft", "sent"} for record in pending["records"]):
        raise AssertionError(f"{company_key} pending report returned a non-pending order.")

    top_products = tools.top_selling_products(period="this_month", limit=5, mine_only=True)
    actual_top = [
        {
            "product": record["product"],
            "quantity": round(record["quantity"]),
            "unit_of_measure": record["unit_of_measure"],
        }
        for record in top_products["records"]
    ]
    _assert_equal(actual_top, expected_company["this_month_confirmed"]["top_products_by_quantity"], f"{company_key} top products")

    expanded_top = tools.top_selling_products(period="this_month", limit=20, mine_only=True)
    _assert_equal(expanded_top["status"], "ok", f"{company_key} expanded product ranking status")
    product_j = [row for row in expanded_top["records"] if row["product"] == "Product J"]
    _assert_equal(len(product_j), 1, f"{company_key} Product J ranking count")
    expected_product_j_quantity = sum(
        row["quantity_in_product_base_uom"]
        for row in confirmed_order_rows(reference_day)
        if row["company"] == company_key
        and row["product_index"] == product_j_index
        and month_start <= row["date"] <= reference_day
    )
    _assert_equal(round(product_j[0]["quantity"]), expected_product_j_quantity, f"{company_key} Product J normalized quantity")
    _assert_equal(product_j[0]["unit_of_measure"], "Units", f"{company_key} Product J base UoM")

    customer_orders = tools.customer_sales_orders(customer.id, limit=100)
    _assert_equal(len(customer_orders["records"]), expected_company["abc_enterprises_confirmed_order_count"], f"{company_key} ABC Enterprises orders")

    ambiguous_customer = tools.find_customer("Harbor Systems")
    _assert_equal(ambiguous_customer["status"], "clarification_required", f"{company_key} ambiguous customer")
    _assert_equal(len(ambiguous_customer["matches"]), 2, f"{company_key} ambiguous customer match count")

    ambiguous_product = tools.find_product("Product B", sale_only=True)
    _assert_equal(ambiguous_product["status"], "clarification_required", f"{company_key} ambiguous Product B")
    _assert_equal(len(ambiguous_product["matches"]), 2, f"{company_key} Product B variant count")

    company_results[company_key] = {
        "yesterday_currencies": yesterday["currencies"],
        "this_month_order_count": len(month_orders["records"]),
        "pending_quotation_count": len(pending["records"]),
        "top_products": actual_top,
        "product_j_normalized_quantity": round(product_j[0]["quantity"]),
        "product_j_base_uom": product_j[0]["unit_of_measure"],
        "abc_order_count": len(customer_orders["records"]),
        "ambiguous_customer_status": ambiguous_customer["status"],
        "ambiguous_product_status": ambiguous_product["status"],
    }

env.cr.rollback()
print(json.dumps({"status": "passed", "reference_date": reference_day.isoformat(), "companies": company_results}, indent=2, sort_keys=True))
