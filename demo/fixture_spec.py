"""Deterministic, entirely fictional Odoo Sales demo fixture specification.

The module has no Odoo dependency. Its integer-cent arithmetic is also the
independent expected-results source used by the seed script and unit tests.
"""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any


COMPANIES = {
    "east": {"name": "Demo East Company", "currency": "USD", "country_xmlid": "base.us"},
    "west": {"name": "Demo West Company", "currency": "EUR", "country_xmlid": "base.de"},
}

CUSTOMER_NAMES = [
    "ABC Enterprises",
    "Bluebird Labs",
    "Cedar & Stone",
    "Dawnlight Studio",
    "Evergreen Systems",
    "Fable Works",
    "Granite Peak Co.",
    "Harborline Group",
    "Indigo Orchard",
    "Juniper & Co.",
    "Keystone Atelier",
    "Lumen Field Supply",
    "Maple Circuit",
    "Northstar Workshop",
    "OpenSky Partners",
    "Pinecone Analytics",
    "Harbor Systems North",
    "Harbor Systems South",
    "Silverfern Design",
    "Trailhead Office",
]

PRODUCT_NAMES = [f"Product {chr(ord('A') + index)}" for index in range(26)] + [
    "Product AA",
    "Product AB",
    "Product AC",
    "Product AD",
]
PRODUCT_DISPLAY_NAMES = PRODUCT_NAMES.copy()
PRODUCT_DISPLAY_NAMES[1] = "Product B (Standard)"

# Prices are stored as integer cents to keep expected-value calculations exact.
PRODUCT_PRICE_CENTS = tuple(1_000 + index * 250 for index in range(len(PRODUCT_NAMES)))
CONFIRMED_ORDER_COUNT = 100
DRAFT_QUOTATION_COUNT = 30
SENT_QUOTATION_COUNT = 5
CANCELLED_QUOTATION_COUNT = 5


def _month_day(reference_day: date, months_back: int) -> date:
    month_index = reference_day.year * 12 + reference_day.month - 1 - months_back
    year, zero_based_month = divmod(month_index, 12)
    month = zero_based_month + 1
    return date(year, month, min(10, monthrange(year, month)[1]))


