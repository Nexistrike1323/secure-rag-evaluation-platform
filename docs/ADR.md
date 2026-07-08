# Architecture Decision Record

## Decision

Build a dependency-free local vertical slice using Python stdlib, SQLite, a deterministic local RAG target, and a static web console served by the same process.

## Context

The platform must be runnable without paid APIs or package downloads. The core interview value is not infrastructure volume; it is whether the system demonstrates defensible RAG evaluation, security testing, drift comparison, provenance, traceability, and release gates.

## Selected Architecture

- Runtime: Python stdlib.
- Persistence: SQLite with explicit schema tables.
- API: local HTTP server using `http.server`.
- UI: static HTML/CSS/JavaScript.
- RAG target: deterministic TF-IDF retrieval plus deterministic generation.
- Reports: Markdown export with synthetic secret redaction.
- Tests: `unittest`.

## Why Not Add More Infrastructure Now

FastAPI, Postgres, vector extensions, and background workers are appropriate production choices, but they would add setup friction in this sandbox. The local slice keeps the important domain mechanics real:

- versioned configs and KB snapshots;
- content hashes;
- actual metric calculations;
- complete traces;
- release-gate decisions from persisted results;
- audit events.

## Production Evolution

The code is intentionally separated by domain so the following replacements are straightforward:

- `api.py` -> FastAPI routers and dependency injection;
- `db.py` -> SQLAlchemy/Alembic/Postgres;
- `rag.py` retrieval -> pgvector, FAISS, LanceDB, or managed vector service;
- deterministic provider -> provider adapters for OpenAI, Azure OpenAI, Anthropic, local vLLM, or Ollama;
- synchronous execution -> background job queue;
- demo RBAC -> enterprise IAM.

## Consequences

Positive:

- fully runnable with no network;
- deterministic and reproducible;
- small enough to inspect in an interview;
- tests cover metrics and end-to-end security regression behavior.

Tradeoffs:

- SQLite is not a multi-tenant production database;
- the HTTP server is not a production ASGI stack;
- local evaluators are transparent but limited;
- no distributed worker model in Phase 1.
