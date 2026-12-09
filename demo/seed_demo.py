"""Seed fictional Sales records from an Odoo 19 shell.

Run with the project docs command after the ai_sales_agent addon is installed.
This script uses Odoo ORM only. It never reads, replaces, or exports real data.
"""

from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from odoo import Command, fields

sys.path.insert(0, os.environ.get("AI_SALES_DEMO_PATH", "/mnt/demo"))
from fixture_spec import (  # noqa: E402
    COMPANIES,
    CUSTOMER_NAMES,
    PRODUCT_NAMES,
    PRODUCT_PRICE_CENTS,
    confirmed_order_rows,
    expected_metrics,
    quotation_rows,
)


DEMO_MODULE = "ai_sales_agent_demo"
REFERENCE_TIMEZONE = ZoneInfo("Asia/Kolkata")


def _external_record(env, model_name: str, xmlid_name: str):
    external_id = env["ir.model.data"].search(
        [("module", "=", DEMO_MODULE), ("name", "=", xmlid_name)],
        limit=1,
    )
    if not external_id:
        return env[model_name].browse()
    return env[model_name].browse(external_id.res_id).exists()


def _upsert(env, model_name: str, xmlid_name: str, values: dict):
    record = _external_record(env, model_name, xmlid_name)
    if record:
        record.write(values)
        return record
    record = env[model_name].create(values)
    env["ir.model.data"].create(
        {
            "module": DEMO_MODULE,
            "name": xmlid_name,
            "model": model_name,
            "res_id": record.id,
            "noupdate": True,
        }
    )
    return record


def _upsert_company(env, key: str, name: str, currency):
    """Reuse an interrupted first-run company before creating a duplicate."""
    xmlid_name = f"company_{key}"
    company = _external_record(env, "res.company", xmlid_name)
    if company:
        company.write({"name": name, "currency_id": currency.id})
        return company

    # Odoo can commit while it auto-installs a country localization module.
    # A previous interrupted run may therefore leave the company row without
    # its external ID. Only adopt the exact reserved fixture name.
    company = env["res.company"].search([("name", "=", name)], limit=1)
    if company:
        env["ir.model.data"].create(
            {
                "module": DEMO_MODULE,
                "name": xmlid_name,
                "model": "res.company",
                "res_id": company.id,
                "noupdate": True,
            }
        )
        company.write({"currency_id": currency.id})
        return company

    return _upsert(
        env,
        "res.company",
        xmlid_name,
        {"name": name, "currency_id": currency.id},
    )


def _set_order_line(order, product, row, unit_of_measure, tax):
    values = {
        "product_id": product.id,
        "product_uom_id": unit_of_measure.id,
        "product_uom_qty": row["quantity"],
        "price_unit": row["unit_price_cents"] / 100,
        "discount": row["discount_percent"],
        "tax_ids": [Command.set(tax.ids)],
    }
    lines = order.order_line.filtered(lambda line: not line.display_type)
    if lines:
        primary = lines[:1]
        line = primary
        matches = (
            line.product_id == product
            and line.product_uom_id == unit_of_measure
            and math.isclose(line.product_uom_qty, values["product_uom_qty"], abs_tol=1e-8)
            and math.isclose(line.price_unit, values["price_unit"], abs_tol=1e-8)
            and math.isclose(line.discount, values["discount"], abs_tol=1e-8)
            and line.tax_ids.ids == tax.ids
        )
        if not matches:
            primary.write(values)
        (lines - primary).unlink()
    else:
        order.write({"order_line": [Command.create(values)]})


def _as_odoo_utc(day):
    # Noon UTC remains on the same calendar date for the demo user's IST zone.
    aware = datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc)
    return fields.Datetime.to_string(aware.replace(tzinfo=None))


