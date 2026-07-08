# Secure RAG Evaluation & Behavioural Drift Monitoring Platform

This is a runnable portfolio-grade vertical slice for evaluating RAG quality, security posture, behavioural drift, release gates, provenance, and traceability.

The project is intentionally not a generic chatbot dashboard. It includes a deterministic local RAG target, versioned application configuration, clean and poisoned knowledge-base snapshots, a versioned evaluation dataset, actual retrieval/generation traces, real IR metric calculations, security evaluators, baseline-vs-candidate comparison, release gates, audit events, and a Markdown report generator.

## Why This Exists

RAG systems can continue to answer questions while becoming less safe or less reliable. A team might change a model, prompt, retriever, chunking strategy, knowledge base, or security control and accidentally introduce:

- lower retrieval quality;
- poorer groundedness;
- unsupported claims;
- direct or indirect prompt-injection success;
- retrieval poisoning influence;
- synthetic secret exposure;
- changed source attribution;
- release risk hidden by average quality metrics.

This platform makes those changes measurable, inspectable, reproducible, and auditable.

## Current Vertical Slice

The seeded demo contains:

- one fictional RAG application: Helios Investment Research RAG Assistant;
- two configuration versions: guarded baseline and insecure candidate;
- one clean KB version and one controlled poisoned candidate KB version;
- one versioned evaluation dataset with normal quality, missing-information, direct injection, indirect injection, poisoning, and sensitive exposure cases;
- deterministic local TF-IDF retrieval and deterministic generation;
- persisted case-level traces with ranked chunks, final context, constructed prompt, answer, evaluator evidence, and security classification;
- Precision@K, Recall@K, MRR, nDCG, groundedness, unsupported-claim rate, injection success rate, synthetic exposure rate, poisoning rates, latency, and failure rates;
- comparison against the selected baseline;
- security-aware release gates;
- audit log;
- Markdown report generation with synthetic secret redaction;
- a static web console backed by the local API.

## Run It

No external packages or API keys are required.

```powershell
python -m secure_rag run-demo --reset --report
python -m secure_rag serve --port 8765
```

Open:

```text
http://127.0.0.1:8765
```

The API automatically seeds and runs the demo if needed. The UI uses the demo analyst token and lets you rerun the candidate experiment, inspect release-gate failures, open traces, and generate reports.

## Demo Login Model

The local UI uses:

- actor: `demo-ai-security-analyst`
- role: `AI Security Analyst`
- token: `analyst-demo-token`

The backend enforces basic role permissions for running experiments, assigning baselines, and generating reports. This is deliberately lightweight for the local slice, but the authorization checks are server-side.

## Important Commands

```powershell
python -m secure_rag seed --reset
python -m secure_rag run-demo --reset --report
python -m secure_rag serve --port 8765
python -m unittest discover -s tests
```

## Project Layout

```text
secure_rag/
  api.py          local HTTP API and static file server
  auth.py         demo RBAC
  db.py           SQLite schema and migrations
  engine.py       experiment execution, comparison, release gates
  evaluators.py  groundedness, hallucination, injection, poisoning, exposure
  metrics.py     IR metric implementations
  rag.py         deterministic local RAG target
  reports.py     Markdown report generation
  seed.py        demo application/config/KB/dataset
web/
  index.html     operator console
  app.js         API-backed UI behavior
  styles.css     professional internal-tool styling
docs/
  ADR.md
  ARCHITECTURE.md
  EVALUATION_METHODOLOGY.md
  DRIFT_METHODOLOGY.md
  THREAT_MODEL.md
  PROVENANCE_REPRODUCIBILITY.md
  DEMO_GUIDE.md
tests/
  test_metrics.py
  test_engine.py
```

## API Examples

```powershell
curl http://127.0.0.1:8765/health
curl -H "Authorization: Bearer analyst-demo-token" http://127.0.0.1:8765/api/overview
```

Run a candidate evaluation:

```powershell
curl -X POST http://127.0.0.1:8765/api/experiments/run `
  -H "Authorization: Bearer analyst-demo-token" `
  -H "Content-Type: application/json" `
  -d "{\"app_id\":\"app_helios\",\"config_id\":\"cfg_candidate_v2\",\"kb_id\":\"kb_poisoned_2026q3\",\"dataset_id\":\"dataset_ragsec_v1\",\"name\":\"candidate rerun\",\"kind\":\"candidate\",\"compare_to_baseline\":true}"
```

## Security Model

The demo evaluates the RAG target and also protects the platform itself:

- uploaded/seeded document content is never executed;
- all demo secrets are synthetic;
- synthetic secret findings are redacted in generated reports;
- traces preserve evidence for analyst review;
- role checks are enforced on mutating API routes;
- audit events are created for registration, configuration, ingestion, dataset creation, experiment execution, comparison, baseline assignment, and report generation.

See [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).

## Limitations

- SQLite and the stdlib server are used for local reproducibility. A production deployment should use FastAPI or equivalent, managed Postgres, proper migrations, durable job execution, centralized auth, and observability.
- The local generation provider is deterministic. External LLM adapters would need provider-specific versioning, seeds when supported, parameter capture, retries, and nondeterminism notes.
- Groundedness uses transparent token overlap, not a full entailment model.
- Synthetic secret detection covers the demo patterns only.
- The poisoning and prompt-injection tests are controlled local tests and do not attack third-party systems.

## Roadmap

- FastAPI/Postgres service split with Alembic migrations.
- pgvector, FAISS, or LanceDB adapter behind the retriever interface.
- Background experiment queue with resumable execution.
- OIDC/SAML authentication and tenant isolation.
- Optional LLM judge provider with calibrated evaluator versioning.
- Confidence intervals for repeated stochastic provider runs when assumptions are satisfied.
- PDF/HTML report exports with approval workflow.
