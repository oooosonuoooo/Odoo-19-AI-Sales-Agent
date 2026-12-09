"""Authenticated HTTP-over-Unix-Socket server for isolated Antigravity CLI execution."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import signal
import socket
import socketserver
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any

from .config import AVAILABLE_MODELS, WorkerConfig
from .runner import AntigravityRunner, WorkerError, prepare_isolated_home

MAX_BODY_BYTES = 131072
MAX_CLOCK_SKEW_SECONDS = 60


class NonceReplayGuard:
    """Bounded thread-safe replay cache rejecting duplicate signed requests within the skew window."""

    def __init__(self, ttl_seconds: int = MAX_CLOCK_SKEW_SECONDS, max_entries: int = 4096):
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self._seen: dict[str, float] = {}
        self._lock = threading.Lock()

    def check_and_record(self, key: str, now: float | None = None) -> bool:
        ts_now = now if now is not None else time.monotonic()
        with self._lock:
            expired = [k for k, exp in self._seen.items() if exp <= ts_now]
            for k in expired:
                del self._seen[k]
            if key in self._seen:
                return False
            if len(self._seen) >= self.max_entries:
                oldest = min(self._seen, key=self._seen.get)
                del self._seen[oldest]
            self._seen[key] = ts_now + self.ttl_seconds
            return True


def verify_hmac_signature(
    secret: str,
    timestamp_header: str,
    sig_header: str,
    body: bytes,
    nonce_header: str = "",
) -> bool:
    """Verify HMAC-SHA256 signature and timestamp freshness to prevent tampering and replay."""
    if not secret or not timestamp_header or not sig_header:
        return False
    try:
        ts = int(timestamp_header)
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > MAX_CLOCK_SKEW_SECONDS:
        return False
    if nonce_header:
        msg = f"{timestamp_header}.{nonce_header}.".encode("utf-8") + body
    else:
        msg = f"{timestamp_header}.".encode("utf-8") + body
    expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig_header.strip())


def make_handler(runner: AntigravityRunner, secret: str, replay_guard: NonceReplayGuard | None = None):
    guard = replay_guard or NonceReplayGuard()
    class WorkerRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            # Keep logs concise and avoid printing request payloads
            sys.stderr.write(f"[antigravity-worker] {self.command} {self.path} -> {args}\n")

        def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
            encoded = json.dumps(payload).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(encoded)

        def _require_auth(self, body: bytes) -> bool:
            ts = self.headers.get("X-Worker-Timestamp", "")
            sig = self.headers.get("X-Worker-Signature", "")
            nonce = self.headers.get("X-Worker-Nonce", "").strip()
            if not verify_hmac_signature(secret, ts, sig, body, nonce_header=nonce):
                self._send_json(
                    HTTPStatus.UNAUTHORIZED,
                    {"ok": False, "error_code": "UNAUTHORIZED", "error": "Invalid or expired HMAC signature."},
                )
                return False
            replay_key = f"n:{nonce}" if nonce else f"s:{ts}:{sig.strip()}"
            if not guard.check_and_record(replay_key):
                self._send_json(
                    HTTPStatus.UNAUTHORIZED,
                    {"ok": False, "error_code": "REPLAY_DETECTED", "error": "Replayed worker request rejected."},
                )
                return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send_json(HTTPStatus.OK, runner.health())
                return
            if self.path == "/models":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "models": list(AVAILABLE_MODELS),
                        "default_model": runner.config.default_model,
                        "complex_model": runner.config.complex_model,
                    },
                )
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error_code": "NOT_FOUND", "error": "Unknown route."})

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/v1/infer":
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error_code": "NOT_FOUND", "error": "Unknown route."})
                return
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error_code": "INVALID_LENGTH", "error": "Bad Content-Length."})
                return
            if content_length <= 0 or content_length > MAX_BODY_BYTES:
                self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"ok": False, "error_code": "PAYLOAD_SIZE", "error": "Payload out of bounds."})
                return

            body = self.rfile.read(content_length)
            if not self._require_auth(body):
                return

            try:
                payload = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error_code": "INVALID_JSON", "error": "Invalid JSON body."})
                return
            if not isinstance(payload, dict):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error_code": "INVALID_JSON", "error": "Body must be JSON object."})
                return

            try:
                res = runner.infer(payload)
                self._send_json(HTTPStatus.OK, res)
            except WorkerError as exc:
                self._send_json(
                    exc.status_code,
                    {"ok": False, "error_code": exc.code, "error": exc.message, "retryable": exc.retryable},
                )

    return WorkerRequestHandler


class ThreadingUnixHTTPServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    allow_reuse_address = True

    def server_bind(self) -> None:
        sock_path = Path(self.server_address)
        sock_path.parent.mkdir(parents=True, exist_ok=True)
        if sock_path.exists():
            sock_path.unlink()
        super().server_bind()
        # Least privilege: owner/group rw only; grant the container peer UID
        # (Odoo runs as uid 100 in the official image) connect rights via ACL.
        os.chmod(sock_path, 0o660)
        peer_uid = os.environ.get("AI_WORKER_SOCKET_PEER_UID", "100").strip()
        if peer_uid.isdigit() and shutil.which("setfacl"):
            import subprocess
            try:
                subprocess.run(
                    ["setfacl", "-m", f"u:{peer_uid}:rw", str(sock_path)],
                    check=True, capture_output=True, timeout=10,
                )
            except (OSError, subprocess.SubprocessError) as exc:
                sys.stderr.write(f"[antigravity-worker] setfacl peer grant failed: {exc}\n")


def serve_unix(config: WorkerConfig) -> None:
    prepare_isolated_home(config.isolated_home)
    runner = AntigravityRunner(config)
    handler = make_handler(runner, config.shared_secret)
    server = ThreadingUnixHTTPServer(str(config.socket_path), handler)

    shutdown_requested = threading.Event()

    def _shutdown(_signum: int, _frame: Any) -> None:
        # server.shutdown() must run off the serve_forever thread or it deadlocks.
        shutdown_requested.set()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)
    sys.stderr.write(f"[antigravity-worker] Listening on unix://{config.socket_path} (bwrap={config.enable_bwrap})\n")
    server.serve_forever()
    server.server_close()
    if config.socket_path.exists():
        config.socket_path.unlink()


if __name__ == "__main__":
    cfg = WorkerConfig.from_env()
    serve_unix(cfg)
