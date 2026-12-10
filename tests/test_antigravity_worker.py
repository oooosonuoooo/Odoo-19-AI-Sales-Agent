"""Unit and reliability tests for the isolated Antigravity CLI runtime worker."""

from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import os
import socket
import subprocess
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from runtime.antigravity_worker.config import WorkerConfig, select_model
from runtime.antigravity_worker.runner import (
    AntigravityRunner,
    WorkerError,
    extract_json_object,
    validate_structured_response,
)
from runtime.antigravity_worker.server import ThreadingUnixHTTPServer, make_handler, verify_hmac_signature


def _make_config(tmp_path: Path, rate_limit: int = 20, max_concurrency: int = 2, enable_bwrap: bool = True) -> WorkerConfig:
    return WorkerConfig(
        socket_path=tmp_path / "worker.sock",
        tcp_host="127.0.0.1",
        tcp_port=8791,
        shared_secret="test-secret-key-12345",
        agy_bin="/home/sonu/.local/bin/agy",
        bwrap_bin="/usr/bin/bwrap",
        enable_bwrap=enable_bwrap,
        isolated_home=tmp_path / "isolated_home",
        default_model="gemini-4-hydrogen-low",
        complex_model="gemini-4-hydrogen-medium",
        timeout_seconds=30,
        max_concurrency=max_concurrency,
        rate_limit_per_min=rate_limit,
    )


def test_hmac_signature_and_replay_protection() -> None:
    secret = "super-secret"
    body = b'{"mode":"intent","user_message":"hi"}'
    ts_now = str(int(time.time()))
    sig = hmac.new(secret.encode(), f"{ts_now}.".encode() + body, hashlib.sha256).hexdigest()

    assert verify_hmac_signature(secret, ts_now, sig, body) is True
    assert verify_hmac_signature(secret, ts_now, sig, b'{"tampered":true}') is False
    assert verify_hmac_signature(secret, str(int(time.time()) - 120), sig, body) is False
    assert verify_hmac_signature(secret, "not-an-int", sig, body) is False

    nonce = "nonce-123"
    sig_nonce = hmac.new(secret.encode(), f"{ts_now}.{nonce}.".encode() + body, hashlib.sha256).hexdigest()
    assert verify_hmac_signature(secret, ts_now, sig_nonce, body, nonce_header=nonce) is True
    assert verify_hmac_signature(secret, ts_now, sig_nonce, body, nonce_header="wrong") is False


def test_cost_aware_model_routing(tmp_path: Path) -> None:
    cfg = _make_config(tmp_path)
    m1, r1 = select_model("simple_read", "What was yesterday's confirmed sales order value?", cfg)
    assert m1 == "gemini-4-hydrogen-low"
    assert "lightweight" in r1

    m2, r2 = select_model("complex_quotation", "Create a quotation for ABC Enterprises with 10 units of Product A", cfg)
    assert m2 == "gemini-4-hydrogen-medium"
    assert "complex_task" in r2


def test_extract_and_validate_structured_response() -> None:
    fenced = '```json\n{"intent":"read_sales","tool_name":"get_confirmed_sales_total","arguments":{"period":"yesterday"},"clarification_needed":false,"clarification_question":"","proposed_action_summary":""}\n```'
    parsed = extract_json_object(fenced)
    validated = validate_structured_response(parsed, "intent")
    assert validated["tool_name"] == "get_confirmed_sales_total"

    with pytest.raises(WorkerError) as exc_tool:
        validate_structured_response({"intent": "read_sales", "tool_name": "execute_arbitrary_sql"}, "intent")
    assert exc_tool.value.code == "INVALID_AI_TOOL"

    with pytest.raises(WorkerError) as exc_intent:
        validate_structured_response({"intent": "sudo_shell", "tool_name": "none"}, "intent")
    assert exc_intent.value.code == "INVALID_AI_INTENT"