def confirmed_order_rows(reference_day: date) -> list[dict[str, Any]]:
    """Return exactly 100 fictional confirmed-order specifications."""
    rows: list[dict[str, Any]] = []
    for number in range(1, CONFIRMED_ORDER_COUNT + 1):
        company = "east" if number % 2 == 0 else "west"
        customer_index = ((number - 1) // 2) % len(CUSTOMER_NAMES)

        if number <= 5:
            order_day = reference_day - timedelta(days=1)
            product_index = 5 + number - 1
            quantity = 2
        elif number <= 25:
            month_start = reference_day.replace(day=1)
            order_day = month_start + timedelta(days=(number - 6) % reference_day.day)
            if number <= 15:
                product_index = (number - 6) // 2
                base_quantity = 100 - 10 * product_index
                quantity = base_quantity if company == "east" else base_quantity - 10
            else:
                product_index = 5 + (number - 16) // 2
                quantity = 1 + ((number - 16) // 2)
        else:
            order_day = _month_day(reference_day, 1 + number % 6)
            product_index = (number * 7) % len(PRODUCT_NAMES)
            quantity = 1 + (number % 8)

        uom_name, uom_ratio = ("Pack of 6", 6) if number == 25 else ("Units", 1)
        discount_percent = 10 if number in {1, 3} else 0
        tax_percent = 10 if number in {1, 2} else 0
        price_cents = PRODUCT_PRICE_CENTS[product_index] * uom_ratio
        untaxed_cents = price_cents * quantity
        untaxed_cents -= untaxed_cents * discount_percent // 100
        tax_cents = untaxed_cents * tax_percent // 100
        rows.append(
            {
                "xmlid": f"confirmed_order_{number:03d}",
                "company": company,
                "customer_index": customer_index,
                "product_index": product_index,
                "date": order_day,
                "quantity": quantity,
                "quantity_in_product_base_uom": quantity * uom_ratio,
                "unit_of_measure": uom_name,
                "unit_price_cents": price_cents,
                "discount_percent": discount_percent,
                "tax_percent": tax_percent,
                "amount_total_cents": untaxed_cents + tax_cents,
                "state": "sale",
            }
        )
    return rows


def quotation_rows(reference_day: date, state: str = "draft", count: int | None = None) -> list[dict[str, Any]]:
    """Return fictional pending quotation specifications for draft or sent state."""
    if state not in {"draft", "sent", "cancel"}:
        raise ValueError("Quotation state must be draft, sent, or cancel.")
    if count is None:
        count = {
            "draft": DRAFT_QUOTATION_COUNT,
            "sent": SENT_QUOTATION_COUNT,
            "cancel": CANCELLED_QUOTATION_COUNT,
        }[state]
    rows: list[dict[str, Any]] = []
    for number in range(1, count + 1):
        company = "east" if number % 2 == 0 else "west"
        product_index = (number + 9) % len(PRODUCT_NAMES)
        quantity = 1 + number % 5
        price_cents = PRODUCT_PRICE_CENTS[product_index]
        rows.append(
            {
                "xmlid": f"{state}_quotation_{number:03d}",
                "company": company,
                "customer_index": ((number - 1) // 2) % len(CUSTOMER_NAMES),
                "product_index": product_index,
                "date": reference_day - timedelta(days=number % 20),
                "quantity": quantity,
                "quantity_in_product_base_uom": quantity,
                "unit_of_measure": "Units",
                "unit_price_cents": price_cents,
                "discount_percent": 0,
                "tax_percent": 0,
                "amount_total_cents": price_cents * quantity,
                "state": state,
            }
        )
    return rows


def _order_total(rows: list[dict[str, Any]]) -> int:
    return sum(row["amount_total_cents"] for row in rows)


def _top_products(rows: list[dict[str, Any]], limit: int = 5) -> list[dict[str, Any]]:
    quantities: dict[int, int] = {}
    for row in rows:
        index = row["product_index"]
        quantities[index] = quantities.get(index, 0) + row["quantity_in_product_base_uom"]
    ranked = sorted(
        quantities.items(),
        key=lambda item: (-item[1], PRODUCT_NAMES[item[0]].casefold(), item[0]),
    )[:limit]
    return [
        {"product": PRODUCT_DISPLAY_NAMES[index], "quantity": quantity, "unit_of_measure": "Units"}
        for index, quantity in ranked
    ]


def expected_metrics(reference_day: date) -> dict[str, Any]:
    """Calculate expected report results without querying Odoo or SalesTools."""
    confirmed = confirmed_order_rows(reference_day)
    drafts = quotation_rows(reference_day, "draft")
    sent = quotation_rows(reference_day, "sent")
    cancelled = quotation_rows(reference_day, "cancel")
    month_start = reference_day.replace(day=1)
    metrics: dict[str, Any] = {
        "reference_date": reference_day.isoformat(),
        "fixture_counts": {
            "customers": len(CUSTOMER_NAMES),
            "products": len(PRODUCT_NAMES),
            "confirmed_orders": len(confirmed),
            "draft_quotations": len(drafts),
            "sent_quotations": len(sent),
            "cancelled_quotations": len(cancelled),
        },
        "companies": {},
    }

    for company_key, company in COMPANIES.items():
        yesterday_rows = [
            row for row in confirmed
            if row["company"] == company_key and row["date"] == reference_day - timedelta(days=1)
        ]
        month_rows = [
            row for row in confirmed
            if row["company"] == company_key and month_start <= row["date"] <= reference_day
        ]
        pending_rows = [
            row for row in drafts + sent if row["company"] == company_key
        ]
        customer_rows = [
            row for row in confirmed
            if row["company"] == company_key and row["customer_index"] == 0
        ]
        metrics["companies"][company_key] = {
            "name": company["name"],
            "currency": company["currency"],
            "yesterday_confirmed": {
                "order_count": len(yesterday_rows),
                "amount_total_cents": _order_total(yesterday_rows),
                "amount_total": _order_total(yesterday_rows) / 100,
            },
            "this_month_confirmed": {
                "order_count": len(month_rows),
                "top_products_by_quantity": _top_products(month_rows),
            },
            "pending_quotations": {
                "count": len(pending_rows),
                "draft_count": sum(row["state"] == "draft" for row in pending_rows),
                "sent_count": sum(row["state"] == "sent" for row in pending_rows),
            },
            "cancelled_quotations": sum(
                row["company"] == company_key for row in cancelled
            ),
            "abc_enterprises_confirmed_order_count": len(customer_rows),
        }
    return metrics
