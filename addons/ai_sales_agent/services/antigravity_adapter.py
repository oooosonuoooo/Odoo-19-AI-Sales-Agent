# -*- coding: utf-8 -*-
"""Odoo-side adapter for the isolated Antigravity CLI Unix-socket runtime worker."""

from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import os
import socket
import time
from typing import Any


class AntigravityUnavailableError(Exception):
    """Raised when the real Antigravity worker cannot process a request."""

    def __init__(self, code: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


class _UnixHTTPConnection(http.client.HTTPConnection):
    """HTTP/1.1 client speaking strictly over a local Unix domain socket."""

    def __init__(self, socket_path: str, timeout: int = 90):
        super().__init__("localhost", timeout=timeout)
        self.socket_path = socket_path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.socket_path)


class AntigravityAdapter:
    """HMAC-authenticated client for the isolated Antigravity CLI runtime worker."""

    def __init__(
        self,
        socket_path: str | None = None,
        shared_secret: str | None = None,
        timeout_seconds: int | None = None,
    ):
        self.socket_path = (
            socket_path
            or os.environ.get("AGY_WORKER_SOCKET")
            or "/run/ai-sales-agent/antigravity.sock"
        )
        self.shared_secret = (
            shared_secret
            or os.environ.get("AGY_WORKER_SHARED_SECRET")
            or ""
        ).strip()
        self.timeout_seconds = timeout_seconds or int(os.environ.get("AGY_HTTP_TIMEOUT", "95"))

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        if not os.path.exists(self.socket_path):
            raise AntigravityUnavailableError(
                "WORKER_OFFLINE",
                "Antigravity AI runtime worker is offline. Start the worker service and try again.",
                retryable=True,
            )

        body = b""
        headers: dict[str, str] = {"Accept": "application/json"}
        if payload is not None:
            if not self.shared_secret:
                raise AntigravityUnavailableError(
                    "WORKER_MISCONFIGURED",
                    "Antigravity worker shared secret is not configured in the Odoo environment.",
                    retryable=False,
                )
            body = json.dumps(payload).encode("utf-8")
            ts = str(int(time.time()))
            sig = hmac.new(
                self.shared_secret.encode("utf-8"),
                f"{ts}.".encode("utf-8") + body,
                hashlib.sha256,
            ).hexdigest()
            headers["Content-Type"] = "application/json"
            headers["X-Worker-Timestamp"] = ts
            headers["X-Worker-Signature"] = sig

        conn = _UnixHTTPConnection(self.socket_path, timeout=self.timeout_seconds)
        try:
            conn.request(method, path, body=body if payload is not None else None, headers=headers)
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8", errors="replace")
        except (OSError, http.client.HTTPException, TimeoutError) as exc:
            raise AntigravityUnavailableError(
                "WORKER_CONNECTION_ERROR",
                f"Failed to communicate with Antigravity worker: {exc}",
                retryable=True,
            ) from exc
        finally:
            conn.close()

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise AntigravityUnavailableError(
                "WORKER_INVALID_RESPONSE",
                "Antigravity worker returned non-JSON output.",
                retryable=True,
            ) from exc

        if resp.status >= 400 or not data.get("ok"):
            raise AntigravityUnavailableError(
                str(data.get("error_code") or f"HTTP_{resp.status}"),
                str(data.get("error") or "Antigravity runtime returned an error."),
                retryable=bool(data.get("retryable", resp.status in (429, 503, 504))),
            )
        return data

    def health(self) -> dict[str, Any]:
        """Return live worker health, sandbox status, and available models."""
        try:
            return self._request("GET", "/health")
        except AntigravityUnavailableError as exc:
            return {
                "ok": False,
                "error_code": exc.code,
                "error": exc.message,
                "retryable": exc.retryable,
            }

    def infer_intent(
        self,
        user_message: str,
        session_context: dict[str, Any] | None = None,
        task_type: str = "intent_classification",
    ) -> dict[str, Any]:
        """Classify intent and extract allowlisted tool arguments via Antigravity CLI."""
        return self._request(
            "POST",
            "/v1/infer",
            payload={
                "mode": "intent",
                "task_type": task_type,
                "user_message": user_message,
                "session_context": session_context or {},
            },
        )

    def synthesize_knowledge(
        self,
        user_message: str,
        snippets: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Synthesize a grounded functional answer from retrieved static Sales docs."""
        return self._request(
            "POST",
            "/v1/infer",
            payload={
                "mode": "knowledge_qa",
                "task_type": "knowledge_qa",
                "user_message": user_message,
                "knowledge_snippets": snippets,
            },
        )