def test_bwrap_command_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = _make_config(tmp_path, enable_bwrap=True)
    runner = AntigravityRunner(cfg)
    runtime_dir = tmp_path / "xdg-runtime"
    runtime_dir.mkdir()
    bus_socket = runtime_dir / "bus"
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(bus_socket))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime_dir))
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", f"unix:path={bus_socket},guid=fixture")
    if Path("/usr/bin/bwrap").is_file() and os.access("/usr/bin/bwrap", os.X_OK):
        cmd, env, cwd = runner._build_command_and_env("test prompt", "gemini-4-hydrogen-low")
        assert cmd[0] == "/usr/bin/bwrap"
        assert "--clearenv" in cmd
        assert "--sandbox" in cmd
        assert "--disable-slash-commands" in cmd
        assert "--unshare-pid" in cmd
        assert "--unshare-ipc" in cmd
        assert "--unshare-uts" in cmd
        assert env == {"PATH": "/usr/local/bin:/usr/bin:/bin"}
        assert "DBUS_SESSION_BUS_ADDRESS" in cmd
        assert f"unix:path={bus_socket},guid=fixture" in cmd
        assert str(bus_socket) in cmd
    else:
        with pytest.raises(WorkerError) as exc:
            runner._build_command_and_env("test prompt", "gemini-4-hydrogen-low")
        assert exc.value.code == "SANDBOX_UNAVAILABLE"
    if Path("/usr/bin/bwrap").is_file() and os.access("/usr/bin/bwrap", os.X_OK):
        assert (cfg.isolated_home / ".gemini" / "settings.json").read_text(encoding="utf-8").strip() == '{"mcpServers": {}}'
    else:
        assert not cfg.isolated_home.exists()
    listener.close()


def test_runner_fails_closed_if_bwrap_is_disabled_or_missing(tmp_path: Path) -> None:
    cfg = _make_config(tmp_path)
    disabled = AntigravityRunner(replace(cfg, enable_bwrap=False))
    missing = AntigravityRunner(replace(cfg, bwrap_bin=str(tmp_path / "missing-bwrap")))

    for runner in (disabled, missing):
        with pytest.raises(WorkerError) as exc:
            runner._build_command_and_env("test prompt", "gemini-4-hydrogen-low")
        assert exc.value.code == "SANDBOX_UNAVAILABLE"


def test_runner_fails_closed_without_authorized_keyring_socket(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _make_config(tmp_path)
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "missing-runtime"))
    monkeypatch.setenv(
        "DBUS_SESSION_BUS_ADDRESS",
        f"unix:path={tmp_path / 'missing-runtime' / 'bus'}",
    )
    with pytest.raises(WorkerError) as exc:
        AntigravityRunner(cfg)._build_command_and_env("test prompt", "gemini-4-hydrogen-low")
    assert exc.value.code == "DBUS_UNAVAILABLE"


def test_runner_handles_success_and_all_failure_modes(tmp_path: Path) -> None:
    cfg = _make_config(tmp_path)

    def ok_runner(cmd, env, cwd, timeout):
        outer = {
            "conversation_id": "conv-123",
            "status": "SUCCESS",
            "response": json.dumps(
                {
                    "intent": "read_sales",
                    "tool_name": "list_pending_quotations",
                    "arguments": {"page": 1},
                    "clarification_needed": False,
                    "clarification_question": "",
                    "proposed_action_summary": "List pending quotations",
                }
            ),
            "usage": {"input_tokens": 100, "output_tokens": 30, "total_tokens": 130},
        }
        return subprocess.CompletedProcess(cmd, 0, json.dumps(outer), "")

    runner = AntigravityRunner(cfg, subprocess_runner=ok_runner)
    res = runner.infer({"mode": "intent", "user_message": "Show pending quotations"})
    assert res["ok"] is True
    assert res["result"]["tool_name"] == "list_pending_quotations"
    assert runner.stats.snapshot()["succeeded"] == 1

    # Timeout failure
    def timeout_runner(cmd, env, cwd, timeout):
        raise subprocess.TimeoutExpired(cmd, timeout)

    runner_to = AntigravityRunner(cfg, subprocess_runner=timeout_runner)
    with pytest.raises(WorkerError) as exc_to:
        runner_to.infer({"mode": "intent", "user_message": "test"})
    assert exc_to.value.code == "CLI_TIMEOUT"
    assert exc_to.value.status_code == 504

    # Auth failure
    def auth_runner(cmd, env, cwd, timeout):
        return subprocess.CompletedProcess(
            cmd, 1, json.dumps({"status": "ERROR", "error": "You are not logged into Antigravity."}), ""
        )

    runner_auth = AntigravityRunner(cfg, subprocess_runner=auth_runner)
    with pytest.raises(WorkerError) as exc_auth:
        runner_auth.infer({"mode": "intent", "user_message": "test"})
    assert exc_auth.value.code == "AUTH_UNAVAILABLE"

    # Quota failure
    def quota_runner(cmd, env, cwd, timeout):
        return subprocess.CompletedProcess(
            cmd, 1, json.dumps({"status": "ERROR", "error": "RESOURCE_EXHAUSTED: quota exceeded"}), ""
        )

    runner_quota = AntigravityRunner(cfg, subprocess_runner=quota_runner)
    with pytest.raises(WorkerError) as exc_q:
        runner_quota.infer({"mode": "intent", "user_message": "test"})
    assert exc_q.value.code == "QUOTA_EXHAUSTED"
    assert exc_q.value.status_code == 429

    # Malformed AI response
    def bad_json_runner(cmd, env, cwd, timeout):
        return subprocess.CompletedProcess(
            cmd, 0, json.dumps({"status": "SUCCESS", "response": "Not JSON at all!"}), ""
        )

    runner_bad = AntigravityRunner(cfg, subprocess_runner=bad_json_runner)
    with pytest.raises(WorkerError) as exc_bad:
        runner_bad.infer({"mode": "intent", "user_message": "test"})
    assert exc_bad.value.code == "MALFORMED_AI_JSON"


