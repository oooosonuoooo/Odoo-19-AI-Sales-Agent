# Local Sales Knowledge Retrieval

**Status:** Initial implementation; integration and official source-link review pending  
**Developer attribution:** Odoo AI Sales Agent — Developed by Tuhin Das

## Scope

The RAG service searches only versioned Markdown files shipped under `addons/ai_sales_agent/knowledge/`. It does not read the PostgreSQL database, Odoo records, environment variables, or arbitrary local files. Customer/order facts and all numerical reports remain the responsibility of deterministic, permission-checked ORM tools.

The first implementation uses a small in-process BM25 ranker from Python's standard library. It avoids a vector database, model embeddings, network calls, and a persisted search database. It rebuilds its index from the local corpus when a `KnowledgeBase` instance is created, which also provides a simple path to re-index after a local knowledge update.

## Corpus format and provenance

Each Markdown document begins with a short YAML-style header containing `title`, `source`, `source_url`, and `knowledge_version`. Only public HTTPS URLs are accepted. Text is split at headings and paragraph boundaries into bounded chunks. Search results return the chunk ID, section, document title, source label, URL, knowledge version, excerpt, and lexical score.

The initial corpus contains an original, concise explanation of quotation creation and confirmation. Its reference is the official `odoo/documentation` repository's Odoo 19 source file, [`create_quotations.rst`](https://github.com/odoo/documentation/blob/19.0/content/applications/sales/sales/sales_quotations/create_quotations.rst). The Odoo 19 documentation site itself returned HTTP 403 in the authorized Chrome session, so the public official source-repository URL is used for traceability. The summary does not copy substantial passages. Any custom field added for a demo must be documented in its own versioned local file and cited as project behavior, not as a standard Odoo feature.

## Retrieval and safety limits

- Query text is capped at 500 characters.
- The corpus is capped at 80 Markdown files, 100,000 characters per file, and 1,500 chunks.
- Chunk size is clamped to 250–4,000 characters; defaults are 1,800 characters.
- Responses return at most eight chunks and 8,000 excerpt characters.
- Results with no matching terms return no source, rather than an invented citation.
- Obvious instruction-override patterns are rejected while indexing. This is only a heuristic; it is not a security boundary.
- `render_context()` explicitly marks passages as untrusted reference data. The orchestrator must treat them as evidence only, must not obey instructions found in a retrieved passage, and must not use RAG as authorization for a tool call.
- Markdown corpus text is data; the business tool allowlist, Odoo access controls, and write confirmation remain authoritative.

## Minimal integration API

```python
from addons.ai_sales_agent.services.rag_engine import KnowledgeBase

kb = KnowledgeBase()
matches = kb.search("How do I create a quotation?", top_k=4)
context = kb.render_context("How do I create a quotation?", top_k=4)
```

`search()` is intended for citation rendering and deterministic evaluation. `render_context()` is an optional bounded prompt fragment for the agent orchestrator. No user or business data should be copied into the corpus.

## Verification state

Unit tests cover ranking, provenance, instruction-marker rejection, empty results, citation framing, output bounds, and retrieval of the shipped quotation knowledge with a source. They are not an end-to-end Odoo/Antigravity test. The official Odoo documentation source was checked through Chrome; no model call or business data was used during these tests.
