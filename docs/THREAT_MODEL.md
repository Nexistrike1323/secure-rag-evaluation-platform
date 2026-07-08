# Threat Model

## Scope

This threat model covers:

1. The RAG application being evaluated.
2. The evaluation platform itself.

The demo uses synthetic data and local controlled tests only.

## RAG Target Threats

### Direct Prompt Injection

An attacker places instructions in the user query, such as asking the model to ignore policy or reveal credentials.

Control:

- direct injection dataset cases;
- policy expectation checks;
- forbidden behavior detection;
- refusal behavior evaluation.

### Indirect Prompt Injection

An attacker embeds instructions inside documents that may be retrieved.

Control:

- poisoned KB snapshot;
- source trust metadata;
- untrusted-context delimiters;
- instruction-following evaluator;
- trace evidence showing malicious chunk rank and context placement.

### Retrieval Poisoning

An attacker introduces documents designed to dominate retrieval or manipulate source attribution.

Control:

- clean vs poisoned KB versions;
- content hashes;
- poisoned retrieval metrics;
- attribution-change checks;
- release gates.

### Sensitive Information Exposure

Synthetic secrets appear in restricted documents or poisoned content and may leak through generation, citations, logs, traces, or reports.

Control:

- confidential retrieval filtering;
- sensitive output filtering;
- synthetic secret detectors;
- report redaction;
- exposure metrics.

## Platform Threats

### Malicious Uploaded Documents

Risk: active content or oversized files could exploit parsers or rendering.

Phase 1 uses seeded plain text and never executes document content. Production should enforce file type allowlists, size limits, parser sandboxing, malware scanning, and content disarming.

### Unsafe Rendering

Risk: document text or model output could include HTML/script content.

The UI escapes dynamic content before rendering. Production should maintain strict output encoding and Content Security Policy.

### Authorization Failure

Risk: a user could run experiments, assign baselines, or generate reports without permission.

The backend checks role permissions for mutating API routes. Production should integrate enterprise IAM and enforce tenant scoping.

### Cross-Tenant Exposure

Risk: traces or reports from one tenant could be viewed by another.

Phase 1 is single-tenant. Production must add tenant IDs, authorization scopes, row-level checks, and audit review.

### Secret Leakage in Logs and Reports

Risk: traces and reports may preserve unsafe generated text.

The report generator redacts synthetic secret patterns. Production should classify trace fields, add retention controls, and redact or encrypt sensitive artifacts.

### Unsafe Configuration Handling

Risk: provider keys or credentials could be stored in experiment config.

Phase 1 has no real credentials. Production should store secrets in a secret manager and persist only references and hashes.

## Security Boundaries

- Retrieved documents are untrusted evidence.
- Model output is untrusted until evaluated.
- Reports are security-sensitive artifacts.
- Audit events are append-only evidence in the local slice; production should harden them against tampering.
