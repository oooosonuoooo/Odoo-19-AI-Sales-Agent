#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if ! python3 -m pytest --version >/dev/null 2>&1; then
  echo "python3 -m pytest is required for the project unit suites but is not installed." >&2
  exit 127
fi

# Keep the root-level pytest suites separate from the add-on's unittest suite:
# both RAG files share a basename. The root RAG engine is pure Python, so load
# it under lightweight namespace packages and avoid importing the add-on's
# Odoo-only __init__ during host-side unit tests.
python3 -m pytest -q \
  tests/test_antigravity_worker.py \
  tests/test_html_and_argument_safety.py \
  tests/test_intent_router.py \
  tests/test_security_helpers.py \
  tests/test_sales_tools_dates.py \
  tests/test_demo_metrics.py

python3 - <<'PY'
import sys
import types
from pathlib import Path

root = Path.cwd()
for name, path in (
    ("addons", root / "addons"),
    ("addons.ai_sales_agent", root / "addons" / "ai_sales_agent"),
    ("addons.ai_sales_agent.services", root / "addons" / "ai_sales_agent" / "services"),
):
    package = types.ModuleType(name)
    package.__path__ = [str(path)]
    sys.modules[name] = package

import pytest

raise SystemExit(pytest.main(["-q", "tests/test_rag_engine.py"]))
PY

python3 -m unittest discover \
  -s addons/ai_sales_agent/tests \
  -p 'test_rag_engine.py' \
  -v
