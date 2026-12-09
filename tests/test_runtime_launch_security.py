"""Regression checks for least-privilege Antigravity child environments."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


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


@pytest.mark.parametrize("mode", ["named", "quick"])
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
        if mode == "named"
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
    fake_cloudflared.write_text(
        "#!/usr/bin/python3\n"
        "import json, os, sys\n"
        f"open({str(env_keys_file)!r}, 'w', encoding='utf-8').write('\\n'.join(sorted(os.environ)))\n"
        f"open({str(argv_file)!r}, 'w', encoding='utf-8').write(json.dumps(sys.argv[1:]))\n"
        "marker = 'Registered tunnel connection' if '--config' in sys.argv else 'https://fixture.trycloudflare.com'\n"
        "print(marker, file=sys.stderr, flush=True)\n",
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
    completed = subprocess.run(
        [str(script)],
        cwd=project,
        env=parent_env,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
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
