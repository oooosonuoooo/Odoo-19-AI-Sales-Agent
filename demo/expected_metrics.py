#!/usr/bin/env python3
"""Print independent expected metrics for the fictional Sales fixture."""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

try:
    from .fixture_spec import expected_metrics
except ImportError:
    from fixture_spec import expected_metrics


def reference_day_from_cli(value: str | None) -> date:
    if value:
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise argparse.ArgumentTypeError("date must use YYYY-MM-DD format") from exc
    return datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Kolkata")).date()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", help="fixture reference date, YYYY-MM-DD; defaults to Asia/Kolkata today")
    args = parser.parse_args()
    print(json.dumps(expected_metrics(reference_day_from_cli(args.date)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
