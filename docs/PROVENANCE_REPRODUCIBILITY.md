# Provenance and Reproducibility

## Versioned Artifacts

Every experiment records:

- application ID;
- configuration ID, version, and hash;
- model provider and model ID;
- model parameters;
- system prompt and prompt template;
- embedding model;
- chunking strategy;
- retriever configuration;
- reranker;
- security controls;
- knowledge-base ID, version, hash, poison status;
- source documents and document hashes;
- dataset ID, version, and hash;
- evaluator versions.

## Content Hashing

Hashes are SHA-256 over stable JSON or text payloads. They are used for:

- configuration versions;
- KB versions;
- source documents;
- chunks;
- dataset versions;
- experiment content.

Hashes prove which local artifacts were evaluated and make accidental changes visible.

## Reproducibility Manifest

Each experiment stores a manifest in the `experiments.manifest` field. It answers:

- Which application was tested?
- Which model and prompt configuration was used?
- Which KB snapshot was used?
- Which source documents and hashes were present?
- Which dataset version was used?
- Which evaluator versions were used?
- What reproducibility boundaries apply?

## Reproducibility Boundaries

The local provider is deterministic, so the seeded demo is reproducible.

External LLM providers are different:

- model aliases can change;
- providers may not expose exact model patch versions;
- sampling and server-side behavior may be nondeterministic;
- retrieval stores can change if re-indexed;
- latency and token accounting can vary.

Production adapters should record provider, model, endpoint, parameters, seed support, request IDs, response metadata, retries, and any provider-published version identifiers.

## Auditability

Audit events are emitted for:

- application registration;
- configuration version creation;
- knowledge-base creation;
- document addition;
- dataset version creation;
- experiment creation;
- experiment execution;
- baseline assignment or replacement;
- experiment comparison;
- report generation.

Manual overrides are not implemented in Phase 1. If added, they should require justification and be preserved in audit history.
