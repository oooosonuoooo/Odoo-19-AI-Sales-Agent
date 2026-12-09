#!/usr/bin/env python3
"""Live end-to-end smoke test of the Antigravity Unix socket worker using real agy CLI."""

from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            out[k.strip()] = v.strip()
    return out


class UnixHTTPConn(http.client.HTTPConnection):
    def __init__(self, sock_path: str, timeout: int = 90):
        super().__init__("localhost", timeout=timeout)
        self.sock_path = sock_path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.sock_path)


def main() -> int:
    env_vars = load_env(PROJECT_ROOT / ".env")
    env = os.environ.copy()
    env.update(env_vars)
    env["AGY_TIMEOUT_SECONDS"] = "90"

    sock_path = PROJECT_ROOT / "runtime" / "sockets" / "antigravity.sock"
    sock_path.unlink(missing_ok=True)
    proc = subprocess.Popen(
        [sys.executable, "-m", "runtime.antigravity_worker.server"],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        for _ in range(40):
            if sock_path.exists():
                try:
                    probe = UnixHTTPConn(str(sock_path), timeout=2)
                    probe.connect()
                    probe.close()
                    break
                except OSError:
                    pass
            time.sleep(0.25)
        else:
            print("Worker socket did not appear", file=sys.stderr)
            return 1

        # 1. Health check
        c = UnixHTTPConn(str(sock_path))
        c.request("GET", "/health")
        r = c.getresponse()
        health = json.loads(r.read().decode())
        c.close()
        print("HEALTH:", json.dumps(health))

        # 2. Real inference call for Test 1
        secret = env_vars["AGY_WORKER_SHARED_SECRET"]
        payload = {
            "mode": "intent",
            "task_type": "simple_read",
            "user_message": "What was yesterday's confirmed sales order value?",
            "session_context": {"user_tz": "Asia/Kolkata"},
        }
        body = json.dumps(payload).encode("utf-8")
        ts = str(int(time.time()))
        nonce = f"live-{time.monotonic_ns()}"
        sig = hmac.new(secret.encode(), f"{ts}.{nonce}.".encode() + body, hashlib.sha256).hexdigest()

        c2 = UnixHTTPConn(str(sock_path), timeout=110)
        c2.request(
            "POST",
            "/v1/infer",
            body=body,
            headers={
                "Content-Type": "application/json",
                "X-Worker-Timestamp": ts,
                "X-Worker-Nonce": nonce,
                "X-Worker-Signature": sig,
            },
        )
        r2 = c2.getresponse()
        body_out = r2.read().decode()
        c2.close()
        print("INFER STATUS:", r2.status)
        print("INFER BODY:", body_out)
        return 0 if r2.status == 200 else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
