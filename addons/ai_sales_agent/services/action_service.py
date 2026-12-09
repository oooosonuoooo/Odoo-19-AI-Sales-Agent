"""Two-stage, user-bound Odoo Sales quotation writes."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from datetime import timedelta
from typing import Any

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError

from ..models.internal import internal_mutation
from .sales_tools import SalesTools
from .security import canonical_json, canonical_json_hash, sanitize_text_output


ACTION_TTL_MINUTES = 5


class QuotationActions:
    """Create and update quotations only after a matching one-time preview token."""

    def __init__(self, env):
        self.env = env
        self.tools = SalesTools(env)

    @staticmethod
    def _token_secret() -> str:
        return os.environ.get("AI_ACTION_TOKEN_SECRET", "").strip()

    def _derive_token(self, session, idempotency_key, payload_hash, preview_hash):
        secret = self._token_secret()
        return hmac.new(
            secret.encode("utf-8"),
            ("%s:%s:%s:%s:%s" % (
                self.env.user.id, self.env.company.id, session.id,
                idempotency_key, payload_hash + ":" + preview_hash,
            )).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    @staticmethod
    def _display_match_result(result: dict[str, Any], label: str) -> dict[str, Any] | None:
        if result.get("status") == "found":
            return result.get("record") or {}
        if result.get("status") == "clarification_required":
            rows = result.get("matches", [])
            choices = [sanitize_text_output(row.get("display_name") or row.get("name"), 200) for row in rows]
            return {
                "status": "clarification_required",
                "answer": "I found more than one matching %s. Please choose one: %s" % (label, "; ".join(choices)),
                "choices": choices,
            }
        return {"status": "not_found", "answer": "I couldn't find a matching %s in records you can access." % label}

    def _resolve_customer(self, query: str) -> dict[str, Any]:
        result = self.tools.find_customer(query)
        if result.get("status") == "found":
            record = result.get("record") or {}
            return {"status": "found", "record": record}
        return self._display_match_result(result, "customer") or {"status": "not_found"}

    def _resolve_product(self, query: str) -> dict[str, Any]:
        result = self.tools.find_product(query, sale_only=True)
        if result.get("status") == "found":
            return {"status": "found", "record": result.get("record") or {}}
        return self._display_match_result(result, "product") or {"status": "not_found"}

    @staticmethod
    def _format_datetime(value):
        if not value:
            return None
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)

    def _order_lines_fingerprint(self, order):
        lines = self.env["sale.order.line"].search(
            [("order_id", "=", order.id)], order="sequence, id"
        )
        # Odoo 19 marks sale.order.order_line as bypass_search_access. Compare
        # only IDs to detect hidden lines; never read their fields through that
        # relation. Refuse a write preview if normal line ACLs hide any line.
        visible_line_ids = set(order.order_line.ids)
        if set(lines.ids) != visible_line_ids:
            raise AccessError("Every quotation line must be visible to prepare a safe preview.")
        locked_lines = lines.try_lock_for_update()
        if set(locked_lines.ids) != visible_line_ids:
            raise UserError("The quotation is being changed. Please refresh and try again.")
        locked_lines.invalidate_recordset()
        rows = locked_lines.read([
            "product_id", "product_uom_qty", "product_uom_id", "price_unit",
            "technical_price_unit", "discount", "tax_ids", "name", "display_type", "write_date",
        ])
        normalized = []
        for row in rows:
            normalized.append({
                "id": row["id"],
                "product_id": row.get("product_id", [False])[0] if row.get("product_id") else False,
                "quantity": float(row.get("product_uom_qty") or 0.0),
                "uom_id": row.get("product_uom_id", [False])[0] if row.get("product_uom_id") else False,
                "price_unit": float(row.get("price_unit") or 0.0),
                "technical_price_unit": float(row.get("technical_price_unit") or 0.0),
                "discount": float(row.get("discount") or 0.0),
                "tax_ids": sorted(row.get("tax_ids") or []),
                "name": sanitize_text_output(row.get("name"), 500),
                "display_type": row.get("display_type") or False,
                "write_date": str(row.get("write_date") or ""),
            })
        return canonical_json_hash(normalized), locked_lines

    @staticmethod
    def _lock_order(order):
        """Lock and refresh a draft order before previewing or changing it."""
        locked = order.try_lock_for_update()
        if not locked:
            return order.browse()
        locked.invalidate_recordset()
        return locked

    def _assert_order_matches_preview(self, order, preview):
        currency = order.currency_id
        if not currency or currency.name != preview.get("currency"):
            raise UserError("The quotation currency changed after preview; prepare a fresh preview.")
        if currency.compare_amounts(order.amount_total, preview.get("amount_total", 0.0)) != 0:
            raise UserError("Native Odoo pricing or taxes changed after preview; prepare a fresh preview.")
        details = self.tools.get_order_details(order_id=order.id, expected_states=["draft"])
        if details.get("status") != "found":
            raise AccessError("The resulting quotation cannot be read under your permissions.")
        actual_lines = details["record"].get("lines", [])
        expected_lines = preview.get("lines", [])
        if len(actual_lines) != len(expected_lines):
            raise UserError("The quotation lines do not match the approved preview; no change was kept.")
        for actual, expected in zip(actual_lines, expected_lines):
            if (
                actual.get("product") != expected.get("product")
                or abs(float(actual.get("quantity", 0.0)) - float(expected.get("quantity", 0.0))) > 1e-7
                or actual.get("uom") != expected.get("uom")
                or abs(float(actual.get("price_unit", 0.0)) - float(expected.get("unit_price", 0.0))) > 1e-7
                or abs(float(actual.get("discount", 0.0)) - float(expected.get("discount_percent", 0.0))) > 1e-7
                or currency.compare_amounts(actual.get("price_subtotal", 0.0), expected.get("subtotal", 0.0)) != 0
                or currency.compare_amounts(actual.get("price_total", 0.0), expected.get("total", 0.0)) != 0
                or sorted(actual.get("taxes", [])) != sorted(expected.get("taxes", []))
            ):
                raise UserError("The quotation lines do not match the approved preview; no change was kept.")

    def _form_order(self, partner, line_specs, priority="normal", existing_order=None):
        company = self.env.company
        values = {
            "company_id": company.id,
            "partner_id": partner.id,
            "date_order": fields.Datetime.now(),
            "x_delivery_priority": priority,
        }
        if existing_order:
            _line_fingerprint, visible_existing_lines = self._order_lines_fingerprint(existing_order)
            values.update({
                "company_id": existing_order.company_id.id,
                "partner_id": existing_order.partner_id.id,
                "date_order": existing_order.date_order,
                "pricelist_id": existing_order.pricelist_id.id,
                "fiscal_position_id": existing_order.fiscal_position_id.id,
                "payment_term_id": existing_order.payment_term_id.id,
                "x_delivery_priority": existing_order.x_delivery_priority,
            })
            commands = []
            for line in visible_existing_lines:
                if line.display_type:
                    continue
                spec = next((s for s in line_specs if s.get("line_id") == line.id), None)
                quantity = spec.get("result_quantity") if spec else line.product_uom_qty
                line_values = {
                    "product_id": line.product_id.id,
                    "product_uom_qty": quantity,
                    "product_uom_id": line.product_uom_id.id,
                    "name": line.name,
                    "price_unit": line.price_unit,
                    "technical_price_unit": line.technical_price_unit,
                    "discount": line.discount,
                    "tax_ids": [Command.set(line.tax_ids.ids)],
                }
                commands.append(Command.create(line_values))
            for spec in line_specs:
                if not spec.get("line_id"):
                    product = self.env["product.product"].search(
                        [("id", "=", spec["product_id"]), ("company_id", "in", [False, company.id]),
                         ("active", "=", True), ("sale_ok", "=", True)],
                        limit=1,
                    )
                    if not product:
                        raise AccessError("The selected product is no longer available.")
                    commands.append(Command.create({
                        "product_id": product.id,
                        "product_uom_qty": spec["quantity"],
                        "product_uom_id": product.uom_id.id,
                    }))
            values["order_line"] = commands
        else:
            commands = []
            for spec in line_specs:
                product = self.env["product.product"].search(
                    [("id", "=", spec["product_id"]), ("company_id", "in", [False, company.id]),
                     ("active", "=", True), ("sale_ok", "=", True)],
                    limit=1,
                )
                if not product:
                    raise AccessError("The selected product is no longer available.")
                commands.append(Command.create({
                    "product_id": product.id,
                    "product_uom_qty": spec["quantity"],
                    "product_uom_id": product.uom_id.id,
                }))
            values["order_line"] = commands

        order = self.env["sale.order"].with_company(company).new(values)
        # Odoo 19's own order-line computes supply the preview price and taxes.
        order._compute_amounts()
        currency = order.currency_id or company.currency_id
        lines = []
        for line in order.order_line:
            if line.display_type:
                continue
            lines.append({
                "product": sanitize_text_output(line.product_id.display_name, 200),
                "description": sanitize_text_output(line.name, 500),
                "quantity": float(line.product_uom_qty or 0.0),
                "uom": sanitize_text_output(line.product_uom_id.display_name if line.product_uom_id else "", 100),
                "unit_price": float(line.price_unit or 0.0),
                "discount_percent": float(line.discount or 0.0),
                "taxes": [sanitize_text_output(name, 100) for name in line.tax_ids.mapped("name")],
                "subtotal": float(line.price_subtotal or 0.0),
                "total": float(line.price_total or 0.0),
            })
        return {
            "customer": sanitize_text_output(partner.display_name, 200),
            "company": sanitize_text_output(company.display_name, 200),
            "currency": currency.name,
            "currency_symbol": currency.symbol,
            "delivery_priority": values["x_delivery_priority"],
            "lines": lines,
            "amount_untaxed": float(order.amount_untaxed or 0.0),
            "amount_tax": float(order.amount_tax or 0.0),
            "amount_total": float(order.amount_total or 0.0),
            "target_reference": sanitize_text_output(existing_order.name, 100) if existing_order else None,
        }

    def _new_action(self, session, request_id, action_type, payload, preview, partner=None, target_order=None, target_line=None):
        secret = self._token_secret()
        if len(secret) < 32:
            return {"status": "disabled", "answer": "Quotation actions are disabled until a separate action-token secret is configured."}
        try:
            request_uuid = str(uuid.UUID(str(request_id)))
        except (ValueError, TypeError, AttributeError):
            return {"status": "invalid_request", "answer": "This request needs a valid unique request ID. Refresh the page and try again."}
        payload_text = canonical_json(payload)
        payload_hash = canonical_json_hash(payload)
        idempotency_key = hashlib.sha256(
            ("%s:%s:%s:%s" % (self.env.user.id, self.env.company.id, session.id, request_uuid)).encode("utf-8")
        ).hexdigest()
        model = self.env["ai.sales.pending.action"]
        previous = model.search([("idempotency_key", "=", idempotency_key)], limit=1)
        if previous:
            if previous.payload_hash != payload_hash or previous.session_id.id != session.id:
                return {"status": "idempotency_conflict", "answer": "That request ID was already used for a different action. Start a new message."}
            if previous.state != "pending" or previous.expires_at < fields.Datetime.now():
                return {"status": "already_processed", "answer": "That request has already been processed or expired. Start a new message."}
            action_id = previous.id
            preview = json.loads(previous.preview_json)
            preview_hash = previous.preview_hash
        else:
            preview_text = canonical_json(preview)
            preview_hash = hashlib.sha256(preview_text.encode("utf-8")).hexdigest()
            action = {
                "action_token": "pending",
                "user_id": self.env.user.id,
                "company_id": self.env.company.id,
                "session_id": session.id,
                "action_type": action_type,
                "partner_id": partner.id if partner else False,
                "target_order_id": target_order.id if target_order else False,
                "target_write_date": target_order.write_date if target_order else False,
                "target_order_line_id": target_line.id if target_line else False,
                "target_line_write_date": target_line.write_date if target_line else False,
                "payload_json": payload_text,
                "payload_hash": payload_hash,
                "preview_json": preview_text,
                "preview_hash": preview_hash,
                "state": "pending",
                "expires_at": fields.Datetime.now() + timedelta(minutes=ACTION_TTL_MINUTES),
                "idempotency_key": idempotency_key,
            }
            # Derive a repeatable confirmation capability without persisting
            # its plaintext; the user and payload are cryptographically bound.
            token = self._derive_token(session, idempotency_key, payload_hash, preview_hash)
            action["action_token"] = hashlib.sha256(token.encode("utf-8")).hexdigest()
            try:
                with self.env.cr.savepoint():
                    with internal_mutation():
                        record = model.create(action)
                        self.env["ai.sales.audit.log"].create({
                            "user_id": self.env.user.id,
                            "company_id": self.env.company.id,
                            "session_id": session.id,
                            "pending_action_id": record.id,
                            "action_type": action_type,
                            "target_model": "sale.order",
                            "target_res_id": target_order.id if target_order else False,
                            "target_ref": target_order.name if target_order else "",
                            "status": "previewed",
                            "summary": "Quotation action preview prepared.",
                            "payload_hash": payload_hash,
                        })
                action_id = record.id
            except Exception:
                # A concurrent retry may have won the unique idempotency key.
                # The savepoint keeps this request transaction usable.
                previous = model.search([("idempotency_key", "=", idempotency_key)], limit=1)
                if not previous or previous.payload_hash != payload_hash or previous.state != "pending":
                    raise
                action_id = previous.id
                preview = json.loads(previous.preview_json)
                preview_hash = previous.preview_hash
        if previous:
            token = self._derive_token(session, idempotency_key, payload_hash, preview_hash)
        record = model.browse(action_id)
        return {
            "status": "pending_confirmation",
            "pending_action": {
                "id": action_id,
                "token": token,
                "expires_at": self._format_datetime(record.expires_at),
                "preview": preview,
                "preview_hash": preview_hash,
            },
        }

    def public_action(self, action):
        """Return a pending action and regenerate its token for this owner only."""
        if action.state != "pending" or action.expires_at < fields.Datetime.now():
            return None
        token = self._derive_token(action.session_id, action.idempotency_key, action.payload_hash, action.preview_hash)
        if not hmac.compare_digest(hashlib.sha256(token.encode("utf-8")).hexdigest(), action.action_token):
            return None
        return {
            "id": action.id,
            "token": token,
            "expires_at": self._format_datetime(action.expires_at),
            "preview": json.loads(action.preview_json),
            "preview_hash": action.preview_hash,
        }

    def prepare_create(self, session, request_id, args):
        customer = self._resolve_customer(args.get("customer_query", ""))
        if customer.get("status") != "found":
            return customer
        partner_row = customer["record"]
        partner = self.env["res.partner"].search([
            ("id", "=", partner_row["id"]),
            ("company_id", "in", [False, self.env.company.id]),
        ], limit=1)
        if not partner:
            return {"status": "not_found", "answer": "I couldn't find a matching customer in records you can access."}
        items = args.get("items")
        if not isinstance(items, list) or len(items) != 1:
            return {"status": "clarification_required", "answer": "Please create one product line at a time so each preview is exact."}
        product_match = self._resolve_product(items[0].get("product_query", ""))
        if product_match.get("status") != "found":
            return product_match
        product_row = product_match["record"]
        quantity = items[0].get("quantity")
        if isinstance(quantity, bool) or not isinstance(quantity, (float, int)) or quantity <= 0 or quantity > 100000:
            return {"status": "invalid_request", "answer": "The requested quantity is outside the supported range."}
        priority = args.get("delivery_priority", "normal")
        if priority not in {"normal", "high", "urgent"}:
            return {"status": "invalid_request", "answer": "Delivery priority must be normal, high, or urgent."}
        payload = {
            "action_type": "create_quotation",
            "partner_id": partner.id,
            "items": [{"product_id": product_row["id"], "quantity": float(quantity)}],
            "delivery_priority": priority,
        }
        preview = self._form_order(partner, payload["items"], priority=priority)
        return self._new_action(session, request_id, "create_quotation", payload, preview, partner=partner)

    def prepare_update(self, session, request_id, args):
        target = None
        explicit = args.get("quotation_query")
        if explicit:
            explicit = SalesTools._query_text(explicit)
            target = self.env["sale.order"].search([
                ("name", "=ilike", explicit),
                ("company_id", "=", self.env.company.id),
                ("state", "=", "draft"),
            ], limit=1)
        elif session.last_quotation_id:
            target = self.env["sale.order"].search([
                ("id", "=", session.last_quotation_id.id),
                ("company_id", "=", self.env.company.id),
                ("state", "=", "draft"),
            ], limit=1)
        if not target:
            return {"status": "clarification_required", "answer": "Select an editable draft quotation first, or create one in this conversation."}
        target = self._lock_order(target)
        if not target:
            return {"status": "conflict", "answer": "The quotation is being changed. Please try again shortly."}
        if target.company_id.id != self.env.company.id or target.state != "draft":
            return {"status": "not_found", "answer": "I couldn't find an editable draft quotation in records you can access."}
        try:
            target.check_access("write")
        except AccessError:
            return {"status": "not_found", "answer": "I couldn't find an editable draft quotation in records you can access."}
        product_match = self._resolve_product(args.get("product_query", ""))
        if product_match.get("status") != "found":
            return product_match
        product_id = product_match["record"]["id"]
        quantity = args.get("quantity")
        if isinstance(quantity, bool) or not isinstance(quantity, (float, int)) or quantity <= 0 or quantity > 100000:
            return {"status": "invalid_request", "answer": "The requested quantity is outside the supported range."}
        target_lines_hash, visible_lines = self._order_lines_fingerprint(target)
        lines = visible_lines.filtered(
            lambda line: not line.display_type and line.product_id.id == product_id
        )
        mode = args.get("line_mode", "ask")
        if len(lines) > 1:
            return {"status": "clarification_required", "answer": "This quotation already has multiple matching product lines. Please choose a line in Odoo and try again."}
        if len(lines) == 1 and mode == "ask":
            line = lines[:1]
            state = {
                "type": "update_quotation_line",
                "target_order_id": target.id,
                "target_write_date": self._format_datetime(target.write_date),
                "product_id": product_id,
                "quantity": float(quantity),
                "existing_line_id": line.id,
                "line_write_date": self._format_datetime(line.write_date),
                "target_lines_hash": target_lines_hash,
            }
            with internal_mutation():
                session.write({"pending_clarification_json": canonical_json(state)})
            return {
                "status": "clarification_required",
                "answer": "This draft already has a line for that product. Should I increase its quantity or add a separate line?",
            }
        target_line = lines if len(lines) == 1 and mode == "increment" else None
        if mode not in {"ask", "increment", "new_line"}:
            return {"status": "invalid_request", "answer": "Choose whether to increase the existing line or add a new line."}
        spec = {
            "product_id": product_id,
            "quantity": float(quantity),
            "line_id": target_line.id if target_line else False,
            "result_quantity": float(target_line.product_uom_qty + quantity) if target_line else None,
        }
        payload = {
            "action_type": "update_quotation",
            "target_order_id": target.id,
            "target_write_date": self._format_datetime(target.write_date),
            "target_line_id": target_line.id if target_line else False,
            "target_line_write_date": self._format_datetime(target_line.write_date) if target_line else None,
            "target_lines_hash": target_lines_hash,
            "line_mode": "increment" if target_line else "new_line",
            "product_id": product_id,
            "quantity": float(quantity),
        }
        preview = self._form_order(target.partner_id, [spec], existing_order=target)
        action_type = "increment_quotation_line" if target_line else "add_quotation_lines"
        return self._new_action(
            session, request_id, action_type, payload, preview,
            partner=target.partner_id, target_order=target, target_line=target_line,
        )

    def resolve_update_clarification(self, session, request_id, line_mode):
        try:
            state = json.loads(session.pending_clarification_json or "{}")
        except (TypeError, json.JSONDecodeError):
            state = {}
        if state.get("type") != "update_quotation_line" or line_mode not in {"increment", "new_line"}:
            return {"status": "clarification_required", "answer": "Please choose “increase the existing line” or “add a separate line.”"}
        order = self.env["sale.order"].search([
            ("id", "=", state.get("target_order_id")),
            ("company_id", "=", self.env.company.id),
            ("state", "=", "draft"),
        ], limit=1)
        order = self._lock_order(order) if order else order
        current_lines_hash, current_lines = self._order_lines_fingerprint(order) if order else (None, self.env["sale.order.line"])
        line = current_lines.filtered(lambda row: row.id == state.get("existing_line_id"))
        if (not order or not line or self._format_datetime(order.write_date) != state.get("target_write_date")
                or self._format_datetime(line.write_date) != state.get("line_write_date")
                or current_lines_hash != state.get("target_lines_hash")):
            with internal_mutation():
                session.write({"pending_clarification_json": False})
            return {"status": "stale", "answer": "The quotation changed while we were clarifying. Start again from the current draft."}
        args = {
            "quotation_query": order.name,
            "product_query": line.product_id.display_name,
            "quantity": state["quantity"],
            "line_mode": line_mode,
        }
        with internal_mutation():
            session.write({"pending_clarification_json": False})
        return self.prepare_update(session, request_id, args)

    def confirm(self, session, action_id, token):
        if not isinstance(action_id, int) or isinstance(action_id, bool) or action_id <= 0:
            return {"status": "invalid_request", "answer": "Confirmation request is invalid or expired."}
        if not isinstance(token, str) or len(token) > 128:
            return {"status": "invalid_request", "answer": "Confirmation request is invalid or expired."}
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        domain = [
            ("id", "=", action_id),
            ("action_token", "=", token_hash),
            ("user_id", "=", self.env.user.id),
            ("company_id", "=", self.env.company.id),
            ("session_id", "=", session.id),
            ("state", "=", "pending"),
        ]
        action = self.env["ai.sales.pending.action"].search(domain, limit=1)
        if not action:
            return {"status": "invalid_request", "answer": "Confirmation request is invalid, expired, or already used."}
        if not action.try_lock_for_update():
            return {"status": "conflict", "answer": "This confirmation is already being processed. Refresh the conversation."}
        action = self.env["ai.sales.pending.action"].search(domain, limit=1)
        if not action or action.state != "pending" or action.expires_at < fields.Datetime.now():
            return {"status": "expired", "answer": "This preview has expired or was already used. Prepare a new preview."}
        try:
            payload = json.loads(action.payload_json)
            preview = json.loads(action.preview_json)
        except (TypeError, json.JSONDecodeError):
            return {"status": "tampered", "answer": "The saved preview is invalid. Prepare a new preview."}
        if canonical_json_hash(payload) != action.payload_hash or canonical_json_hash(preview) != action.preview_hash:
            return {"status": "tampered", "answer": "The saved preview failed its integrity check. Prepare a new preview."}
        if action.user_id.id != self.env.user.id or action.company_id.id != self.env.company.id or action.session_id.id != session.id:
            return {"status": "invalid_request", "answer": "Confirmation request is invalid or expired."}

        order = False
        try:
            with self.env.cr.savepoint():
                if payload["action_type"] == "create_quotation":
                    partner = self.env["res.partner"].search([
                        ("id", "=", payload["partner_id"]),
                        ("company_id", "in", [False, self.env.company.id]),
                    ], limit=1)
                    if not partner:
                        raise AccessError("Customer is no longer accessible.")
                    line_commands = []
                    preview_items = []
                    for item in payload["items"]:
                        product = self.env["product.product"].search([
                            ("id", "=", item["product_id"]),
                            ("company_id", "in", [False, self.env.company.id]),
                            ("active", "=", True),
                            ("sale_ok", "=", True),
                        ], limit=1)
                        if not product:
                            raise AccessError("Product is no longer accessible.")
                        preview_items.append({"product_id": product.id, "quantity": float(item["quantity"])})
                        line_commands.append(Command.create({
                            "product_id": product.id,
                            "product_uom_qty": item["quantity"],
                            "product_uom_id": product.uom_id.id,
                        }))
                    current_preview = self._form_order(
                        partner, preview_items, priority=payload["delivery_priority"]
                    )
                    if canonical_json_hash(current_preview) != action.preview_hash:
                        raise UserError("Customer, product, pricing, or taxes changed after preview; prepare a fresh preview.")
                    order = self.env["sale.order"].with_company(self.env.company).create({
                        "partner_id": partner.id,
                        "company_id": self.env.company.id,
                        "x_delivery_priority": payload["delivery_priority"],
                        "order_line": line_commands,
                    })
                    self._assert_order_matches_preview(order, preview)
                elif payload["action_type"] in {"update_quotation", "add_quotation_lines"}:
                    target = self.env["sale.order"].search([
                        ("id", "=", payload["target_order_id"]),
                        ("company_id", "=", self.env.company.id),
                        ("state", "=", "draft"),
                    ], limit=1)
                    target = self._lock_order(target) if target else target
                    if (
                        not target
                        or target.company_id.id != self.env.company.id
                        or target.state != "draft"
                        or self._format_datetime(target.write_date) != payload["target_write_date"]
                    ):
                        raise UserError("The target draft changed after preview; prepare a fresh preview.")
                    target.check_access("write")
                    current_lines_hash, visible_lines = self._order_lines_fingerprint(target)
                    if current_lines_hash != payload.get("target_lines_hash"):
                        raise UserError("The quotation lines changed after preview; prepare a fresh preview.")
                    target_line = False
                    if payload.get("target_line_id"):
                        target_line = visible_lines.filtered(lambda line: line.id == payload["target_line_id"])
                        if not target_line or self._format_datetime(target_line.write_date) != payload.get("target_line_write_date"):
                            raise UserError("The target quotation line changed after preview; prepare a fresh preview.")
                    preview_spec = {
                        "product_id": payload["product_id"],
                        "quantity": float(payload["quantity"]),
                        "line_id": target_line.id if target_line else False,
                        "result_quantity": float(target_line.product_uom_qty + payload["quantity"]) if target_line else None,
                    }
                    current_preview = self._form_order(target.partner_id, [preview_spec], existing_order=target)
                    if canonical_json_hash(current_preview) != action.preview_hash:
                        raise UserError("The current quotation preview no longer matches; prepare a fresh preview.")
                    if payload.get("target_line_id"):
                        line = target_line
                        if not line or self._format_datetime(line.write_date) != payload.get("target_line_write_date"):
                            raise UserError("The target quotation line changed after preview; prepare a fresh preview.")
                        line.write({"product_uom_qty": line.product_uom_qty + payload["quantity"]})
                    else:
                        product = self.env["product.product"].search([
                            ("id", "=", payload["product_id"]),
                            ("company_id", "in", [False, self.env.company.id]),
                            ("active", "=", True),
                            ("sale_ok", "=", True),
                        ], limit=1)
                        if not product:
                            raise AccessError("Product is no longer accessible.")
                        target.write({"order_line": [Command.create({
                            "product_id": product.id,
                            "product_uom_qty": payload["quantity"],
                            "product_uom_id": product.uom_id.id,
                        })]})
                    order = target
                    self._assert_order_matches_preview(order, preview)
                else:
                    raise ValidationError("Unsupported quotation action.")
        except (AccessError, UserError, ValidationError) as exc:
            with internal_mutation():
                action.write({"state": "failed", "error_message": sanitize_text_output(exc, 500)})
                self.env["ai.sales.audit.log"].create({
                    "user_id": self.env.user.id,
                    "company_id": self.env.company.id,
                    "session_id": session.id,
                    "pending_action_id": action.id,
                    "action_type": action.action_type,
                    "target_model": "sale.order",
                    "target_res_id": action.target_order_id.id if action.target_order_id else False,
                    "status": "failed",
                    "summary": "Quotation write was rolled back.",
                    "payload_hash": action.payload_hash,
                    "error_message": sanitize_text_output(exc, 500),
                })
            return {"status": "failed", "answer": "The quotation could not be updated. No partial change was kept. %s" % sanitize_text_output(exc, 250)}
        except Exception:
            with internal_mutation():
                action.write({"state": "failed", "error_message": "Unexpected write failure; transaction rolled back."})
                self.env["ai.sales.audit.log"].create({
                    "user_id": self.env.user.id,
                    "company_id": self.env.company.id,
                    "session_id": session.id,
                    "pending_action_id": action.id,
                    "action_type": action.action_type,
                    "target_model": "sale.order",
                    "target_res_id": action.target_order_id.id if action.target_order_id else False,
                    "status": "failed",
                    "summary": "Quotation write failed; the savepoint rolled back.",
                    "payload_hash": action.payload_hash,
                    "error_message": "Unexpected write failure; transaction rolled back.",
                })
            return {"status": "failed", "answer": "The quotation could not be updated. No partial change was kept."}

        with internal_mutation():
            action.write({
                "state": "executed",
                "executed_at": fields.Datetime.now(),
                "executed_order_id": order.id,
            })
            session.write({
                "last_quotation_id": order.id,
                "pending_clarification_json": False,
            })
            self.env["ai.sales.audit.log"].create({
                "user_id": self.env.user.id,
                "company_id": self.env.company.id,
                "session_id": session.id,
                "pending_action_id": action.id,
                "action_type": action.action_type,
                "target_model": "sale.order",
                "target_res_id": order.id,
                "target_ref": order.name,
                "status": "success",
                "summary": "Draft quotation write completed after explicit confirmation.",
                "payload_hash": action.payload_hash,
            })
        record = self.tools.get_order_details(order_id=order.id, expected_states=["draft"])
        return {
            "status": "executed",
            "answer": "Draft quotation %s was saved." % sanitize_text_output(order.name, 100),
            "record": record.get("record"),
            "url": "/web#id=%s&model=sale.order&view_type=form" % order.id,
        }

    def cancel(self, session, action_id, token):
        if (
            isinstance(action_id, bool)
            or not isinstance(action_id, int)
            or action_id <= 0
            or not isinstance(token, str)
            or len(token) > 128
        ):
            return {"status": "invalid_request", "answer": "Confirmation request is invalid or expired."}
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        action = self.env["ai.sales.pending.action"].search([
            ("id", "=", action_id),
            ("action_token", "=", token_hash),
            ("user_id", "=", self.env.user.id),
            ("company_id", "=", self.env.company.id),
            ("session_id", "=", session.id),
            ("state", "=", "pending"),
        ], limit=1)
        if not action:
            return {"status": "invalid_request", "answer": "Confirmation request is invalid, expired, or already used."}
        action = action.try_lock_for_update()
        if not action:
            return {"status": "conflict", "answer": "This confirmation is already being processed."}
        action = self.env["ai.sales.pending.action"].search([
            ("id", "=", action_id),
            ("action_token", "=", token_hash),
            ("user_id", "=", self.env.user.id),
            ("company_id", "=", self.env.company.id),
            ("session_id", "=", session.id),
            ("state", "=", "pending"),
        ], limit=1)
        if not action:
            return {"status": "invalid_request", "answer": "Confirmation request is invalid, expired, or already used."}
        if action.expires_at < fields.Datetime.now():
            return {"status": "expired", "answer": "This preview has expired."}
        with internal_mutation():
            action.write({"state": "cancelled"})
            self.env["ai.sales.audit.log"].create({
                "user_id": self.env.user.id,
                "company_id": self.env.company.id,
                "session_id": session.id,
                "pending_action_id": action.id,
                "action_type": action.action_type,
                "target_model": "sale.order",
                "target_res_id": action.target_order_id.id if action.target_order_id else False,
                "status": "cancelled",
                "summary": "Quotation preview cancelled; no business record was changed.",
                "payload_hash": action.payload_hash,
            })
        return {"status": "cancelled", "answer": "Cancelled. No quotation was created or changed."}
