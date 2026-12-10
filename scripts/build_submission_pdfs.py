#!/usr/bin/env python3
"""Build the editable Markdown documentation set into branded, linked PDFs."""
from __future__ import annotations

import html
from datetime import datetime
import re
from pathlib import Path
from urllib.parse import quote

import markdown
from weasyprint import HTML, CSS

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = ROOT / "Odoo-AI-Sales-Agent-Submission"
SITE = OUT / "docs-site"

PDFS = [
    ("01-Executive-Summary.pdf", "Executive Summary", ["docs/submission/executive-summary.md"]),
    ("02-BRD.pdf", "Business Requirements Document", ["docs/requirements/business-requirements.md"]),
    ("03-FRD.pdf", "Functional Requirements Document", ["docs/requirements/functional-requirements.md"]),
    ("04-System-Architecture.pdf", "System Architecture", ["docs/architecture/system-architecture.md"]),
    ("05-Technical-Design.pdf", "Technical Design", ["docs/architecture/technical-design.md"]),
    ("06-Installation-Guide.pdf", "Installation and Configuration Guide", ["docs/installation/installation-guide.md"]),
    ("07-User-Manual.pdf", "End-User Manual", ["docs/user-manual/end-user-manual.md"]),
    ("08-Developer-Manual.pdf", "Developer Manual", ["docs/developer-manual/project-map.md"]),
    ("09-AI-Agent-and-RAG.pdf", "AI Agent and RAG Architecture", ["docs/ai/agent-workflow.md", "docs/ai/rag-architecture.md"]),
    ("10-Security-Documentation.pdf", "Security Documentation", ["docs/security/security-architecture.md", "docs/research/antigravity-isolation-audit.md"]),
    ("11-Test-Report.pdf", "Testing and Quality Report", ["docs/testing/test-status.md", "docs/testing/acceptance-and-security-matrix.md"]),
    ("12-Deployment-Guide.pdf", "Cloudflare Deployment Guide", ["docs/deployment/cloudflare-deployment.md"]),
    ("13-Development-Time.pdf", "Development Time Report", ["docs/operations/development-time.md"]),
    ("14-Known-Limitations.pdf", "Known Limitations and Future Scope", ["docs/limitations.md"]),
    ("15-Technical-Defence-Guide.pdf", "Interview and Technical Defence Guide", ["docs/developer_manual/technical-defence.md"]),
    ("21-Submission-Checklist.pdf", "Submission Checklist", ["docs/submission/checklist.md", "docs/submission/status.md"]),
    ("22-Project-Access-Information.pdf", "Project Access Information", ["docs/submission/access-information.md"]),
]

PDF_TARGETS = {src: filename for filename, _, sources in PDFS for src in sources}
EVIDENCE_DIRS = {
    "evidence": OUT / "test-evidence",
    "diagrams": OUT / "diagrams",
    "screenshots": OUT / "screenshots",
}

