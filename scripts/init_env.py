#!/usr/bin/env python3
"""Initialize local .env with cryptographic secrets (if absent) and render runtime/state/odoo.conf."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from string import Template

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
ENV_EXAMPLE = PROJECT_ROOT / ".env.example"
ODOO_TEMPLATE = PROJECT_ROOT / "runtime" / "configuration" / "odoo.conf.template"
ODOO_CONF_OUT = PROJECT_ROOT / "runtime" / "state" / "odoo.conf"


def parse_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        k, v = stripped.split("=", 1)
        values[k.strip()] = v.strip()
    return values


REQUIRED_ENV_DEFAULTS = {
    "AGY_RUNTIME_ENABLED": "0",
    "AGY_ALLOWED_USER_IDS": "",
}

SECRET_ENV_KEYS = {
    "POSTGRES_PASSWORD": lambda: secrets.token_urlsafe(24),
    "ODOO_ADMIN_PASSWD": lambda: secrets.token_urlsafe(24),
    "AGY_WORKER_SHARED_SECRET": lambda: secrets.token_hex(32),
    "AI_ACTION_TOKEN_SECRET": lambda: secrets.token_urlsafe(48),
}

PLACEHOLDER_PREFIX = "CHANGE_ME"


def _normalize_env_file() -> dict[str, str]:
    """Ensure required keys exist; generate missing/placeholder secrets."""
    if ENV_FILE.exists():
        lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    else:
        lines = ENV_EXAMPLE.read_text(encoding="utf-8").splitlines()

    seen: dict[str, int] = {}
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key = stripped.split("=", 1)[0].strip()
        seen[key] = idx

    changed = False
    for key, default in REQUIRED_ENV_DEFAULTS.items():
        if key not in seen:
            lines.append(f"{key}={default}")
            seen[key] = len(lines) - 1
            changed = True

    for key, generator in SECRET_ENV_KEYS.items():
        idx = seen.get(key)
        if idx is None:
            lines.append(f"{key}={generator()}")
            changed = True
            continue
        current = lines[idx].split("=", 1)[1].strip()
        if not current or current.startswith(PLACEHOLDER_PREFIX):
            lines[idx] = f"{key}={generator()}"
            changed = True

    if changed or not ENV_FILE.exists():
        ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.chmod(ENV_FILE, 0o600)
        print("Updated .env (secrets generated, required keys ensured; mode 0600).")
    else:
        print("Using existing .env.")
    return parse_env(ENV_FILE)


def ensure_env() -> dict[str, str]:
    return _normalize_env_file()


def render_odoo_conf(env_vars: dict[str, str]) -> None:
    ODOO_CONF_OUT.parent.mkdir(parents=True, exist_ok=True)
    tmpl = Template(ODOO_TEMPLATE.read_text(encoding="utf-8"))
    rendered = tmpl.safe_substitute(env_vars)
    ODOO_CONF_OUT.write_text(rendered, encoding="utf-8")
    # Readable inside Odoo Docker container (UID 100) while parent dir stays restricted
    os.chmod(ODOO_CONF_OUT, 0o644)
    print(f"Rendered {ODOO_CONF_OUT}")


def ensure_runtime_dirs() -> None:
    for rel in ("runtime/sockets", "runtime/logs", "runtime/state", "runtime/antigravity_home", "deployment/state", "deployment/logs"):
        p = PROJECT_ROOT / rel
        p.mkdir(parents=True, exist_ok=True)
    os.chmod(PROJECT_ROOT / "runtime" / "antigravity_home", 0o700)
    os.chmod(PROJECT_ROOT / "runtime" / "sockets", 0o755)


def main() -> None:
    ensure_runtime_dirs()
    env_vars = ensure_env()
    render_odoo_conf(env_vars)


if __name__ == "__main__":
    main()
