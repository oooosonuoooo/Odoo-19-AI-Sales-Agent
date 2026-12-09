"""Bounded, deterministic read tools for Odoo Sales.

Every query runs in the caller's environment. This module does not use
``sudo()``, raw SQL, or model-provided calculations.
"""

import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class SalesTools:
    """Allowlisted read operations over the current user's Sales records."""

    DEFAULT_PAGE_SIZE = 20
    MAX_PAGE_SIZE = 100
    MAX_OFFSET = 100_000
    MAX_QUERY_LENGTH = 120
    MAX_GROUPS = 5_000
    MAX_CUSTOM_PERIOD_DAYS = 366
    MAX_ORDERS_FOR_PRODUCT_RANKING = 5_000
    MAX_LINES_PER_ORDER_DETAIL = 1_000
    ORDER_STATES = {
        "draft": "Quotation",
        "sent": "Quotation Sent",
        "sale": "Sales Order",
        "cancel": "Cancelled",
    }

    def __init__(self, env):
        self.env = env

    @property
    def company_id(self):
        return self.env.company.id

    @property
    def _timezone(self):
        timezone_name = self.env.user.tz or "UTC"
        try:
            return ZoneInfo(timezone_name)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("The current user's timezone is not valid.") from exc

    def _period_bounds(self, period, start_date=None, end_date=None, now=None):
        """Return UTC-naive half-open bounds for Odoo Datetime domains.

        Presets use the authenticated user's timezone. Custom ``end_date`` is
        inclusive to callers and custom ranges are limited to 366 days.
        """
        tz = self._timezone
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        today = current.astimezone(tz).date()
        if period in ("all", "all_time"):
            return {
                "start_utc": None,
                "end_utc": None,
                "start_date": None,
                "end_date": None,
                "timezone": tz.key,
                "period": "all_time",
            }
        if period == "current_month":
            period = "this_month"
        if period == "yesterday":
            first_day, day_after = today - timedelta(days=1), today
        elif period == "today":
            first_day, day_after = today, today + timedelta(days=1)
        elif period == "this_month":
            first_day = today.replace(day=1)
            day_after = (first_day.replace(day=28) + timedelta(days=4)).replace(day=1)
        elif period == "previous_month":
            day_after = today.replace(day=1)
            first_day = (day_after - timedelta(days=1)).replace(day=1)
        elif period == "custom":
            first_day = self._parse_date(start_date, "start_date")
            last_day = self._parse_date(end_date, "end_date")
            if last_day < first_day:
                raise ValueError("end_date must not be earlier than start_date.")
            if (last_day - first_day).days + 1 > self.MAX_CUSTOM_PERIOD_DAYS:
                raise ValueError("Custom reporting ranges are limited to 366 days.")
            day_after = last_day + timedelta(days=1)
        else:
            raise ValueError("Unsupported reporting period.")

        start_utc = datetime.combine(first_day, time.min, tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
        end_utc = datetime.combine(day_after, time.min, tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
        return {
            "start_utc": start_utc,
            "end_utc": end_utc,
            "start_date": first_day.isoformat(),
            "end_date": (day_after - timedelta(days=1)).isoformat(),
            "timezone": tz.key,
            "period": period,
        }

    @staticmethod
    def _parse_date(value, field_name):
        if not isinstance(value, str):
            raise ValueError("%s must be an ISO date (YYYY-MM-DD)." % field_name)
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("%s must be an ISO date (YYYY-MM-DD)." % field_name) from exc

    @staticmethod
    def _orm_datetime(value):
        return value.strftime("%Y-%m-%d %H:%M:%S")

    def _sales_domain(self, state=None, period=None, start_date=None, end_date=None):
        domain = [("company_id", "=", self.company_id)]
        if state:
            domain.append(("state", "=", state))
        if not period:
            return domain, None
        bounds = self._period_bounds(period, start_date, end_date)
        if bounds["start_utc"] is not None:
            domain.extend([
                ("date_order", ">=", self._orm_datetime(bounds["start_utc"])),
                ("date_order", "<", self._orm_datetime(bounds["end_utc"])),
            ])
        return domain, bounds

    @staticmethod
    def _page_args(limit, offset):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= SalesTools.MAX_PAGE_SIZE:
            raise ValueError("limit must be an integer from 1 to 100.")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= SalesTools.MAX_OFFSET:
            raise ValueError("offset must be an integer from 0 to 100000.")
        return limit, offset

    @staticmethod
    def _query_text(value):
        if not isinstance(value, str):
            raise ValueError("Search text is required.")
        query = value.strip()
        if not query or len(query) > SalesTools.MAX_QUERY_LENGTH:
            raise ValueError("Search text must contain 1 to 120 characters.")
        if any(char in query for char in ("%", "_", "\\")):
            raise ValueError("Search text must not contain wildcard characters.")
        return query

    @staticmethod
    def _partner_name(value):
        return value[1] if value and len(value) > 1 else ""

    @staticmethod
    def _currency_name(value):
        return value[1] if value and len(value) > 1 else ""

    def _order_record(self, row):
        when = row.get("date_order")
        if when:
            if isinstance(when, str):
                parsed = datetime.strptime(when[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            else:
                parsed = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
            when = parsed.astimezone(self._timezone).isoformat(timespec="seconds")
        return {
            "id": row["id"],
            "reference": row.get("name") or "",
            "customer": self._partner_name(row.get("partner_id")),
            "date_order": when,
            "status": row.get("state"),
            "status_label": self.ORDER_STATES.get(row.get("state"), row.get("state")),
            "amount_total": float(row.get("amount_total") or 0.0),
            "currency": self._currency_name(row.get("currency_id")),
            "url": "/web#id=%s&model=sale.order&view_type=form" % row["id"],
        }

    def _orders_page(self, domain, limit, offset, order_by="date_order desc, id desc"):
        limit, offset = self._page_args(limit, offset)
        orders = self.env["sale.order"].search(
            domain, limit=limit + 1, offset=offset, order=order_by,
        )
        has_more = len(orders) > limit
        rows = orders[:limit].read([
            "name", "partner_id", "date_order", "state", "amount_total", "currency_id",
        ])
        return {
            "records": [self._order_record(row) for row in rows],
            "offset": offset,
            "limit": limit,
            "next_offset": offset + limit if has_more else None,
        }

    def confirmed_sales_total(self, period="yesterday", start_date=None, end_date=None):
        """Report tax-included confirmed order totals, separated by currency."""
        domain, bounds = self._sales_domain("sale", period, start_date, end_date)
        groups = self.env["sale.order"]._read_group(
            domain,
            groupby=["currency_id"],
            aggregates=["amount_total:sum", "__count"],
        )
        currencies = [{
            "currency": currency.name,
            "currency_code": currency.name,
            "currency_symbol": currency.symbol,
            "amount_total": float(total or 0.0),
            "order_count": count,
        } for currency, total, count in groups]
        currencies.sort(key=lambda item: item["currency_code"])
        return {
            "metric": "confirmed_order_value_including_taxes",
            "period": bounds,
            "company": self.env.company.display_name,
            "currencies": currencies,
            "currency_note": "Totals are separated by currency; no cross-currency sum is performed.",
        }

    def list_confirmed_sales_orders(self, period="this_month", offset=0, limit=DEFAULT_PAGE_SIZE,
                                    start_date=None, end_date=None):
        domain, bounds = self._sales_domain("sale", period, start_date, end_date)
        page = self._orders_page(domain, limit, offset)
        page.update({"period": bounds, "company": self.env.company.display_name})
        return page

    def list_pending_quotations(self, offset=0, limit=DEFAULT_PAGE_SIZE):
        domain = [
            ("company_id", "=", self.company_id),
            ("state", "in", ["draft", "sent"]),
        ]
        page = self._orders_page(domain, limit, offset, order_by="date_order asc, id asc")
        page.update({"state_filter": ["draft", "sent"], "company": self.env.company.display_name})
        return page

    def _find_named_records(self, model_name, query, fields_to_read, limit):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
            raise ValueError("limit must be an integer from 1 to 20.")
        query = self._query_text(query)
        model = self.env[model_name]
        base_domain = []
        if model_name == "res.partner":
            # Shared partners (company_id=False) remain visible, while a
            # partner belonging exclusively to a different company is not a
            # candidate for this active-company conversation.
            base_domain.append(("company_id", "in", [False, self.company_id]))
        records = model.search(base_domain + [("name", "=ilike", query)], limit=limit + 1, order="name, id")
        match_kind = "exact"
        if not records:
            records = model.search(base_domain + [("name", "ilike", query)], limit=limit + 1, order="name, id")
            match_kind = "partial"
        rows = records[:limit].read(fields_to_read)
        matches = [{key: row.get(key) for key in fields_to_read if key in row} for row in rows]
        has_more = len(records) > limit
        if len(matches) == 1 and not has_more:
            return {"status": "found", "match_kind": match_kind, "record": matches[0]}
        if not matches:
            return {"status": "not_found", "query": query, "matches": []}
        return {
            "status": "clarification_required",
            "query": query,
            "match_kind": match_kind,
            "matches": matches,
            "truncated": has_more,
        }

    def find_customer(self, name, limit=5):
        return self._find_named_records(
            "res.partner", name,
            ["id", "name", "display_name", "is_company", "parent_id", "commercial_partner_id"],
            limit,
        )

    def find_product(self, name, limit=5, sale_only=False):
        # Active products are eligible for new quotations. Historical order
        # lines remain reportable when their product variant has been archived.
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
            raise ValueError("limit must be an integer from 1 to 20.")
        query = self._query_text(name)
        model = self.env["product.product"]
        base_domain = [("company_id", "in", [False, self.company_id])]
        if sale_only:
            base_domain.extend([("sale_ok", "=", True), ("active", "=", True)])
        fields_to_read = ["id", "name", "display_name", "default_code", "active", "product_tmpl_id", "uom_id", "lst_price"]
        records = model.search(base_domain + [("name", "=ilike", query)], limit=limit + 1, order="name, id")
        match_kind = "exact"
        if not records:
            records = model.search(
                base_domain + ["|", ("name", "ilike", query), ("default_code", "=ilike", query)],
                limit=limit + 1,
                order="name, id",
            )
            match_kind = "partial"
            if len(records) <= limit:
                attribute_domain = self._variant_attribute_domain(query)
                if attribute_domain:
                    attribute_records = model.search(
                        base_domain + attribute_domain,
                        limit=limit + 1,
                        order="name, id",
                    )
                    records = records | attribute_records
                    records = records.sorted(
                        key=lambda product: (product.display_name.casefold(), product.id)
                    )[:limit + 1]
        rows = records[:limit].read(fields_to_read)
        matches = [{key: row.get(key) for key in fields_to_read if key in row} for row in rows]
        has_more = len(records) > limit
        if len(matches) == 1 and not has_more:
            return {"status": "found", "match_kind": match_kind, "record": matches[0]}
        if not matches:
            return {"status": "not_found", "query": query, "matches": []}
        return {
            "status": "clarification_required",
            "query": query,
            "match_kind": match_kind,
            "matches": matches,
            "truncated": has_more,
        }

    @staticmethod
    def _variant_attribute_domain(query):
        """Match every query token against the product name/code or variant values.

        The Odoo 19 product variant model stores its selected attribute values
        in ``product_template_attribute_value_ids``. The ``any`` domain keeps
        the relation query inside the ORM and inherits the current user's
        access rules.
        """
        tokens = re.findall(r"[^\W_]+", query, flags=re.UNICODE)
        if not tokens:
            return []
        if len(tokens) > 12:
            raise ValueError("Product searches are limited to 12 words.")
        domain = []
        for token in tokens:
            domain.extend([
                "|", "|",
                ("name", "ilike", token),
                ("default_code", "ilike", token),
                ("product_template_attribute_value_ids", "any", [("name", "ilike", token)]),
            ])
        return domain

    def customer_sales_orders(self, partner_id, offset=0, limit=DEFAULT_PAGE_SIZE):
        if isinstance(partner_id, bool) or not isinstance(partner_id, int) or partner_id <= 0:
            raise ValueError("partner_id must be a positive integer.")
        partner = self.env["res.partner"].search([("id", "=", partner_id)], limit=1)
        if not partner:
            return {"status": "not_found", "records": [], "next_offset": None}
        commercial = partner.commercial_partner_id
        domain = [
            ("company_id", "=", self.company_id),
            ("partner_id.commercial_partner_id", "=", commercial.id),
            ("state", "=", "sale"),
        ]
        page = self._orders_page(domain, limit, offset)
        page.update({
            "status": "found",
            "state_filter": ["sale"],
            "customer": commercial.display_name,
            "company": self.env.company.display_name,
        })
        return page

    def top_selling_products(self, period="this_month", limit=5, start_date=None, end_date=None, mine_only=False):
        """Rank product variants using confirmed quantities in their base UoM."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
            raise ValueError("limit must be an integer from 1 to 20.")
        bounds = self._period_bounds(period, start_date, end_date)
        order_domain = [
            ("company_id", "=", self.company_id),
            ("state", "=", "sale"),
        ]
        if bounds["start_utc"] is not None:
            order_domain.extend([
                ("date_order", ">=", self._orm_datetime(bounds["start_utc"])),
                ("date_order", "<", self._orm_datetime(bounds["end_utc"])),
            ])
        if mine_only:
            order_domain.append(("user_id", "=", self.env.user.id))
        # Resolve the allowed order IDs through sale.order first. This applies
        # sale.order record rules before any line aggregation is performed.
        orders = self.env["sale.order"].search(
            order_domain, limit=self.MAX_ORDERS_FOR_PRODUCT_RANKING + 1, order="id"
        )
        if len(orders) > self.MAX_ORDERS_FOR_PRODUCT_RANKING:
            return {
                "status": "too_many_orders",
                "period": bounds,
                "message": "This report exceeds the safe order limit. Choose a shorter date range.",
            }
        if not orders:
            return {
                "status": "ok",
                "period": bounds,
                "company": self.env.company.display_name,
                "scope": "authenticated_salesperson_orders" if mine_only else "all_authorized_orders",
                "grouping": "product variant; quantities converted to that variant's base unit of measure",
                "records": [],
            }
        domain = [
            ("order_id", "in", orders.ids),
            ("order_id.company_id", "=", self.company_id),
            ("order_id.state", "=", "sale"),
            ("product_id", "!=", False),
            ("display_type", "=", False),
        ]
        if bounds["start_utc"] is not None:
            domain.extend([
                ("order_id.date_order", ">=", self._orm_datetime(bounds["start_utc"])),
                ("order_id.date_order", "<", self._orm_datetime(bounds["end_utc"])),
            ])
        if mine_only:
            domain.append(("order_id.user_id", "=", self.env.user.id))
        line_model = self.env["sale.order.line"].with_context(active_test=False)
        groups = line_model._read_group(
            domain,
            groupby=["product_id", "product_uom_id"],
            aggregates=["product_uom_qty:sum"],
            limit=self.MAX_GROUPS + 1,
        )
        if len(groups) > self.MAX_GROUPS:
            return {
                "status": "too_many_groups",
                "period": bounds,
                "message": "This report exceeds the safe grouping limit. Choose a shorter date range.",
            }

        quantities = defaultdict(float)
        variants = {}
        for product, line_uom, quantity in groups:
            if not product or not line_uom:
                continue
            base_uom = product.uom_id
            if not line_uom._has_common_reference(base_uom):
                return {
                    "status": "invalid_uom_data",
                    "period": bounds,
                    "message": "A sales line uses a unit that cannot be compared to its product's base unit.",
                }
            normalized = line_uom._compute_quantity(quantity or 0.0, base_uom, round=False)
            quantities[product.id] += normalized
            variants[product.id] = (product, base_uom)

        ranked = sorted(
            quantities,
            key=lambda product_id: (
                -quantities[product_id],
                variants[product_id][0].display_name.casefold(),
                product_id,
            ),
        )[:limit]
        return {
            "status": "ok",
            "period": bounds,
            "company": self.env.company.display_name,
            "scope": "authenticated_salesperson_orders" if mine_only else "all_authorized_orders",
            "grouping": "product variant; quantities converted to that variant's base unit of measure",
            "records": [{
                "product_id": product_id,
                "product": variants[product_id][0].display_name,
                "default_code": variants[product_id][0].default_code or "",
                "quantity": float(quantities[product_id]),
                "unit_of_measure": variants[product_id][1].display_name,
                "url": "/web#id=%s&model=product.product&view_type=form" % product_id,
            } for product_id in ranked],
        }

    def get_order_details(self, order_ref=None, order_id=None, expected_states=None):
        """Return full authorized order header and line details by ID or reference."""
        domain = [("company_id", "=", self.company_id)]
        if order_id is not None:
            if isinstance(order_id, bool) or not isinstance(order_id, int) or order_id <= 0:
                raise ValueError("order_id must be a positive integer.")
            domain.append(("id", "=", order_id))
        elif order_ref:
            ref = self._query_text(order_ref)
            domain.append(("name", "=ilike", ref))
        else:
            return {"status": "not_found", "message": "No quotation or sales order reference specified."}

        if expected_states:
            domain.append(("state", "in", list(expected_states)))

        order = self.env["sale.order"].search(domain, limit=1)
        if not order:
            return {"status": "not_found", "message": "No matching authorized order found."}

        header_row = order.read([
            "name", "partner_id", "date_order", "state", "locked",
            "amount_untaxed", "amount_tax", "amount_total", "currency_id",
            "user_id", "company_id", "x_delivery_priority",
        ])[0]
        record = self._order_record(header_row)
        record.update({
            "locked": bool(header_row.get("locked")),
            "amount_untaxed": float(header_row.get("amount_untaxed") or 0.0),
            "amount_tax": float(header_row.get("amount_tax") or 0.0),
            "salesperson": self._partner_name(header_row.get("user_id")),
            "company": self._partner_name(header_row.get("company_id")),
            "x_delivery_priority": header_row.get("x_delivery_priority") or "normal",
            "lines": [],
        })
        # Query lines on their own model through the current user's ORM
        # environment. The One2many on sale.order can bypass line search
        # access in Odoo 19, so do not use order.order_line for disclosure.
        lines = self.env["sale.order.line"].search(
            [("order_id", "=", order.id)],
            limit=self.MAX_LINES_PER_ORDER_DETAIL + 1,
            order="sequence, id",
        )
        if len(lines) > self.MAX_LINES_PER_ORDER_DETAIL:
            return {"status": "too_many_lines", "message": "This order has too many lines to display safely."}
        for line in lines:
            if line.display_type:
                continue
            record["lines"].append({
                "line_id": line.id,
                "product_id": line.product_id.id,
                "product": line.product_id.display_name,
                "description": line.name or "",
                "quantity": float(line.product_uom_qty),
                "uom": line.product_uom_id.display_name if line.product_uom_id else "",
                "price_unit": float(line.price_unit),
                "discount": float(line.discount),
                "taxes": [t.name for t in line.tax_ids],
                "price_subtotal": float(line.price_subtotal),
                "price_total": float(line.price_total),
            })
        return {"status": "found", "record": record}