CSS_TEXT = """
@page {
  size: A4;
  margin: 20mm 18mm 21mm;
  @top-left { content: "Odoo 19 AI Sales Agent"; color: #617184; font: 8.5pt "Noto Sans"; }
  @top-right { content: string(doc-title); color: #617184; font: 8.5pt "Noto Sans"; }
  @bottom-left { content: "Developed by Tuhin Das · Working snapshot · 10 December 2026"; color: #617184; font: 8pt "Noto Sans"; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); color: #617184; font: 8pt "Noto Sans"; }
}
@page:first {
  margin: 0;
  @top-left { content: none; }
  @top-right { content: none; }
  @bottom-left { content: none; }
  @bottom-right { content: none; }
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { color: #243447; font: 10.5pt/1.48 "Noto Sans", sans-serif; }
.cover {
  height: 297mm; padding: 28mm 22mm 22mm; background: #14243a; color: #fff;
  page-break-after: always; display: flex; flex-direction: column; overflow: hidden;
}
.cover img { width: 48mm; height: auto; margin: 0 0 28mm; }
.cover h1 { color: #fff; font-size: 29pt; line-height: 1.16; border: 0; margin: 0 0 12mm; }
.cover .sub { color: #d6e5f3; font-size: 15pt; max-width: 155mm; }
.cover .identity { margin: auto 0 0; color: #d6e5f3; font-size: 11pt; line-height: 1.35; }
.cover .stamp { margin: 8mm 0 0; color: #b9c9d8; font-size: 9pt; }
.watermark {
  position: fixed; left: 15%; top: 46%; transform: rotate(-35deg);
  font-size: 44pt; font-weight: bold; color: #14243a; opacity: .035; z-index: -1;
}
h1 { string-set: doc-title content(); color: #14243a; font-size: 23pt; line-height: 1.2; margin: 0 0 7mm; border-bottom: 1.2pt solid #d5dee7; padding-bottom: 4mm; }
h2 { color: #14243a; font-size: 16pt; line-height: 1.25; margin: 8mm 0 3mm; break-after: avoid; }
h3 { color: #2768a8; font-size: 12pt; margin: 6mm 0 2.5mm; break-after: avoid; }
h4 { color: #243447; font-size: 10.5pt; margin: 5mm 0 2mm; break-after: avoid; }
p { margin: 0 0 3.5mm; orphans: 3; widows: 3; }
a { color: #2768a8; text-decoration: underline; }
ul, ol { margin: 0 0 4mm 6mm; padding-left: 5mm; }
li { margin: 0 0 1.5mm; }
blockquote { border-left: 3pt solid #2768a8; background: #eaf2f9; margin: 4mm 0; padding: 3mm 4mm; }
table { width: 100%; border-collapse: collapse; table-layout: fixed; margin: 4mm 0 6mm; font-size: 8.4pt; break-inside: auto; }
thead { display: table-header-group; }
tr { break-inside: avoid; page-break-inside: avoid; }
th, td { border: .5pt solid #d5dee7; padding: 2.2mm 2.4mm; vertical-align: top; overflow-wrap: anywhere; }
th { background: #eaf2f9; color: #14243a; text-align: left; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f1f4f7; border: .5pt solid #d5dee7; padding: 3mm; font: 8.2pt/1.35 "Noto Sans Mono", monospace; break-inside: avoid; }
code { font: 8.7pt "Noto Sans Mono", monospace; overflow-wrap: anywhere; }
img { max-width: 100%; max-height: 225mm; display: block; margin: 3mm auto; }
hr { border: 0; border-top: .7pt solid #d5dee7; margin: 7mm 0; }
.toc-page { page-break-after: always; }
.toc-page h1 { margin-top: 0; }
.toc ul { list-style: none; margin: 0; padding-left: 0; }
.toc ul ul { margin-left: 6mm; }
.toc li { margin: 1.4mm 0; }
.chapter + .chapter { page-break-before: always; }
"""

SNAPSHOT_DATE = datetime.now().strftime("%d %B %Y").lstrip("0")
CSS_TEXT = CSS_TEXT.replace("9 December 2026", SNAPSHOT_DATE)

