#!/usr/bin/env python3
"""Assemble the evidence-bounded Odoo AI Sales Agent submission candidate."""
from __future__ import annotations
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import shutil
from zoneinfo import ZoneInfo
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = ROOT / "Odoo-AI-Sales-Agent-Submission"
REQUIRED_PDFS = [
    "01-Executive-Summary.pdf", "02-BRD.pdf", "03-FRD.pdf",
    "04-System-Architecture.pdf", "05-Technical-Design.pdf",
    "06-Installation-Guide.pdf", "07-User-Manual.pdf",
    "08-Developer-Manual.pdf", "09-AI-Agent-and-RAG.pdf",
    "10-Security-Documentation.pdf", "11-Test-Report.pdf",
    "12-Deployment-Guide.pdf", "13-Development-Time.pdf",
    "14-Known-Limitations.pdf", "15-Technical-Defence-Guide.pdf",
    "21-Submission-Checklist.pdf", "22-Project-Access-Information.pdf",
]
EVIDENCE = [
    "antigravity-quota-exhaustion-2026-12-09.txt",
    "backend-transaction-independent-2026-12-09.txt",
    "browser-recheck-2026-12-09.txt",
    "github-privacy-2026-12-09.txt",
    "github-release-status-2026-12-09.txt",
    "http-controller-smoke-2026-12-09.txt",
    "isolated-fixture-integration-2026-12-09.txt",
    "model-proposal-verification-2026-12-09.txt",
    "odoo-transactioncase-2026-12-09.txt",
    "pdf-page-counts-2026-12-09.txt",
    "runtime-env-current-2026-12-09.txt",
    "salestools-fixture-post-e2e-2026-12-09.txt",
    "secret-scan-current-2026-12-09.txt",
    "secret-scan-pre-release-2026-12-09.txt",
    "seed-idempotency-postinstall-2026-12-09.txt",
    "socket-access-followup-2026-12-09.txt",
    "t009-offline-security-review-2026-12-09.txt",
    "static-security-followup-2026-12-09.txt",
    "static-security-review-2026-12-09.txt",
    "unit-suite-rerun-2301-2026-12-09.txt",
    "unit-suite-current-2026-12-09.txt",
    "unit-suite-onboarding-2026-12-09.txt",
    "unit-suite-after-security-2026-12-10.txt",
]
SCREENSHOTS = [
    "ui-chat-runtime-disabled-2026-12-09.png",
    "ui-chat-mobile-2026-12-09.png",
]
SKIP_PARTS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}

def digest(path: Path) -> str:
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def copy_source_docs() -> None:
    target_root = OUT / "source-docs"
    if target_root.exists():
        shutil.rmtree(target_root)
    shutil.copytree(DOCS, target_root / "docs", ignore=shutil.ignore_patterns("evidence", "__pycache__", "*.pyc"))
    shutil.copy2(ROOT / "mkdocs.yml", target_root / "mkdocs.yml")

def copy_evidence_and_screenshots() -> None:
    evidence_src = DOCS / "testing" / "evidence"
    evidence_dst = OUT / "test-evidence"
    evidence_dst.mkdir(parents=True, exist_ok=True)
    for name in EVIDENCE:
        src = evidence_src / name
        if src.is_file():
            shutil.copy2(src, evidence_dst / name)
    screens_dst = OUT / "screenshots"
    screens_dst.mkdir(parents=True, exist_ok=True)
    for name in SCREENSHOTS:
        src = evidence_src / name
        if src.is_file():
            shutil.copy2(src, screens_dst / name)

def copy_diagrams() -> None:
    dst = OUT / "diagrams"
    dst.mkdir(parents=True, exist_ok=True)
    for src in (DOCS / "assets" / "diagrams").iterdir():
        if src.is_file() and src.suffix in {".dot", ".svg", ".png"}:
            shutil.copy2(src, dst / src.name)

