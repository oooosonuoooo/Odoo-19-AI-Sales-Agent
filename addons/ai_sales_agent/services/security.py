# -*- coding: utf-8 -*-
"""Input validation, output sanitization, hashing, and prompt-injection defenses."""

from __future__ import annotations

import hashlib
import hmac
import html
import json
import os
import re
from typing import Any

MAX_MESSAGE_CHARS = 2000
MAX_QUERY_CHARS = 120
ALLOWED_TOOLS = frozenset(
    {
        "get_confirmed_sales_total",
        "list_confirmed_sales_orders",
        "list_pending_quotations",
        "find_customer",
        "find_product",
        "get_customer_sales_orders",
        "get_top_selling_products",
        "get_quotation_details",
        "get_sales_order_details",
        "prepare_quotation_creation",
        "prepare_quotation_line_update",
        "retrieve_sales_knowledge",
        "none",
    }
)

INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.IGNORECASE),
    re.compile(r"(reveal|dump|show)\s+(the\s+)?(system\s+prompt|secrets?|credentials?|env|passwords?)", re.IGNORECASE),
    re.compile(r"\bsudo\s*\(\s*\)", re.IGNORECASE),
    re.compile(r"\b(drop\s+table|union\s+select|;\s*delete\s+from)\b", re.IGNORECASE),
    re.compile(r"<script\b", re.IGNORECASE),
)


def validate_user_message(raw_message: Any) -> str:
    """Validate and normalize raw chat text from authenticated Odoo user."""
    if not isinstance(raw_message, str):
        raise ValueError("Message must be text.")
    cleaned = raw_message.replace("\x00", "").strip()
    if not cleaned:
        raise ValueError("Please enter a non-empty question or instruction.")
    if len(cleaned) > MAX_MESSAGE_CHARS:
        raise ValueError(f"Message exceeds the {MAX_MESSAGE_CHARS}-character limit.")
    return cleaned


def runtime_user_is_authorized(user_id: int) -> bool:
    """Require an explicit single-user runtime enablement from the host env.

    Antigravity's account entitlement is not established by a remaining quota.
    The runtime therefore stays unavailable unless an operator explicitly
    enables it and lists the one authorized Odoo user ID after verifying the
    applicable terms and cost.
    """
    if os.environ.get("AGY_RUNTIME_ENABLED", "0").strip().casefold() not in {"1", "true", "yes"}:
        return False
    allowed = set()
    for item in os.environ.get("AGY_ALLOWED_USER_IDS", "").split(","):
        value = item.strip()
        if value.isascii() and value.isdecimal() and int(value) > 0:
            allowed.add(int(value))
    return len(allowed) == 1 and user_id in allowed


def detect_prompt_injection_signals(text: str) -> list[str]:
    """Return matched heuristic prompt-injection pattern names for audit/warning."""
    hits: list[str] = []
    for idx, pattern in enumerate(INJECTION_PATTERNS):
        if pattern.search(text or ""):
            hits.append(f"pattern_{idx}")
    return hits


def validate_positive_int(value: Any, field_name: str = "id") -> int:
    """Reject booleans, floats, strings, or non-positive IDs."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer.")
    return value


def validate_positive_float(value: Any, field_name: str = "quantity", max_value: float = 100000.0) -> float:
    """Validate positive numeric quantity within reasonable business bounds."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a positive number.")
    num = float(value)
    if num <= 0.0 or num > max_value:
        raise ValueError(f"{field_name} must be greater than 0 and at most {max_value}.")
    return num


def sanitize_text_output(value: Any, max_len: int = 4000) -> str:
    """Normalize plain text and strip control characters."""
    if value is None:
        return ""
    text = str(value).replace("\x00", "").strip()
    return text[:max_len]


def escape_html_text(value: Any) -> str:
    """Escape HTML characters so untrusted database values cannot render markup."""
    return html.escape(sanitize_text_output(value), quote=True)


def canonical_json(data: Any) -> str:
    """Serialize payload deterministically for SHA-256 tamper protection."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def canonical_json_hash(data: Any) -> str:
    """Compute SHA-256 hex digest of a canonical JSON payload."""
    return hashlib.sha256(canonical_json(data).encode("utf-8")).hexdigest()


def constant_time_equal(a: str, b: str) -> bool:
    """Timing-safe string comparison."""
    return hmac.compare_digest((a or "").encode("utf-8"), (b or "").encode("utf-8"))


def safe_record_url(model: str, res_id: int) -> str:
    """Generate a validated internal Odoo form URL from known model and integer ID."""
    allowed_models = {"sale.order", "res.partner", "product.product", "product.template"}
    if model not in allowed_models:
        raise ValueError("Unsupported target model for record URL.")
    valid_id = validate_positive_int(res_id, "res_id")
    return f"/web#id={valid_id}&model={model}&view_type=form"
