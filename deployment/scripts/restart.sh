#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
"$PROJECT_ROOT/deployment/scripts/stop.sh"
"$PROJECT_ROOT/deployment/scripts/start.sh"
