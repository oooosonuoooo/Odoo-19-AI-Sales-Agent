"""Permission-aware chat orchestration for the Odoo 19 Sales assistant."""

from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError

from ..models.internal import internal_mutation
from .action_service import QuotationActions
from .antigravity_adapter import AntigravityAdapter, AntigravityUnavailableError
from .intent_router import RoutedRequest, classify_request, validate_model_proposal
from .rag_engine import KnowledgeBase
from .sales_tools import SalesTools
from .security import (
    canonical_json,
    detect_prompt_injection_signals,
    runtime_user_is_authorized,
    sanitize_text_output,
    validate_user_message,
)


_KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "knowledge"
_KNOWLEDGE_LOCAL = threading.local()
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[int, list[float]] = {}
_RATE_LIMIT_PER_MINUTE = 20
_MAX_RATE_BUCKETS = 4096
_MAX_PAGE_SIZE = 100
_MAX_HISTORY = 500


class ChatService:
    """Handle user chat in the requesting user's ORM environment."""

    def __init__(self, env, adapter=None):
        self.env = env
        self.adapter = adapter or AntigravityAdapter()
        self.tools = SalesTools(env)
        self.actions = QuotationActions(env)

    def _check_rate_limit(self):
        now = time.monotonic()
        user_id = self.env.user.id
        with _RATE_LOCK:
            if user_id not in _RATE_BUCKETS and len(_RATE_BUCKETS) >= _MAX_RATE_BUCKETS:
                oldest_user = min(
                    _RATE_BUCKETS,
                    key=lambda candidate: _RATE_BUCKETS[candidate][0] if _RATE_BUCKETS[candidate] else now,
                )
                _RATE_BUCKETS.pop(oldest_user, None)
            samples = [stamp for stamp in _RATE_BUCKETS.get(user_id, []) if now - stamp < 60.0]
            if len(samples) >= _RATE_LIMIT_PER_MINUTE:
                _RATE_BUCKETS[user_id] = samples
                raise UserError("Too many requests. Please wait a minute and try again.")
            samples.append(now)
            _RATE_BUCKETS[user_id] = samples

    def _session(self, session_id=None):
        domain = [
            ("user_id", "=", self.env.user.id),
            ("company_id", "=", self.env.company.id),
            ("active", "=", True),
        ]
        if session_id is not None:
            if isinstance(session_id, bool) or not isinstance(session_id, int) or session_id <= 0:
                raise AccessError("Conversation not found.")
            domain.append(("id", "=", session_id))
            session = self.env["ai.sales.session"].search(domain, limit=1)
            if not session:
                raise AccessError("Conversation not found.")
            return session
        with internal_mutation():
            return self.env["ai.sales.session"].create({
                "name": "Sales Assistant — %s" % fields.Date.context_today(self.env.user).isoformat(),
                "user_id": self.env.user.id,
                "company_id": self.env.company.id,
            })

    @staticmethod
    def _decode_json(value, fallback):
        if not value:
            return fallback
        try:
            return json.loads(value)
        except (TypeError, json.JSONDecodeError):
            return fallback

    def _serialize_message(self, message):
        pending = None
        if message.pending_action_id:
            pending = self.actions.public_action(message.pending_action_id)
        return {
            "id": message.id,
            "role": message.role,
            "body_text": sanitize_text_output(message.body_text, 4000),
            "intent": sanitize_text_output(message.intent, 80),
            "tool_name": sanitize_text_output(message.tool_name, 80),
            "table_data": self._decode_json(message.table_data_json, []),
            "summary_cards": self._decode_json(message.summary_cards_json, []),
            "citations": self._decode_json(message.citations_json, []),
            "record_links": self._decode_json(message.record_links_json, []),
            "pending_action": pending,
            "is_error": bool(message.is_error),
        }

    def history(self, session_id):
        if not session_id:
            raise ValueError("A conversation ID is required.")
        session = self._session(session_id)
        messages = self.env["ai.sales.message"].search(
            [("session_id", "=", session.id)], order="create_date asc, id asc", limit=_MAX_HISTORY
        )
        return {"session_id": session.id, "messages": [self._serialize_message(row) for row in messages]}

    def _store_message(self, session, role, body, *, route=None, table_data=None,
                       summary_cards=None, citations=None, record_links=None,
                       pending_action_id=None, model_used=None, latency_ms=0,
                       is_error=False, intent=None, tool_name=None):
        values = {
            "session_id": session.id,
            "role": role,
            "body_text": sanitize_text_output(body, 4000),
            "intent": intent or (route.intent if route else False),
            "tool_name": tool_name or (route.tool_name if route else False),
            "table_data_json": canonical_json(table_data) if table_data is not None else False,
            "summary_cards_json": canonical_json(summary_cards) if summary_cards is not None else False,
            "citations_json": canonical_json(citations) if citations is not None else False,
            "record_links_json": canonical_json(record_links) if record_links is not None else False,
            "pending_action_id": pending_action_id or False,
            "model_used": sanitize_text_output(model_used, 80) or False,
            "latency_ms": max(0, min(int(latency_ms or 0), 600000)),
            "is_error": bool(is_error),
        }
        with internal_mutation():
            return self.env["ai.sales.message"].create(values)

    def _worker_intent(self, routed, session):
        if not runtime_user_is_authorized(self.env.user.id):
            raise AntigravityUnavailableError(
                "RUNTIME_DISABLED",
                "Antigravity is disabled until an entitled user is explicitly configured.",
                retryable=False,
            )
        result = self.adapter.infer_intent(
            routed.safe_prompt,
            session_context={
                "has_last_quotation": bool(session.last_quotation_id),
                "has_pending_confirmation": bool(session.pending_action_ids.filtered(lambda a: a.state == "pending")),
            },
        )
        payload = result.get("result") or {}
        try:
            proposed_route = validate_model_proposal(routed, payload)
        except (TypeError, ValueError) as exc:
            raise AntigravityUnavailableError(
                "INVALID_INTENT_PROPOSAL",
                "The runtime returned an invalid operation proposal. Please rephrase the request.",
                retryable=False,
            ) from exc
        return result, proposed_route

    @staticmethod
    def _safe_number(value, symbol=""):
        return "%s%.2f" % (symbol or "", float(value or 0.0))

    def _read_result(self, session, routed):
        args = routed.args
        tool = routed.tool_name
        if tool == "get_confirmed_sales_total":
            data = self.tools.confirmed_sales_total(
                period=args.get("period", "yesterday"),
                start_date=args.get("start_date"), end_date=args.get("end_date"),
            )
            period = data["period"]
            currency_totals = data.get("currencies", [])
            if not currency_totals:
                body = "No confirmed sales orders were found for %s (%s, %s)." % (
                    period.get("start_date") or "all time", period.get("timezone", "UTC"), self.env.company.display_name,
                )
            else:
                amounts = "; ".join(
                    "%s %s across %s order(s)" % (
                        self._safe_number(row["amount_total"], row.get("currency_symbol")),
                        row.get("currency_code"), row.get("order_count"),
                    ) for row in currency_totals
                )
                body = (
                    "Confirmed order value for %s through %s (%s): %s. "
                    "This is the tax-included order total, not invoiced revenue or payments; currencies are kept separate."
                ) % (period.get("start_date"), period.get("end_date"), period.get("timezone"), amounts)
            cards = [{"label": row.get("currency_code"), "value": self._safe_number(row["amount_total"], row.get("currency_symbol"))}
                     for row in currency_totals]
            return body, currency_totals, cards, [], []

        if tool == "list_confirmed_sales_orders":
            data = self.tools.list_confirmed_sales_orders(
                period=args.get("period", "this_month"), offset=args.get("offset", 0),
                limit=min(int(args.get("limit", 20)), _MAX_PAGE_SIZE),
                start_date=args.get("start_date"), end_date=args.get("end_date"),
            )
            with internal_mutation():
                session.write({"last_report_tool": tool, "last_report_args_json": canonical_json({"period": args.get("period", "this_month")})})
            count = len(data["records"])
            period = data.get("period") or {}
            body = "Showing %s confirmed sales order(s) for %s to %s (%s)." % (
                count, period.get("start_date"), period.get("end_date"), period.get("timezone"),
            )
            if data.get("next_offset") is not None:
                body += " More permitted records are available on the next page."
            links = [{"label": row["reference"], "url": row["url"]} for row in data["records"]]
            return body, data["records"], [], [], links

        if tool == "list_pending_quotations":
            data = self.tools.list_pending_quotations(
                offset=args.get("offset", 0), limit=min(int(args.get("limit", 20)), _MAX_PAGE_SIZE)
            )
            with internal_mutation():
                session.write({"last_report_tool": tool, "last_report_args_json": "{}"})
            count = len(data["records"])
            body = "Showing %s permitted pending quotation(s). Only draft and sent quotations are included." % count
            if data.get("next_offset") is not None:
                body += " More permitted records are available on the next page."
            links = [{"label": row["reference"], "url": row["url"]} for row in data["records"]]
            return body, data["records"], [], [], links

        if tool == "get_customer_sales_orders":
            result = self.tools.find_customer(args.get("customer_query", ""))
            if result.get("status") == "clarification_required":
                choices = [row.get("display_name") or row.get("name") for row in result.get("matches", [])]
                body = "I found more than one matching customer. Which one do you mean? " + "; ".join(choices)
                return body, result.get("matches", []), [], [], []
            if result.get("status") != "found":
                return "I couldn't find a matching customer in records you can access.", [], [], [], []
            partner_id = int(result["record"]["id"])
            data = self.tools.customer_sales_orders(partner_id, offset=args.get("offset", 0), limit=args.get("limit", 20))
            body = "Showing %s confirmed sales order(s) for %s." % (len(data["records"]), data.get("customer", "the selected customer"))
            if data.get("next_offset") is not None:
                body += " More permitted records are available on the next page."
            links = [{"label": row["reference"], "url": row["url"]} for row in data["records"]]
            return body, data["records"], [], [], links

        if tool == "get_top_selling_products":
            data = self.tools.top_selling_products(
                period=args.get("period", "this_month"),
                limit=min(int(args.get("limit", 5)), 20),
                start_date=args.get("start_date"), end_date=args.get("end_date"),
                mine_only=bool(args.get("mine_only")),
            )
            if data.get("status") != "ok":
                return sanitize_text_output(data.get("message") or "The product ranking could not be produced safely."), [], [], [], []
            body = "Top products are ranked as separate variants by confirmed quantity, converted to each variant's base unit."
            if data.get("scope") == "authenticated_salesperson_orders":
                body += " This 'my' report includes only orders assigned to your salesperson record."
            links = [{"label": row["product"], "url": row["url"]} for row in data["records"]]
            return body, data["records"], [], [], links

        if tool == "get_quotation_details":
            order = session.last_quotation_id
            if not order:
                return "This conversation has no recently created quotation to show.", [], [], [], []
            data = self.tools.get_order_details(order_id=order.id, expected_states=["draft", "sent"])
            if data.get("status") != "found":
                return "The recent quotation is no longer visible or is no longer in quotation state.", [], [], [], []
            record = data["record"]
            body = "Current details for quotation %s (%s)." % (record["reference"], record["status_label"])
            summary = [{"label": "Total", "value": self._safe_number(record["amount_total"], record.get("currency_symbol"))},
                       {"label": "Currency", "value": record.get("currency", "") }]
            return body, record.get("lines", []), summary, [], [{"label": record["reference"], "url": record["url"]}]

        return "That Sales report is not available.", [], [], [], []

    @staticmethod
    def _knowledge_query(response_kind):
        return {
            "knowledge_create": "How to create an Odoo 19 sales quotation customer products order lines save",
            "knowledge_difference": "quotation draft sent compared with confirmed sales order state sale",
            "knowledge_priority": "x_delivery_priority custom field normal high urgent",
        }.get(response_kind, "Odoo 19 Sales workflow")

    def _knowledge_result(self, routed):
        kb = getattr(_KNOWLEDGE_LOCAL, "base", None)
        if kb is None:
            kb = KnowledgeBase(_KNOWLEDGE_DIR)
            _KNOWLEDGE_LOCAL.base = kb
        else:
            kb.rebuild_index(force=False)
        results = kb.search(self._knowledge_query(routed.response_kind), top_k=4)
        if not results:
            return "I couldn't find a matching versioned Odoo Sales source in the local knowledge base.", [], []
        local_only = all(item.get("source_kind") == "local" for item in results)
        if local_only:
            # Project-local custom-field documentation remains inside Odoo;
            # the answer is a bounded excerpt from the local RAG index.
            answer = "Project-local source excerpt:\n\n" + sanitize_text_output(results[0].get("text"), 3000)
        else:
            public_results = [item for item in results if item.get("source_kind") != "local"]
            synthesis = self.adapter.synthesize_knowledge(
                self._knowledge_query(routed.response_kind), public_results
            )
            payload = synthesis.get("result") or {}
            answer = sanitize_text_output(payload.get("answer_text"), 3500)
            if not answer:
                answer = "I found relevant local Sales documentation, but could not produce a grounded summary."
        citations = []
        for item in results:
            citation = item.get("citation") or {}
            citations.append({
                "title": item.get("title", "Odoo Sales knowledge"),
                "source_file": item.get("source_file", ""),
                "section": item.get("section", ""),
                "source_url": item.get("source_url", ""),
                "version": item.get("knowledge_version") or item.get("version", ""),
                "source_kind": citation.get("source_kind", item.get("source_kind", "external")),
            })
        return answer, results, citations

    @staticmethod
    def _expected_intent(route):
        return route.intent

    def _dispatch(self, session, routed, request_id):
        if routed.response_kind == "cancel_clarification":
            with internal_mutation():
                session.write({"pending_clarification_json": False})
            return "Okay. I cleared that clarification; no quotation was changed.", [], [], [], [], None
        if routed.response_kind == "clarification":
            if session.pending_clarification_json:
                body = "Please choose whether to increase the existing quotation line or add a separate line."
            else:
                body = "Please include the customer, product, quantity, and target draft quotation so I can prepare a precise preview."
            return body, [], [], [], [], None
        if routed.response_kind == "resume_update":
            result = self.actions.resolve_update_clarification(session, request_id, routed.args["line_mode"])
            return self._action_response(result)
        if routed.tool_name == "retrieve_sales_knowledge":
            answer, _results, citations = self._knowledge_result(routed)
            return answer, [], [], citations, [], None
        if routed.tool_name == "prepare_quotation_creation":
            return self._action_response(self.actions.prepare_create(session, request_id, routed.args))
        if routed.tool_name == "prepare_quotation_line_update":
            return self._action_response(self.actions.prepare_update(session, request_id, routed.args))
        if routed.tool_name == "none":
            return "I can help with sales reports, quotations, and Odoo Sales workflows. Please ask about one of those.", [], [], [], [], None
        return self._read_result(session, routed) + (None,)

    @staticmethod
    def _action_response(result):
        status = result.get("status")
        answer = sanitize_text_output(result.get("answer"), 3000)
        if status == "pending_confirmation":
            pending = result.get("pending_action")
            preview = pending.get("preview", {}) if pending else {}
            lines = preview.get("lines", [])
            body = (
                "Review this draft quotation preview. It will not be saved until you confirm. "
                "Customer: %s. Total: %s%s %s."
            ) % (
                preview.get("customer", ""), preview.get("currency_symbol", ""),
                float(preview.get("amount_total", 0.0)), preview.get("currency", ""),
            )
            if lines:
                body += " Line count: %s. Delivery priority: %s." % (len(lines), preview.get("delivery_priority", "normal"))
            return body, [], [preview], [], [], pending
        return answer or "I need one more detail before I can prepare that quotation.", result.get("choices", []), [], [], [], None

    def _audit_injection(self, session, signals):
        with internal_mutation():
            self.env["ai.sales.audit.log"].create({
                "user_id": self.env.user.id,
                "company_id": self.env.company.id,
                "session_id": session.id,
                "action_type": "prompt_injection_signal",
                "status": "security_alert",
                "summary": "Prompt-injection heuristic matched: %s" % ",".join(signals[:5]),
            })

    def chat(self, session_id, raw_message, request_id=None):
        self._check_rate_limit()
        message_text = validate_user_message(raw_message)
        session = self._session(session_id)
        request_id = str(request_id or uuid.uuid4())
        self._store_message(session, "user", message_text)
        signals = detect_prompt_injection_signals(message_text)
        if signals:
            self._audit_injection(session, signals)
            routed = RoutedRequest(
                "out_of_scope", "none", {},
                "Request class: out_of_scope. Expected allowlisted tool: none. The original user text is withheld. "
                "Return none with empty arguments.",
                "unsupported",
            )
        else:
            try:
                routed = classify_request(
                    message_text,
                    has_last_quotation=bool(session.last_quotation_id),
                    has_pending_clarification=bool(session.pending_clarification_json),
                )
            except ValueError as exc:
                response = str(exc)
                assistant = self._store_message(session, "assistant", response, is_error=True)
                return {"session_id": session.id, "messages": [self._serialize_message(assistant)]}

        started = time.monotonic()
        model_name = None
        try:
            inference, proposed_route = self._worker_intent(routed, session)
            model_name = inference.get("model")
            if signals:
                # A local injection signal can never trigger a model-proposed
                # operation, even if the provider returns an allowed tool.
                proposed_route = RoutedRequest(
                    "out_of_scope", "none", {}, routed.safe_prompt, "unsupported", {},
                )
            body, table_data, cards, citations, links, pending = self._dispatch(
                session, proposed_route, request_id
            )
            if signals:
                body = "I can help with supported Odoo Sales questions. I did not run a report or quotation action for that message."
                table_data, cards, citations, links, pending = [], [], [], [], None
            pending_id = pending.get("id") if pending else None
            with internal_mutation():
                session.write({"last_intent": proposed_route.intent})
            assistant = self._store_message(
                session, "assistant", body, route=proposed_route, table_data=table_data,
                summary_cards=cards, citations=citations, record_links=links,
                pending_action_id=pending_id, model_used=model_name,
                latency_ms=int((time.monotonic() - started) * 1000),
            )
        except AntigravityUnavailableError as exc:
            assistant = self._store_message(
                session, "assistant", exc.message, route=routed, is_error=True,
                latency_ms=int((time.monotonic() - started) * 1000),
            )
        except (AccessError, ValidationError, UserError, ValueError) as exc:
            # Keep errors generic so an access denial cannot expose a hidden
            # record name or the underlying ORM domain.
            body = "That request could not be completed safely. Check record access and try again."
            assistant = self._store_message(
                session, "assistant", body, route=routed, is_error=True,
                latency_ms=int((time.monotonic() - started) * 1000),
            )
        except Exception:
            assistant = self._store_message(
                session, "assistant", "The Sales assistant encountered an internal error. No model-provided write was applied.",
                route=routed, is_error=True, latency_ms=int((time.monotonic() - started) * 1000),
            )
        return {"session_id": session.id, "messages": [self._serialize_message(assistant)]}

    def confirm(self, session_id, action_id, token):
        session = self._session(session_id)
        result = self.actions.confirm(session, action_id, token)
        body = sanitize_text_output(result.get("answer"), 3000)
        links = [{"label": result.get("record", {}).get("reference", "Open quotation"), "url": result["url"]}] if result.get("url") else []
        table_data = result.get("record", {}).get("lines", []) if result.get("record") else []
        assistant = self._store_message(
            session, "assistant", body, table_data=table_data, record_links=links,
            intent="confirm_quotation", tool_name="prepare_quotation_creation",
            is_error=result.get("status") not in {"executed"},
        )
        return {"session_id": session.id, "messages": [self._serialize_message(assistant)], "result": result}

    def cancel(self, session_id, action_id, token):
        session = self._session(session_id)
        result = self.actions.cancel(session, action_id, token)
        assistant = self._store_message(
            session, "assistant", sanitize_text_output(result.get("answer"), 1000),
            intent="cancel_quotation_preview", tool_name="none",
            is_error=result.get("status") != "cancelled",
        )
        return {"session_id": session.id, "messages": [self._serialize_message(assistant)], "result": result}

    def page(self, session_id, offset):
        session = self._session(session_id)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0 or offset > 100000:
            raise ValueError("Invalid page offset.")
        tool = session.last_report_tool
        args = self._decode_json(session.last_report_args_json, {})
        if tool == "list_confirmed_sales_orders":
            data = self.tools.list_confirmed_sales_orders(period=args.get("period", "this_month"), offset=offset, limit=20)
        elif tool == "list_pending_quotations":
            data = self.tools.list_pending_quotations(offset=offset, limit=20)
        else:
            raise ValueError("No paginated Sales report is active in this conversation.")
        links = [{"label": row["reference"], "url": row["url"]} for row in data["records"]]
        return {"session_id": session.id, "records": data["records"], "next_offset": data.get("next_offset"), "record_links": links}

    def health(self):
        if not runtime_user_is_authorized(self.env.user.id):
            return {"available": False, "reason": "Runtime disabled until an entitled user is explicitly configured."}
        result = self.adapter.health()
        return {"available": bool(result.get("ok")), "reason": "Ready" if result.get("ok") else "Runtime worker is offline."}
