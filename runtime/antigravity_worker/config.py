"""Configuration and cost-aware model routing for Antigravity CLI runtime."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

AVAILABLE_MODELS = (
    "gemini-4-hydrogen-low",
    "gemini-4-hydrogen-medium",
    "gemini-4-hydrogen-high",
    "gemini-4-hydrogen-xhigh",
)

SIMPLE_TASKS = frozenset(
    {
        "intent_classification",
        "simple_read",
        "knowledge_qa",
        "follow_up_resolution",
    }
)

COMPLEX_TASKS = frozenset(
    {
        "complex_quotation",
        "multi_item_write",
        "disambiguation",
        "multi_turn_planning",
    }
)


@dataclass(frozen=True)
class WorkerConfig:
    """Immutable runtime worker settings loaded from environment."""

    socket_path: Path
    tcp_host: str
    tcp_port: int
    shared_secret: str
    agy_bin: str
    bwrap_bin: str
    enable_bwrap: bool
    isolated_home: Path
    default_model: str
    complex_model: str
    timeout_seconds: int
    max_concurrency: int
    rate_limit_per_min: int
    max_prompt_chars: int = 12000

    @classmethod
    def from_env(cls) -> "WorkerConfig":
        project_root = Path(__file__).resolve().parents[2]
        default_sock = project_root / "runtime" / "sockets" / "antigravity.sock"
        default_home = project_root / "runtime" / "antigravity_home"
        secret = os.environ.get("AGY_WORKER_SHARED_SECRET", "").strip()
        if not secret:
            raise ValueError("AGY_WORKER_SHARED_SECRET must be set and non-empty.")

        default_model = os.environ.get("AGY_DEFAULT_MODEL", "gemini-4-hydrogen-low").strip()
        complex_model = os.environ.get("AGY_COMPLEX_MODEL", "gemini-4-hydrogen-medium").strip()
        if default_model not in AVAILABLE_MODELS:
            default_model = "gemini-4-hydrogen-low"
        if complex_model not in AVAILABLE_MODELS:
            complex_model = "gemini-4-hydrogen-medium"

        return cls(
            socket_path=Path(os.environ.get("AGY_WORKER_HOST_SOCKET") or os.environ.get("AGY_WORKER_SOCKET", str(default_sock))),
            tcp_host=os.environ.get("AGY_WORKER_TCP_HOST", "127.0.0.1"),
            tcp_port=int(os.environ.get("AGY_WORKER_TCP_PORT", "8791")),
            shared_secret=secret,
            agy_bin=os.environ.get("AGY_BIN", "/home/sonu/.local/bin/agy"),
            bwrap_bin=os.environ.get("BWRAP_BIN", "/usr/bin/bwrap"),
            enable_bwrap=os.environ.get("AGY_ENABLE_BWRAP", "True").lower() in ("1", "true", "yes"),
            isolated_home=Path(os.environ.get("AGY_ISOLATED_HOME", str(default_home))),
            default_model=default_model,
            complex_model=complex_model,
            timeout_seconds=max(10, min(120, int(os.environ.get("AGY_TIMEOUT_SECONDS", "45")))),
            max_concurrency=max(1, min(4, int(os.environ.get("AGY_MAX_CONCURRENCY", "2")))),
            rate_limit_per_min=max(1, min(120, int(os.environ.get("AGY_RATE_LIMIT_PER_MIN", "20")))),
        )


def select_model(task_type: str, user_message: str, config: WorkerConfig) -> tuple[str, str]:
    """Select an available Antigravity model using deterministic cost-aware routing.

    Returns (model_id, routing_reason).
    """
    msg = (user_message or "").strip()
    lower = msg.lower()
    if task_type in COMPLEX_TASKS:
        return config.complex_model, f"complex_task:{task_type}"
    # Multi-item quotation or compound request heuristic
    if len(msg) > 280 or (lower.count(" and ") >= 2 and any(k in lower for k in ("create", "add", "update", "quotation", "quote"))):
        return config.complex_model, "compound_or_long_write_request"
    return config.default_model, f"lightweight_task:{task_type or 'intent_classification'}"
