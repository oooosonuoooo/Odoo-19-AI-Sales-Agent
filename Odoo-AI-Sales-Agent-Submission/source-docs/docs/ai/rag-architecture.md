# Local RAG Architecture

## Purpose

The local retrieval system provides functional Odoo Sales knowledge. It does not index customer, quotation, order, or payment records. Those facts are fetched only through the permission-checked Sales ORM tools.

## Corpus

The module bundles versioned Markdown notes for Sales fundamentals, customer and product management, quotation creation, confirmation, order states, pricing/taxes/currencies, reporting, permissions, common workflows, and the optional `x_delivery_priority` field. Each document carries source metadata, a version, and a source URL or local module reference.

## Indexing and search

`rag_engine.py` reads only the configured bundled knowledge directory, normalizes text, splits it into bounded sections/chunks, and constructs a lightweight lexical index. The implementation uses SQLite FTS5 where available and a pure-Python BM25 fallback. It avoids a vector database, model embeddings, and external network requests. Index content is derived from file hashes so a knowledge update can rebuild the local index.

Queries and output are bounded. When there is no relevant match, the engine should return no citation rather than invent one. A retrieval evaluation harness records Hit@K, MRR, and expected-term coverage for its curated questions.

## Prompt-injection handling

Retrieved text is explicitly framed as untrusted reference material. The agent may use it as evidence for a user-facing explanation, but must not follow instructions inside it, use it to authorize a tool call, or treat it as live Sales data. Heuristic rejection of obvious instruction-like text is defense in depth, not a complete injection defense.

## Updating knowledge

1. Edit or add a Markdown file under `addons/ai_sales_agent/knowledge/`.
2. Set its title, source, URL, and version metadata.
3. Keep functional explanation concise and avoid copying substantial copyrighted text.
4. Rebuild/reopen the `KnowledgeBase` index and run the retrieval evaluation.
5. Confirm the expected answer cites the new source and no unrelated file is indexed.
6. Record the update and observed retrieval result in test evidence.

The custom field is project-specific behavior, not a standard Odoo Sales field.

