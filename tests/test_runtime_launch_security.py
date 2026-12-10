"""Regression checks for least-privilege Antigravity child environments."""

from __future__ import annotations

import json
import os
import re
import shlex
import signal
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_worker_only_start_waits_for_health_without_running_compose(tmp_path: Path) -> None:
    project = Path(tempfile.mkdtemp(prefix="w-", dir="/tmp"))
    scripts = project / "deployment/scripts"
    scripts.mkdir(parents=True)
    (project / "scripts").mkdir()
    shutil.copyfile(PROJECT_ROOT / "deployment/scripts/start.sh", scripts / "start.sh")
    (scripts / "start.sh").chmod(0o755)
    healthcheck_marker = tmp_path / "healthcheck-was-called"
    healthcheck = scripts / "healthcheck.sh"
    healthcheck.write_text(
        "#!/bin/sh\n"
        f"printf called > {shlex.quote(str(healthcheck_marker))}\n"
        "exit 98\n",
        encoding="utf-8",
    )
    healthcheck.chmod(0o755)
    (project / ".env").write_text("AGY_WORKER_SHARED_SECRET=fixture-worker-secret\n", encoding="utf-8")

    socket_path = project / "runtime/sockets/antigravity.sock"
    socket_path.parent.mkdir(parents=True)
    stale_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    stale_socket.bind(str(socket_path))
    stale_socket.close()

    fake_worker = tmp_path / "fake_worker.py"
    fake_worker.write_text(
        "import json, os, socketserver, sys, time\n"
        "from pathlib import Path\n"
        "root=Path(sys.argv[1]); sock=root/'runtime/sockets/antigravity.sock'\n"
        "time.sleep(0.25); sock.unlink(missing_ok=True)\n"
        "class Handler(socketserver.StreamRequestHandler):\n"
        " def handle(self):\n"
        "  self.rfile.readline()\n"
        "  while True:\n"
        "   line=self.rfile.readline()\n"
        "   if not line or line in (b'\\r\\n',b'\\n'): break\n"
        "  body=json.dumps({'ok':True,'agy_bin_exists':True,'bwrap_enabled':True,'default_model':'fixture'}).encode()\n"
        "  self.wfile.write(b'HTTP/1.0 200 OK\\r\\nContent-Length: '+str(len(body)).encode()+b'\\r\\n\\r\\n'+body)\n"
        "class Server(socketserver.ThreadingMixIn,socketserver.UnixStreamServer): daemon_threads=True\n"
        "server=Server(str(sock),Handler); os.chmod(sock,0o660); server.serve_forever()\n",
        encoding="utf-8",
    )

    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    python_wrapper = fake_bin / "python3"
    python_wrapper.write_text(
        "#!/bin/sh\n"
        "if [ \"${1:-}\" = \"$PWD/scripts/init_env.py\" ]; then exit 0; fi\n"
        "if [ \"${1:-}\" = \"-\" ]; then project=\"$2\"; cat >/dev/null; "
        f"exec /usr/bin/python3 {shlex.quote(str(fake_worker))} \"$project\"; fi\n"
        "exec /usr/bin/python3 \"$@\"\n",
        encoding="utf-8",
    )
    python_wrapper.chmod(0o755)
    curl_wrapper = fake_bin / "curl"
    curl_wrapper.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    curl_wrapper.chmod(0o755)
    docker_marker = tmp_path / "docker-was-called"
    docker_wrapper = fake_bin / "docker"
    docker_wrapper.write_text(
        f"#!/bin/sh\nprintf called > {shlex.quote(str(docker_marker))}\nexit 99\n",
        encoding="utf-8",
    )
    docker_wrapper.chmod(0o755)

    runtime_dir = tmp_path / "xdg-runtime"
    runtime_dir.mkdir()
    env = {
        "PATH": f"{fake_bin}:/usr/local/bin:/usr/bin:/bin",
        "XDG_RUNTIME_DIR": str(runtime_dir),
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path={runtime_dir / 'bus'}",
    }
    completed = subprocess.run(
        [str(scripts / "start.sh"), "--worker-only"],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    pid_file = project / "deployment/state/antigravity_worker.pid"
    pid = int(pid_file.read_text(encoding="utf-8")) if pid_file.exists() else None
    try:
        assert completed.returncode == 0, completed.stderr
        assert "Antigravity worker ready (worker-only mode)." in completed.stdout
        assert not healthcheck_marker.exists()
        assert not docker_marker.exists()
    finally:
        if pid is not None:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        shutil.rmtree(project, ignore_errors=True)


def test_worker_launcher_reads_only_allowlisted_dotenv_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    start_script = (PROJECT_ROOT / "deployment/scripts/start.sh").read_text(encoding="utf-8")
    match = re.search(r"(?ms)^  nohup env -i .*?<<'PY' &\n(.*?)^PY$", start_script)
    assert match, "worker launcher heredoc was not found"
    assert not re.search(r"(?m)^\s*source\s+.*\.env", start_script)
    assert "docker compose up -d" in start_script

    project = tmp_path / "worker-project"
    project.mkdir()
    synthetic_secret = "fixture-worker-secret"
    (project / ".env").write_text(
        "\n".join(
            [
                f"AGY_WORKER_SHARED_SECRET={synthetic_secret}",
                "AGY_WORKER_TCP_HOST=127.0.0.1",
                "AGY_WORKER_TCP_PORT=8791",
                "AGY_ENABLE_BWRAP=True",
                "POSTGRES_PASSWORD=fixture-db-secret",
                "ODOO_ADMIN_PASSWD=fixture-admin-secret",
                "AI_ACTION_TOKEN_SECRET=fixture-action-secret",
                "GITHUB_TOKEN=fixture-github-secret",
                "CLOUDFLARE_API_TOKEN=fixture-cloudflare-secret",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    captured: dict[str, object] = {}

    def capture_execve(path: str, argv: list[str], env: dict[str, str]) -> None:
        captured["path"] = path
        captured["argv"] = list(argv)
        captured["env"] = dict(env)

    monkeypatch.setattr(os, "execve", capture_execve)
    monkeypatch.setattr(sys, "argv", ["worker-launcher", str(project)])
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/12345")
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/run/user/12345/bus")
    monkeypatch.chdir(project)
    exec(compile(match.group(1), "start.sh worker launcher", "exec"), {})

    child_env = captured["env"]
    assert isinstance(child_env, dict)
    assert child_env.get("AGY_WORKER_SHARED_SECRET") == synthetic_secret
    assert child_env.get("AGY_WORKER_TCP_HOST") == "127.0.0.1"
    assert child_env.get("AGY_ENABLE_BWRAP") == "True"
    assert set(child_env).issubset(
        {
            "PATH",
            "HOME",
            "PYTHONNOUSERSITE",
            "PYTHONPATH",
            "XDG_RUNTIME_DIR",
            "DBUS_SESSION_BUS_ADDRESS",
            "AGY_WORKER_SHARED_SECRET",
            "AGY_WORKER_HOST_SOCKET",
            "AGY_WORKER_SOCKET",
            "AGY_WORKER_TCP_HOST",
            "AGY_WORKER_TCP_PORT",
            "AGY_BIN",
            "BWRAP_BIN",
            "AGY_ENABLE_BWRAP",
            "AGY_ISOLATED_HOME",
            "AGY_DEFAULT_MODEL",
            "AGY_COMPLEX_MODEL",
            "AGY_TIMEOUT_SECONDS",
            "AGY_MAX_CONCURRENCY",
            "AGY_RATE_LIMIT_PER_MIN",
        }
    )
    assert not {
        "POSTGRES_PASSWORD",
        "ODOO_ADMIN_PASSWD",
        "AI_ACTION_TOKEN_SECRET",
        "GITHUB_TOKEN",
        "CLOUDFLARE_API_TOKEN",
    }.intersection(child_env)
    assert captured["argv"] == [sys.executable, "-m", "runtime.antigravity_worker.server"]


@pytest.mark.parametrize("mode", ["named", "quick", "no-connect"])
def test_tunnel_child_gets_only_path_and_private_home(tmp_path: Path, mode: str) -> None:
    project = tmp_path / "tunnel project"
    script = project / "deployment/scripts/tunnel-start.sh"
    script.parent.mkdir(parents=True)
    shutil.copyfile(PROJECT_ROOT / "deployment/scripts/tunnel-start.sh", script)
    script.chmod(0o755)

    config = project / "deployment/cloudflare/config.yml"
    config.parent.mkdir(parents=True)
    config.write_text("fixture config\n", encoding="utf-8")
    tunnel_settings = (
        [
            "CLOUDFLARE_TUNNEL_NAME=fixture-tunnel",
            f"CLOUDFLARE_TUNNEL_CONFIG={config}",
        ]
        if mode in {"named", "no-connect"}
        else [
            "CLOUDFLARE_ALLOWED_MAIL=fixture@example.com",
            "CLOUDFLARE_LOCAL_URL=http://127.0.0.1:18069",
        ]
    )
    (project / ".env").write_text(
        "\n".join(
            tunnel_settings
            + [
                "POSTGRES_PASSWORD=fixture-db-secret",
                "AI_ACTION_TOKEN_SECRET=fixture-action-secret",
                "AGY_WORKER_SHARED_SECRET=fixture-worker-secret",
                "GITHUB_TOKEN=fixture-github-secret",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    env_keys_file = tmp_path / "cloudflared-env-keys.txt"
    argv_file = tmp_path / "cloudflared-argv.json"
    fake_cloudflared = fake_bin / "cloudflared"
    tunnel_marker = (
        ""
        if mode == "no-connect"
        else "marker = 'Registered tunnel connection' if '--config' in sys.argv else 'https://fixture.trycloudflare.com'\n"
        "print(marker, file=sys.stderr, flush=True)\n"
    )
    fake_cloudflared.write_text(
        "#!/usr/bin/python3\n"
        "import json, os, sys\n"
        f"open({str(env_keys_file)!r}, 'w', encoding='utf-8').write('\\n'.join(sorted(os.environ)))\n"
        f"open({str(argv_file)!r}, 'w', encoding='utf-8').write(json.dumps(sys.argv[1:]))\n"
        + tunnel_marker,
        encoding="utf-8",
    )
    fake_cloudflared.chmod(0o755)

    parent_env = {
        "PATH": f"{fake_bin}:/usr/local/bin:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "POSTGRES_PASSWORD": "parent-db-secret",
        "AI_ACTION_TOKEN_SECRET": "parent-action-secret",
        "GITHUB_TOKEN": "parent-github-secret",
    }
    if mode == "no-connect":
        parent_env["CLOUDFLARE_STARTUP_TIMEOUT"] = "1"
    completed = subprocess.run(
        [str(script)],
        cwd=project,
        env=parent_env,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if mode == "no-connect":
        assert completed.returncode != 0
        assert "did not confirm a tunnel" in completed.stderr
        return
    assert completed.returncode == 0, completed.stderr

    child_keys = set(env_keys_file.read_text(encoding="utf-8").splitlines())
    # Python may synthesize LC_CTYPE while applying locale coercion; it is not
    # inherited from the shell or a project .env file.
    assert child_keys.issubset({"HOME", "PATH", "LC_CTYPE"})
    assert {"HOME", "PATH"}.issubset(child_keys)
    assert not {
        "POSTGRES_PASSWORD",
        "AI_ACTION_TOKEN_SECRET",
        "AGY_WORKER_SHARED_SECRET",
        "GITHUB_TOKEN",
    }.intersection(child_keys)
    argv = json.loads(argv_file.read_text(encoding="utf-8"))
    if mode == "named":
        assert argv[:4] == ["tunnel", "--config", str(config), "run"]
        assert "fixture-tunnel" in argv
    else:
        assert argv[:3] == ["tunnel", "--url", "http://127.0.0.1:18069"]
        assert argv[3:5] == ["--allowed-mail", "fixture@example.com"]