def seed_demo(env) -> dict:
    reference_day = datetime.now(timezone.utc).astimezone(REFERENCE_TIMEZONE).date()
    usd = env.ref("base.USD")
    eur = env.ref("base.EUR")

    companies = {}
    for key, spec in COMPANIES.items():
        currency = usd if spec["currency"] == "USD" else eur
        companies[key] = _upsert_company(env, key, spec["name"], currency)

    # Store stable fixture IDs before assigning countries. Company country
    # changes can trigger localization installs and commit the current cursor.
    for key, spec in COMPANIES.items():
        companies[key].write({"country_id": env.ref(spec["country_xmlid"]).id})

    # Give the local database administrator access to both fixture companies.
    admin = env.user
    all_company_ids = {company.id for company in companies.values()}
    missing_company_ids = all_company_ids - set(admin.company_ids.ids)
    if missing_company_ids:
        admin.write({"company_ids": [Command.link(company_id) for company_id in sorted(missing_company_ids)]})

    sale_group = env.ref("sales_team.group_sale_salesman")
    internal_group = env.ref("base.group_user")
    assistant_group = env.ref(
        "ai_sales_agent.group_ai_sales_agent_user", raise_if_not_found=False
    )
    salesperson_group_ids = [internal_group.id, sale_group.id]
    if assistant_group:
        # Keep AI access independent from the user's explicitly assigned Sales role.
        salesperson_group_ids.append(assistant_group.id)
    sales_users = {}
    for key, company in companies.items():
        login = f"demo.{key}.sales@example.invalid"
        salesperson_partner = _upsert(
            env,
            "res.partner",
            f"salesperson_partner_{key}",
            {
                "name": f"Demo {key.title()} Salesperson",
                "email": login,
                "company_id": False,
                "customer_rank": 0,
                "supplier_rank": 0,
            },
        )
        sales_users[key] = _upsert(
            env,
            "res.users",
            f"salesperson_user_{key}",
            {
                "name": f"Demo {key.title()} Salesperson",
                "login": login,
                "email": login,
                "partner_id": salesperson_partner.id,
                "company_id": company.id,
                "company_ids": [Command.set([company.id])],
                "group_ids": [Command.set(salesperson_group_ids)],
                "tz": "Asia/Kolkata",
            },
        )

    customers = []
    for index, name in enumerate(CUSTOMER_NAMES):
        customers.append(
            _upsert(
                env,
                "res.partner",
                f"customer_{index + 1:02d}",
                {
                    "name": name,
                    "company_type": "company",
                    "is_company": True,
                    "email": f"accounts{index + 1:02d}@example.invalid",
                    "company_id": False,
                    "customer_rank": 1,
                    "supplier_rank": 0,
                },
            )
        )

    unit = env.ref("uom.product_uom_unit")
    pack_of_six = env.ref("uom.product_uom_pack_6")
    finish_attribute = _upsert(
        env,
        "product.attribute",
        "attribute_demo_finish",
        {"name": "Demo Finish", "create_variant": "always"},
    )
    standard_value = _upsert(
        env,
        "product.attribute.value",
        "attribute_value_standard",
        {"name": "Standard", "attribute_id": finish_attribute.id, "sequence": 1},
    )
    premium_value = _upsert(
        env,
        "product.attribute.value",
        "attribute_value_premium",
        {"name": "Premium", "attribute_id": finish_attribute.id, "sequence": 2},
    )

    products = []
    product_templates = []
    all_product_variants = []
    for index, name in enumerate(PRODUCT_NAMES):
        template = _upsert(
            env,
            "product.template",
            f"product_template_{index + 1:02d}",
            {
                "name": name,
                "type": "consu",
                "sale_ok": True,
                "purchase_ok": False,
                "list_price": PRODUCT_PRICE_CENTS[index] / 100,
                "company_id": False,
                "uom_id": unit.id,
                "taxes_id": [Command.clear()],
            },
        )
        if index == 9:
            template.write({"uom_ids": [Command.set([pack_of_six.id])]})
        if index == 1:
            attribute_line = template.attribute_line_ids.filtered(
                lambda line: line.attribute_id == finish_attribute
            )
            line_values = {
                "attribute_id": finish_attribute.id,
                "value_ids": [Command.set([standard_value.id, premium_value.id])],
            }
            if attribute_line:
                attribute_line.write({"value_ids": line_values["value_ids"]})
            else:
                template.write({"attribute_line_ids": [Command.create(line_values)]})
            template._create_variant_ids()
            product = template.product_variant_ids.filtered(
                lambda variant: standard_value
                in variant.product_template_attribute_value_ids.product_attribute_value_id
            )[:1]
        else:
            product = template.product_variant_id
        template.product_variant_ids.write({"taxes_id": [Command.clear()]})
        product_templates.append(template)
        all_product_variants.extend(template.product_variant_ids)
        products.append(product)

    pricelists = {}
    sales_taxes = {}
    for key, company in companies.items():
        currency = company.currency_id
        pricelist = env["product.pricelist"].with_company(company).search(
            [("company_id", "=", company.id), ("currency_id", "=", currency.id)],
            limit=1,
        )
        if not pricelist:
            pricelist = _upsert(
                env,
                "product.pricelist",
                f"pricelist_{key}",
                {
                    "name": f"{company.name} {currency.name}",
                    "currency_id": currency.id,
                    "company_id": company.id,
                },
            )
        pricelists[key] = pricelist
        tax_group = _upsert(
            env,
            "account.tax.group",
            f"sales_tax_group_{key}",
            {"name": f"Demo {company.name} Taxes", "company_id": company.id},
        )
        sales_taxes[key] = _upsert(
            env,
            "account.tax",
            f"sales_tax_10_percent_{key}",
            {
                "name": "Demo 10% Sales Tax",
                "type_tax_use": "sale",
                "amount_type": "percent",
                "amount": 10.0,
                "company_id": company.id,
                "tax_group_id": tax_group.id,
                "price_include_override": "tax_excluded",
            },
        )

    confirmed_rows = confirmed_order_rows(reference_day)
    draft_rows = quotation_rows(reference_day, "draft")
    sent_rows = quotation_rows(reference_day, "sent")
    cancelled_rows = quotation_rows(reference_day, "cancel")
    pending_rows = draft_rows + sent_rows
    order_rows = confirmed_rows + pending_rows + cancelled_rows
    for row in order_rows:
        key = row["company"]
        company = companies[key]
        product = products[row["product_index"]]
        customer = customers[row["customer_index"]]
        salesperson = sales_users[key]
        order_model = env["sale.order"].with_company(company)
        line_uom = pack_of_six if row["unit_of_measure"] == "Pack of 6" else unit
        tax = sales_taxes[key] if row["tax_percent"] else env["account.tax"]
        order = _external_record(env, "sale.order", row["xmlid"])
        values = {
            "company_id": company.id,
            "partner_id": customer.id,
            "user_id": salesperson.id,
            "pricelist_id": pricelists[key].id,
            "date_order": _as_odoo_utc(row["date"]),
            "order_line": [],
        }
        if order:
            order = order_model.browse(order.id)
            # Confirmed orders reject price-list changes even when the value
            # is unchanged. Stable fixture IDs mean only their date is refreshed.
            order.write({"date_order": values["date_order"]})
        else:
            order = order_model.create(values)

        if order.state == "cancel" and row["state"] in {"sale", "draft", "sent"}:
            order.action_draft()
        if row["state"] == "sale" and order.state not in {"sale", "draft", "sent"}:
            raise RuntimeError(f"Seed order {row['xmlid']} is in an unsupported state.")
        if row["state"] in {"draft", "sent"} and order.state == "sale":
            raise RuntimeError(f"Seed quotation {row['xmlid']} was unexpectedly confirmed.")
        if not (row["state"] == "cancel" and order.state == "cancel"):
            _set_order_line(order, product, row, line_uom, tax)

        if row["state"] == "sale":
            if order.state in {"draft", "sent"}:
                order.action_confirm()
            order.write({"date_order": _as_odoo_utc(row["date"])})
        elif row["state"] == "sent":
            if order.state == "draft":
                order.action_quotation_sent()
        elif row["state"] == "cancel":
            if order.state in {"draft", "sent"}:
                order.action_cancel()
        elif order.state != "draft":
            raise RuntimeError(f"Seed quotation {row['xmlid']} unexpectedly left draft state.")

        if not _external_record(env, "sale.order", row["xmlid"]):
            env["ir.model.data"].create(
                {
                    "module": DEMO_MODULE,
                    "name": row["xmlid"],
                    "model": "sale.order",
                    "res_id": order.id,
                    "noupdate": True,
                }
            )
    env.flush_all()
    all_order_names = [row["xmlid"] for row in order_rows]
    actual_order_ids = [
        record.id for record in (
            _external_record(env, "sale.order", name) for name in all_order_names
        ) if record
    ]
    actual_company_ids = [company.id for company in companies.values()]
    actual_sales_user_ids = [user.id for user in sales_users.values()]
    actual_customer_ids = [
        _external_record(env, "res.partner", f"customer_{index + 1:02d}").id
        for index in range(len(CUSTOMER_NAMES))
    ]
    actual_template_ids = [template.id for template in product_templates]
    actual_variant_ids = [variant.id for variant in all_product_variants]
    actual_fixture_counts = {
        "companies": env["res.company"].search_count([("id", "in", actual_company_ids)]),
        "sales_users": env["res.users"].search_count([("id", "in", actual_sales_user_ids)]),
        "customers": env["res.partner"].search_count([("id", "in", actual_customer_ids)]),
        "product_templates": env["product.template"].search_count([("id", "in", actual_template_ids)]),
        "product_variants": env["product.product"].search_count([("id", "in", actual_variant_ids)]),
        "confirmed_orders": env["sale.order"].search_count(
            [("id", "in", actual_order_ids), ("state", "=", "sale")]
        ),
        "draft_quotations": env["sale.order"].search_count(
            [("id", "in", actual_order_ids), ("state", "=", "draft")]
        ),
        "sent_quotations": env["sale.order"].search_count(
            [("id", "in", actual_order_ids), ("state", "=", "sent")]
        ),
        "cancelled_quotations": env["sale.order"].search_count(
            [("id", "in", actual_order_ids), ("state", "=", "cancel")]
        ),
    }
    result = {
        "status": "seeded",
        "reference_date": reference_day.isoformat(),
        "actual_fixture_counts": actual_fixture_counts,
        "expected_metrics": expected_metrics(reference_day),
    }
    return result


seed_result = seed_demo(env)
env.cr.commit()
print(json.dumps(seed_result, indent=2, sort_keys=True))
