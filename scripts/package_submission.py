#!/usr/bin/env python3
"""Assemble an evidence-bounded Odoo AI Sales Agent submission candidate."""
from __future__ import annotations

import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = ROOT / "Odoo-AI-Sales-Agent-Submission"
PDFS = [
    "01-Executive-Summary.pdf", "02-BRD.pdf", "03-FRD.pdf",
    "04-System-Architecture.pdf", "05-Technical-Design.pdf",
    "06-Installation-Guide.pdf", "07-User-Manual.pdf",
    "08-Developer-Manual.pdf", "09-AI-Agent-and-RAG.pdf",
    "10-Security-Documentation.pdf", "11-Test-Report.pdf",
    "12-Deployment-Guide.pdf", "13-Development-Time.pdf",
    "14-Known-Limitations.pdf", "15-Technical-Defence-Guide.pdf",
    "21-Submission-Checklist.pdf", "22-Project-Access-Information.pdf",
]
SKIP = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
MANIFEST = "release-manifest.json"
SUMS = "SHA256SUMS"
LINK = re.compile(r"\]\(([^)]+)\)")


def digest(path: Path) -> str:
    value = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def reset(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def copy_docs() -> None:
    root = OUT / "source-docs"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(
        DOCS, root / "docs",
        ignore=shutil.ignore_patterns("evidence", "__pycache__", "*.pyc"),
    )
    shutil.copy2(ROOT / "mkdocs.yml", root / "mkdocs.yml")
    status = DOCS / "submission" / "status.md"
    if status.is_file():
        shutil.copy2(status, OUT / "00-Candidate-Status.md")


def copy_linked_evidence() -> None:
    source_root = (DOCS / "testing" / "evidence").resolve()
    text_out, image_out = OUT / "test-evidence", OUT / "screenshots"
    reset(text_out)
    reset(image_out)
    files = set()
    for md in DOCS.rglob("*.md"):
        content = md.read_text(encoding="utf-8")
        for match in LINK.finditer(content):
            raw = match.group(1).split(maxsplit=1)[0].strip("<>")
            parsed = urlsplit(raw)
            if parsed.scheme or not parsed.path:
                continue
            path = (md.parent / unquote(parsed.path)).resolve()
            if path.is_file() and path.is_relative_to(source_root) and path.suffix.lower() in {".txt", ".png"}:
                files.add(path)
    source_copy = OUT / "source-docs" / "docs" / "testing" / "evidence"
    source_copy.mkdir(parents=True, exist_ok=True)
    for path in sorted(files):
        target = image_out if path.suffix.lower() == ".png" else text_out
        shutil.copy2(path, target / path.name)
        shutil.copy2(path, source_copy / path.name)


def copy_diagrams() -> None:
    target = OUT / "diagrams"
    reset(target)
    source = DOCS / "assets" / "diagrams"
    if source.is_dir():
        for path in sorted(source.iterdir()):
            if path.is_file() and path.suffix.lower() in {".dot", ".svg", ".png"}:
                shutil.copy2(path, target / path.name)


def module_zip_matches_source(target: Path, addon: Path) -> bool:
    if not target.is_file():
        return False
    expected = set()
    try:
        with ZipFile(target) as archive:
            if archive.testzip() is not None:
                return False
            names = set(archive.namelist())
            for source in sorted(addon.rglob("*")):
                if not source.is_file() or any(part in SKIP for part in source.parts):
                    continue
                if source.suffix in {".pyc", ".pyo"} or source.name in {".env", ".DS_Store"}:
                    continue
                member = (Path("ai_sales_agent") / source.relative_to(addon)).as_posix()
                expected.add(member)
                if member not in names or archive.read(member) != source.read_bytes():
                    return False
            return names == expected and "ai_sales_agent/__manifest__.py" in names
    except (OSError, RuntimeError, ValueError):
        return False


def build_module_zip() -> None:
    addon = ROOT / "addons" / "ai_sales_agent"
    target = OUT / "18-ai_sales_agent.zip"
    if module_zip_matches_source(target, addon):
        return
    temporary = target.with_name(target.name + ".tmp")
    temporary.unlink(missing_ok=True)
    with ZipFile(temporary, "w", ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(addon.rglob("*")):
            if not path.is_file() or any(part in SKIP for part in path.parts):
                continue
            if path.suffix in {".pyc", ".pyo"} or path.name in {".env", ".DS_Store"}:
                continue
            archive.write(path, (Path("ai_sales_agent") / path.relative_to(addon)).as_posix())
    if not module_zip_matches_source(temporary, addon):
        temporary.unlink(missing_ok=True)
        raise RuntimeError("Rebuilt module ZIP failed source/CRC verification")
    temporary.replace(target)

def write_readme() -> None:
    today = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %B %Y")
    video = OUT / "19-Demonstration-Video.mp4"
    video_note = (
        "A video is not included because a successful integrated live flow has not been verified. "
        "Use 20-Demonstration-Script.md as the honest capture plan."
        if not video.is_file()
        else "A video is present; review its claims against current evidence before sharing."
    )
    text = f"""# Odoo 19 AI Sales Agent — submission candidate

**Developer:** Tuhin Das

**Package date:** {today}

**Repository:** https://github.com/oooosonuoooo/Odoo-19-AI-Sales-Agent (private)

This is a working candidate, not a release or completion certificate. Read 00-Candidate-Status.md for the current verified state, test scope, blockers, and handover limits. Editable documentation is in source-docs/docs/.

## Contents

- 01–15 and 21–22: project documentation PDFs.
- 16-Project-Presentation.pptx and 17-Project-Presentation.pdf: presentation and PDF export.
- 18-ai_sales_agent.zip: source-synchronized module archive; ZIP validation does not prove live installation.
- 20-Demonstration-Script.md: script and capture plan.
- docs-site/, diagrams/, screenshots/, and test-evidence/: generated site and linked project artifacts.
- release-manifest.json and SHA256SUMS: file inventory and integrity records.

## Demonstration video

{video_note}

No passwords, OAuth files, HMAC keys, action tokens, Cloudflare credentials, Chrome cookies, or real customer records belong here.
"""
    readme = OUT / "README.md"
    if not readme.is_file():
        readme.write_text(text, encoding="utf-8")
    source = DOCS / "demo" / "demonstration-script.md"
    destination = OUT / "20-Demonstration-Script.md"
    if source.is_file() and not destination.is_file():
        shutil.copy2(source, destination)


def git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True
    )
    return result.stdout.strip() if result.returncode == 0 else None


def write_manifest() -> None:
    files = []
    for path in sorted(OUT.rglob("*")):
        if not path.is_file() or path.name in {MANIFEST, SUMS}:
            continue
        if any(part in SKIP for part in path.parts):
            continue
        files.append({
            "path": path.relative_to(OUT).as_posix(),
            "size_bytes": path.stat().st_size,
            "sha256": digest(path),
        })
    data = {
        "package_status": "working-candidate",
        "generated_at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds"),
        "project": "Odoo 19 AI Sales Agent",
        "developer": "Tuhin Das",
        "repository": "https://github.com/oooosonuoooo/Odoo-19-AI-Sales-Agent",
        "repository_visibility": "Confirm against current GitHub evidence; not queried by this packaging step.",
        "source_git_commit": git_commit(),
        "release": "not published by this packaging step",
        "acceptance": "incomplete; see 00-Candidate-Status.md",
        "demonstration_video": {
            "status": "present" if (OUT / "19-Demonstration-Video.mp4").is_file() else "not-created",
            "reason": "Do not fabricate footage; see current status and demonstration script.",
        },
        "inventory_excludes": [
            "release-manifest.json and SHA256SUMS are excluded from the manifest to avoid recursive checksums.",
        ],
        "files": files,
    }
    (OUT / MANIFEST).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = []
    for path in sorted(OUT.rglob("*")):
        if not path.is_file() or path.name == SUMS:
            continue
        if any(part in SKIP for part in path.parts):
            continue
        lines.append(f"{digest(path)}  {path.relative_to(OUT).as_posix()}")
    (OUT / SUMS).write_text(
        "# SHA-256 for every package file except SHA256SUMS itself.\n"
        + "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def verify_sums() -> None:
    for line in (OUT / SUMS).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        expected, relative = line.split("  ", 1)
        path = OUT / relative
        if not path.is_file() or digest(path) != expected:
            raise RuntimeError(f"Checksum verification failed: {relative}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-assets", action="store_true", help="stage linked evidence and source docs before PDF generation")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.prepare_assets:
        copy_docs()
        copy_linked_evidence()
        copy_diagrams()
        demo = DOCS / "demo" / "demonstration-script.md"
        destination = OUT / "20-Demonstration-Script.md"
        if demo.is_file() and not destination.is_file():
            shutil.copy2(demo, destination)
        print("Staged source docs, linked evidence, and diagrams.")
        return
    missing = [name for name in PDFS if not (OUT / name).is_file()]
    if missing:
        raise SystemExit("Missing required documentation PDFs: " + ", ".join(missing))
    if not (OUT / "16-Project-Presentation.pptx").is_file():
        raise SystemExit("Editable presentation is missing.")
    if not (OUT / "17-Project-Presentation.pdf").is_file():
        raise SystemExit("Presentation PDF is missing.")
    if not (OUT / "docs-site" / "index.html").is_file():
        raise SystemExit("Build the strict documentation site before packaging.")

    copy_docs()
    copy_linked_evidence()
    copy_diagrams()
    build_module_zip()
    write_readme()
    write_manifest()
    verify_sums()
    with ZipFile(OUT / "18-ai_sales_agent.zip") as archive:
        if archive.testzip() is not None:
            raise RuntimeError("Module ZIP failed final CRC check")
    print(f"Candidate assembled: {len(json.loads((OUT / MANIFEST).read_text())['files'])} inventoried files.")


if __name__ == "__main__":
    main()