def fix_links_and_images(fragment: str, source: Path, prefix: str) -> str:
    def rewrite_attr(match: re.Match[str]) -> str:
        attr, raw = match.group(1), html.unescape(match.group(2))
        if raw.startswith(("http://", "https://", "mailto:", "#", "data:")):
            return f'{attr}="{html.escape(raw, quote=True)}"'
        target, mark, anchor = raw.partition("#")
        path = (source.parent / target).resolve()
        if attr == "src":
            if path.exists():
                if path.is_relative_to(DOCS):
                    rel = path.relative_to(DOCS).as_posix()
                    mapped = OUT / "docs-site" / rel
                    if path.suffix == ".svg" or path.suffix == ".png":
                        copied = OUT / "diagrams" / path.name
                        if copied.exists():
                            mapped = copied
                    return f'{attr}="{html.escape(mapped.as_uri(), quote=True)}"'
                for key, dest in EVIDENCE_DIRS.items():
                    if path.parent == DOCS / "testing" / "evidence" and dest.exists():
                        candidate = dest / path.name
                        if candidate.exists():
                            return f'{attr}="{html.escape(candidate.as_uri(), quote=True)}"'
                return f'{attr}="{html.escape(path.as_uri(), quote=True)}"'
            return f'{attr}="{html.escape(raw, quote=True)}"'
        if target.endswith(".md"):
            source_key = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else ""
            if source_key in PDF_TARGETS:
                href = "./" + quote(PDF_TARGETS[source_key])
            elif source_key.startswith("docs/"):
                html_path = source_key[5:-3] + ".html"
                href = "./docs-site/" + quote(html_path, safe="/")
            else:
                href = raw
        elif target.endswith(".txt") and path.is_file():
            candidate = OUT / "test-evidence" / path.name
            href = "./test-evidence/" + quote(path.name) if candidate.exists() else raw
        elif target.endswith((".png", ".svg", ".dot")) and path.is_file():
            candidate = OUT / "diagrams" / path.name
            href = "./diagrams/" + quote(path.name) if candidate.exists() else raw
        else:
            href = raw
        if mark:
            href += "#" + quote(anchor, safe="-_.:")
        return f'{attr}="{html.escape(href, quote=True)}"'
    return re.sub(r'\b(href|src)="([^"]*)"', rewrite_attr, fragment)

def prefix_heading_ids(fragment: str, prefix: str) -> tuple[str, str]:
    ids = re.findall(r'<h[1-6]\s+id="([^"]+)"', fragment)
    mapping = {old: prefix + old for old in ids}
    for old, new in mapping.items():
        fragment = fragment.replace(f'id="{old}"', f'id="{new}"')
        fragment = fragment.replace(f'href="#{old}"', f'href="#{new}"')
    return fragment, mapping

def render_pdf(filename: str, title: str, source_keys: list[str]) -> None:
    body_parts: list[str] = []
    toc_parts: list[str] = []
    for i, key in enumerate(source_keys):
        source = ROOT / key
        text_source = source.read_text(encoding="utf-8")
        md = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "attr_list", "admonition", "sane_lists"])
        fragment = md.convert(text_source)
        fragment, mapping = prefix_heading_ids(fragment, f"c{i+1}-")
        fragment = fix_links_and_images(fragment, source, f"c{i+1}-")
        toc = md.toc
        for old, new in mapping.items():
            toc = toc.replace(f'href="#{old}"', f'href="#{new}"')
        toc = fix_links_and_images(toc, source, f"c{i+1}-")
        body_parts.append(f'<section class="chapter">{fragment}</section>')
        toc_parts.append(toc)
    toc_body = "<div class='toc'>" + "".join(toc_parts) + "</div>"
    logo_path = DOCS / "assets" / "td_wordmark.svg"
    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title></head>
<body>
<div class="watermark">Tuhin Das · Odoo AI Sales Agent</div>
<section class="cover">
<img src="{logo_path.as_uri()}" alt="TD developer wordmark">
<h1>{html.escape(title)}</h1>
<p class="sub">Odoo 19 AI Sales Agent<br>Developed by Tuhin Das</p>
<p class="identity">AI Engineering · ERP Automation · Software Development<br>Working proof-of-concept snapshot</p>
<p class="stamp">{SNAPSHOT_DATE} · Editable Markdown source: docs/</p>
</section>
<section class="toc-page"><h1>Contents</h1>{toc_body}</section>
{''.join(body_parts)}
</body></html>"""
    target = OUT / filename
    HTML(string=html_doc, base_url=ROOT.as_uri()).write_pdf(
        target=str(target),
        stylesheets=[CSS(string=CSS_TEXT)],
        presentational_hints=True,
    )
    print(f"{filename}: {target.stat().st_size} bytes")

def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, title, sources in PDFS:
        render_pdf(filename, title, sources)

if __name__ == "__main__":
    main()
