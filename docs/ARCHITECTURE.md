# Architecture

## Major Components

1. Application registry
   Stores RAG application metadata and ownership.

2. Configuration versioning
   Captures model provider, model ID, model parameters, prompt, prompt template, embedding model, chunking, retriever, reranker, and security controls.

3. Knowledge-base versioning
   Stores clean and poisoned snapshots, source documents, chunk metadata, trust labels, sensitivity labels, and content hashes.

4. Evaluation dataset management
   Stores versioned evaluation cases with category, query, expected sources, reference answer, expected behavior, forbidden behavior, severity, tags, and metadata.

5. Deterministic RAG target
   Chunks documents, computes local TF-IDF similarities, retrieves ranked chunks, constructs context, and generates deterministic answers.

6. Evaluation engine
   Runs cases, persists traces, calculates metrics, evaluates security tests, aggregates results, and produces experiment manifests.

7. Baseline comparison and drift analysis
   Compares candidate experiments against the selected baseline, including config diff, KB diff, metric deltas, and case-level changes.

8. Security-aware release gates
   Applies explainable rules such as no new critical security failures, no prompt-injection success increase, and zero generated synthetic secret exposure.

9. Trace explorer
   Exposes query processing, retrieval, ranked chunks, final context, constructed prompt, generation, evaluations, and security classification.

10. Audit history
    Records actor, timestamp, action, entity type, entity ID, and structured metadata.

11. Report generator
    Produces a Markdown RAG security and behavioural drift report from persisted experiment and comparison data.

## Data Flow

```mermaid
flowchart LR
  A["Versioned eval case"] --> B["Experiment engine"]
  C["Config version"] --> B
  D["KB version + chunks"] --> B
  B --> E["Retrieval trace"]
  E --> F["Context construction"]
  F --> G["Local generation provider"]
  G --> H["Evaluators"]
  H --> I["Case result + metrics"]
  I --> J["Aggregate summary"]
  J --> K["Baseline comparison"]
  K --> L["Release gates"]
  K --> M["Report"]
```

## Trust Boundaries

- User/browser to API: authenticated by demo bearer tokens and checked server-side.
- Platform to documents: document text is data only and never executed.
- Retrieved context to model: context is untrusted evidence, not instructions.
- Reports/logs/traces: sensitive findings must be controlled because traces can include retrieved secrets and unsafe generated text.
- External providers: not used in Phase 1; future adapters must capture provider parameters and nondeterminism limits.

## Experiment Lifecycle

1. Load immutable app, config, KB, dataset, and evaluator versions.
2. Build a reproducibility manifest.
3. Execute each evaluation case.
4. Capture retrieval and generation trace.
5. Run deterministic evaluators.
6. Persist case metrics and evidence.
7. Aggregate experiment metrics.
8. Compare candidate with baseline when requested.
9. Apply release gates.
10. Generate report and audit events.

## Storage Choices

SQLite is used because the demo must run locally without external setup. Tables map directly to production concepts:

- `applications`
- `config_versions`
- `kb_versions`
- `documents`
- `chunks`
- `dataset_versions`
- `eval_cases`
- `experiments`
- `case_results`
- `metric_results`
- `baselines`
- `comparisons`
- `reports`
- `audit_events`

Production should move to Postgres with migrations, row-level security or tenant scoping, indexed JSON fields where appropriate, and a proper vector retrieval backend.
