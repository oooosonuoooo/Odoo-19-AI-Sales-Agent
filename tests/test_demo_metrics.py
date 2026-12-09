"""Pure-Python checks for the fictional demo fixture and expected calculator."""

from datetime import date

from demo.fixture_spec import (
    CONFIRMED_ORDER_COUNT,
    CUSTOMER_NAMES,
    DRAFT_QUOTATION_COUNT,
    PRODUCT_NAMES,
    SENT_QUOTATION_COUNT,
    confirmed_order_rows,
    expected_metrics,
    quotation_rows,
)


def test_fixture_cardinality_and_stable_references():
    reference_day = date(2026, 12, 9)
    confirmed_first = confirmed_order_rows(reference_day)
    confirmed_second = confirmed_order_rows(reference_day)

    assert len(CUSTOMER_NAMES) == 20
    assert len(set(CUSTOMER_NAMES)) == 20
    assert len(PRODUCT_NAMES) == 30
    assert len(set(PRODUCT_NAMES)) == 30
    assert len(confirmed_first) == CONFIRMED_ORDER_COUNT == 100
    assert len({row["xmlid"] for row in confirmed_first}) == 100
    assert confirmed_first == confirmed_second
    assert len(quotation_rows(reference_day, "draft")) == DRAFT_QUOTATION_COUNT == 30
    assert len(quotation_rows(reference_day, "sent")) == SENT_QUOTATION_COUNT == 5
    assert len(quotation_rows(reference_day, "cancel")) == 5


def test_expected_company_metrics_are_currency_separated_and_ranked():
    metrics = expected_metrics(date(2026, 12, 9))

    east = metrics["companies"]["east"]
    west = metrics["companies"]["west"]
    assert east["currency"] == "USD"
    assert west["currency"] == "EUR"
    assert east["yesterday_confirmed"]["order_count"] == 3
    assert west["yesterday_confirmed"]["order_count"] == 4
    assert east["this_month_confirmed"]["order_count"] == 12
    assert west["this_month_confirmed"]["order_count"] == 13
    assert east["pending_quotations"] == {"count": 17, "draft_count": 15, "sent_count": 2}
    assert west["pending_quotations"] == {"count": 18, "draft_count": 15, "sent_count": 3}
    assert east["abc_enterprises_confirmed_order_count"] > 0
    assert west["abc_enterprises_confirmed_order_count"] > 0
    assert [row["product"] for row in east["this_month_confirmed"]["top_products_by_quantity"]] == [
        "Product A", "Product B (Standard)", "Product C", "Product D", "Product E"
    ]
    assert [row["quantity"] for row in east["this_month_confirmed"]["top_products_by_quantity"]] == [
        100, 90, 80, 70, 60
    ]
    assert [row["quantity"] for row in west["this_month_confirmed"]["top_products_by_quantity"]] == [
        90, 80, 70, 60, 50
    ]
    converted_line = confirmed_order_rows(date(2026, 12, 9))[24]
    assert converted_line["unit_of_measure"] == "Pack of 6"
    assert converted_line["quantity_in_product_base_uom"] == 30
    assert confirmed_order_rows(date(2026, 12, 9))[0]["discount_percent"] == 10
    assert confirmed_order_rows(date(2026, 12, 9))[0]["tax_percent"] == 10
    assert len([name for name in CUSTOMER_NAMES if name.startswith("Harbor Systems ")]) == 2


def test_month_boundaries_keep_yesterday_orders_out_on_first_day():
    metrics = expected_metrics(date(2027, 1, 1))

    assert metrics["companies"]["east"]["this_month_confirmed"]["order_count"] == 10
    assert metrics["companies"]["west"]["this_month_confirmed"]["order_count"] == 10
    assert metrics["companies"]["east"]["yesterday_confirmed"]["order_count"] == 2
    assert metrics["companies"]["west"]["yesterday_confirmed"]["order_count"] == 3
