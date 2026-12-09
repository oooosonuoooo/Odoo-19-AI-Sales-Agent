"""Authenticated JSON-RPC endpoints for the native Odoo OWL client."""

from odoo import http, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request

from ..services.chat_service import ChatService
from ..services.security import sanitize_text_output


class AiSalesAgentController(http.Controller):
    def _service(self):
        user = request.env.user
        if not (
            user.has_group("ai_sales_agent.group_ai_sales_agent_user")
            or user.has_group("base.group_system")
        ):
            raise AccessError(_("You do not have access to the AI Sales Assistant."))
        return ChatService(request.env)

    @staticmethod
    def _safe_error(exc):
        if isinstance(exc, AccessError):
            return {"error": "Conversation or record not available."}
        if isinstance(exc, (UserError, ValidationError, ValueError)):
            return {"error": sanitize_text_output(exc, 500)}
        return {"error": "The Sales assistant could not complete this request."}

    @http.route("/ai_sales_agent/session/create", type="jsonrpc", auth="user", methods=["POST"])
    def create_session(self):
        try:
            service = self._service()
            session = service._session()
            return {"session_id": session.id, "messages": []}
        except (AccessError, UserError, ValidationError, ValueError) as exc:
            return self._safe_error(exc)

    @http.route("/ai_sales_agent/session/history", type="jsonrpc", auth="user", methods=["POST"], readonly=True)
    def session_history(self, session_id=None):
        try:
            return self._service().history(session_id)
        except (AccessError, UserError, ValidationError, ValueError) as exc:
            return self._safe_error(exc)

    @http.route("/ai_sales_agent/chat", type="jsonrpc", auth="user", methods=["POST"])
    def chat(self, session_id=None, message=None, request_id=None):
        try:
            return self._service().chat(session_id, message, request_id=request_id)
        except (AccessError, UserError, ValidationError, ValueError) as exc:
            return self._safe_error(exc)

    @http.route("/ai_sales_agent/action/confirm", type="jsonrpc", auth="user", methods=["POST"])
    def confirm(self, session_id=None, action_id=None, token=None):
        try:
            return self._service().confirm(session_id, action_id, token)
        except (AccessError, UserError, ValidationError, ValueError) as exc:
            return self._safe_error(exc)

    @http.route("/ai_sales_agent/action/cancel", type="jsonrpc", auth="user", methods=["POST"])
    def cancel(self, session_id=None, action_id=None, token=None):
        try:
            return self._service().cancel(session_id, action_id, token)
        except (AccessError, UserError, ValidationError, ValueError) as exc:
            return self._safe_error(exc)

    @http.route("/ai_sales_agent/report/page", type="jsonrpc", auth="user", methods=["POST"], readonly=True)
    def report_page(self, session_id=None, offset=0):
        try:
            return self._service().page(session_id, offset)
        except (AccessError, UserError, ValidationError, ValueError) as exc:
            return self._safe_error(exc)

    @http.route("/ai_sales_agent/health", type="jsonrpc", auth="user", methods=["POST"], readonly=True)
    def health(self):
        try:
            return self._service().health()
        except (AccessError, UserError, ValidationError, ValueError) as exc:
            return self._safe_error(exc)
