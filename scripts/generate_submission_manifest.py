#!/usr/bin/env python3
"""Write a reproducible SHA-256 and size inventory for the submission packet."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "submission_dir",
        nargs="?",
        default="Odoo-AI-Sales-Agent-Submission",
        help="submission directory (default: %(default)s)",
    )
    args = parser.parse_args()
    root = Path(args.submission_dir).resolve()
    if not root.is_dir():
        parser.error(f"submission directory does not exist: {root}")

    json_path = root / "release-manifest.json"
    sums_path = root / "SHA256SUMS"
    manifest_names = {json_path.name, sums_path.name}
    files = sorted(
        (path for path in root.rglob("*") if path.is_file() and path.name not in manifest_names),
        key=lambda path: path.relative_to(root).as_posix(),
    )
    records = [
        {
            "path": path.relative_to(root).as_posix(),
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
        for path in files
    ]
    document = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "submission_root": root.name,
        "file_count": len(records),
        "self_reference_note": "release-manifest.json and SHA256SUMS are excluded from this inventory to avoid recursive checksums.",
        "files": records,
    }

    json_tmp = json_path.with_suffix(".json.tmp")
    json_tmp.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    os.replace(json_tmp, json_path)
    sums_tmp = sums_path.with_suffix(".tmp")
    sums_tmp.write_text(
        "".join(f"{sha256(path)}  {path.relative_to(root).as_posix()}\n" for path in sorted(root.rglob("*")) if path.is_file() and path != sums_path),
        encoding="utf-8",
    )
    os.replace(sums_tmp, sums_path)
    print(f"Manifest: {json_path}")
    print(f"Checksums: {sums_path}")
    print(f"Files inventoried: {len(records)} (manifest files excluded)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