def test_rate_limiting_and_unix_socket_ipc(tmp_path: Path) -> None:
    cfg = _make_config(tmp_path, rate_limit=2)

    def ok_runner(cmd, env, cwd, timeout):
        outer = {
            "conversation_id": "conv-sock",
            "status": "SUCCESS",
            "response": json.dumps(
                {
                    "intent": "read_sales",
                    "tool_name": "get_confirmed_sales_total",
                    "arguments": {"period": "yesterday"},
                    "clarification_needed": False,
                    "clarification_question": "",
                    "proposed_action_summary": "",
                }
            ),
            "usage": {"input_tokens": 50, "output_tokens": 20, "total_tokens": 70},
        }
        return subprocess.CompletedProcess(cmd, 0, json.dumps(outer), "")

    runner = AntigravityRunner(cfg, subprocess_runner=ok_runner)
    server = ThreadingUnixHTTPServer(str(cfg.socket_path), make_handler(runner, cfg.shared_secret))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        class UnixConn(http.client.HTTPConnection):
            def __init__(self, sock_path: str):
                super().__init__("localhost")
                self.sock_path = sock_path

            def connect(self) -> None:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.connect(self.sock_path)

        def post_infer(signed: bool = True, nonce: str | None = None):
            conn = UnixConn(str(cfg.socket_path))
            body = json.dumps({"mode": "intent", "user_message": "Yesterday sales"}).encode()
            ts = str(int(time.time()))
            use_nonce = nonce if nonce is not None else f"n-{time.monotonic_ns()}"
            msg = f"{ts}.{use_nonce}.".encode() + body
            sig = hmac.new(cfg.shared_secret.encode(), msg, hashlib.sha256).hexdigest() if signed else "bad"
            conn.request(
                "POST",
                "/v1/infer",
                body=body,
                headers={
                    "X-Worker-Timestamp": ts,
                    "X-Worker-Nonce": use_nonce,
                    "X-Worker-Signature": sig,
                    "Content-Type": "application/json",
                },
            )
            resp = conn.getresponse()
            data = json.loads(resp.read().decode())
            conn.close()
            return resp.status, data

        # Unauthorized rejected
        s_unauth, _ = post_infer(signed=False)
        assert s_unauth == 401

        # Replayed signed request rejected within clock skew window
        replay_nonce = "fixed-replay-nonce"
        s_first, d_first = post_infer(signed=True, nonce=replay_nonce)
        assert s_first == 200 and d_first["ok"] is True
        s_replay, d_replay = post_infer(signed=True, nonce=replay_nonce)
        assert s_replay == 401 and d_replay["error_code"] == "REPLAY_DETECTED"

        # 2nd allowed request succeeds (rate_limit=2)
        s2, _ = post_infer(signed=True)
        assert s2 == 200

        # 3rd hits rate limit
        s3, d3 = post_infer(signed=True)
        assert s3 == 429 and d3["error_code"] == "RATE_LIMITED"
    finally:
        server.shutdown()
        server.server_close()