def build_module_zip() -> None:
    addon = ROOT / "addons" / "ai_sales_agent"
    target = OUT / "18-ai_sales_agent.zip"
    with ZipFile(target, "w", compression=ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(addon.rglob("*")):
            if not path.is_file() or any(part in SKIP_PARTS for part in path.parts):
                continue
            if path.suffix in {".pyc", ".pyo"} or path.name in {".env", ".DS_Store"}:
                continue
            zf.write(path, (Path("ai_sales_agent") / path.relative_to(addon)).as_posix())
    with ZipFile(target) as zf:
        bad = zf.testzip()
        if bad:
            raise RuntimeError(f"ZIP CRC verification failed at {bad}")

def write_readme() -> None:
    content = """# Odoo 19 AI Sales Agent — submission candidate

**Developer:** Tuhin Das
**Snapshot:** 9 December 2026
**Repository:** https://github.com/oooosonuoooo/Odoo-19-AI-Sales-Agent (private)

This is a working proof-of-concept package, not a v1.0.0 release. It includes editable documentation sources, a strict-built MkDocs site, rendered diagrams, the Odoo module ZIP, and current test evidence. The private repository is the canonical source.

## Current evidence boundary

- The add-on was reported installed in Odoo 19.
- The latest recorded host run reported 61 passing tests after the model-proposal change.
- The isolated Odoo run reported 11 post-tests with 0 failures/errors and exit 0; Odoo's summary also printed 14, so the count discrepancy is documented.
- Offline tests verify privacy-masked natural-language input, model-proposed structured routes, local alias resolution, and backend validation. Live Antigravity behavior has not been verified.
- Launcher environment minimization and required-Bubblewrap fail-closed checks were implemented. Keep the worker and tunnel stopped pending independent review of the complete boundary and test coverage.
- The live Antigravity request returned 429 RESOURCE_EXHAUSTED at 0% weekly quota. The runtime is disabled and the owner directed no further live calls.
- The ten complete graphical scenarios and remote tunnel acceptance remain open. The worker and tunnel stay stopped pending independent review.
- The two screenshots show the assistant in its fail-closed state. They do not show successful AI responses.
- No demonstration video is included. Recording a successful flow before it passes would be misleading.

## Contents

- 01–15 and 21–22: branded PDF documents with editable sources under source-docs/.
- 16-Project-Presentation.pptx and 17-Project-Presentation.pdf: editable presentation and export.
- 18-ai_sales_agent.zip: installable module source archive; use only in a dedicated test database.
- 20-Demonstration-Script.md: capture plan for a future genuine walkthrough.
- docs-site/: local MkDocs site.
- diagrams/, screenshots/, test-evidence/: source diagrams, real UI captures, and sanitized evidence.
- release-manifest.json and checksums.sha256: artifact inventory and integrity checks.

No passwords, OAuth files, HMAC keys, action tokens, Cloudflare credentials, or real customer records belong in this package.
"""
    (OUT / "README.md").write_text(content, encoding="utf-8")
    shutil.copy2(DOCS / "demo" / "demonstration-script.md", OUT / "20-Demonstration-Script.md")

def write_manifest() -> None:
    files = []
    for p in sorted(OUT.rglob("*")):
        if not p.is_file() or p.name in {"release-manifest.json", "checksums.sha256"}:
            continue
        if any(part in SKIP_PARTS for part in p.parts):
            continue
        files.append({
            "path": p.relative_to(OUT).as_posix(),
            "size_bytes": p.stat().st_size,
            "sha256": digest(p),
        })
    manifest = {
        "package_status": "working-candidate",
        "generated_at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds"),
        "project": "Odoo 19 AI Sales Agent",
        "developer": "Tuhin Das",
        "repository": "https://github.com/oooosonuoooo/Odoo-19-AI-Sales-Agent",
        "repository_visibility": "private (verified by project owner on 2026-12-09)",
        "release": "not published; acceptance gates remain open",
        "demonstration_video": {
            "status": "not-created",
            "reason": "The live provider is quota-blocked and the complete client flows have not passed; no successful footage is fabricated.",
        },
        "test_summary": {
            "host_tests": "61 reported passing after T-005 model-proposal and T-009 security changes",
            "odoo_transaction_cases": "11 post-tests, 0 failures/errors, exit 0; Odoo summary also printed 14",
            "model_proposal": "offline verification passed; live Antigravity inference not performed",
            "live_antigravity": "blocked by 0% weekly quota and owner instruction to make no further calls",
        },
        "files": files,
    }
    manifest_path = OUT / "release-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    all_files = []
    for p in sorted(OUT.rglob("*")):
        if not p.is_file() or p.name == "checksums.sha256":
            continue
        if any(part in SKIP_PARTS for part in p.parts):
            continue
        all_files.append(f"{digest(p)}  {p.relative_to(OUT).as_posix()}")
    (OUT / "checksums.sha256").write_text(
        "# SHA-256 for every file in this candidate package except checksums.sha256 itself.\n"
        + "\n".join(all_files) + "\n",
        encoding="utf-8",
    )

def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    missing = [name for name in REQUIRED_PDFS if not (OUT / name).is_file()]
    if missing:
        raise SystemExit("Missing required PDF outputs: " + ", ".join(missing))
    if not (OUT / "16-Project-Presentation.pptx").is_file():
        raise SystemExit("The editable presentation has not been finalized.")
    if not (OUT / "17-Project-Presentation.pdf").is_file():
        raise SystemExit("The presentation PDF export is missing.")
    copy_source_docs()
    copy_evidence_and_screenshots()
    copy_diagrams()
    build_module_zip()
    write_readme()
    write_manifest()
    print("Assembled submission candidate; verify checksums.sha256 before sharing.")

if __name__ == "__main__":
    main()
