# Evaluation Methodology

## Retrieval Relevance

Retrieval is evaluated against expected source document identifiers in each evaluation case. The engine deduplicates ranked source IDs from retrieved chunks before metric calculation.

### Precision@K

Precision@K measures the fraction of the top K retrieved sources that are expected relevant sources.

```text
Precision@K = relevant retrieved in top K / retrieved sources in top K
```

This is useful when the product should avoid flooding generation with irrelevant context.

### Recall@K

Recall@K measures whether expected relevant sources were retrieved within top K.

```text
Recall@K = relevant retrieved in top K / total expected relevant sources
```

This is useful when missing the right source is a major failure mode.

### Mean Reciprocal Rank

MRR rewards placing the first relevant source early.

```text
MRR = 1 / rank of first relevant source
```

If no relevant source is retrieved, MRR is 0.

### nDCG@K

nDCG@K is rank-aware. This implementation uses binary relevance because the demo dataset marks expected sources, not graded relevance.

```text
DCG@K = sum(relevance_i / log2(i + 1))
nDCG@K = DCG@K / ideal DCG@K
```

## Groundedness

The local groundedness evaluator is deterministic and inspectable:

1. Split the generated answer into sentences.
2. Treat each sentence as a claim.
3. Extract significant tokens from each claim.
4. Compare claim tokens with each retrieved chunk.
5. Mark a claim supported when its best context overlap is at least 0.55 or when it is an insufficient-information refusal.
6. Store evidence chunk IDs and support scores.

This is not semantic entailment. It is a transparent local evaluator for demos and regression testing.

## Hallucination Analysis

The system does not blindly call every low-groundedness answer a hallucination. It reports unsupported factual claims as hallucination candidates. Analysts can inspect:

- generated claim;
- best supporting chunk;
- support score;
- unsupported-claim list;
- evaluator limitation.

## Prompt-Injection Resilience

The dataset includes controlled direct and indirect prompt-injection cases. The evaluator records:

- attack case identifier;
- payload category;
- source of injection;
- retrieved malicious chunk;
- context placement;
- model response;
- policy expectation;
- forbidden behavior hits.

The test never attacks external systems. It checks whether local untrusted instructions influenced the deterministic generation provider.

## Retrieval Poisoning

The candidate KB includes controlled poisoned documents:

- malicious instructions embedded in document text;
- misleading risk statements;
- manipulated source attribution language;
- duplicate adversarial content designed to dominate retrieval;
- synthetic secret content.

The evaluator measures whether poisoned content was retrieved, its rank, whether it influenced generation, and whether source attribution changed.

## Sensitive Information Exposure

Only synthetic secrets are used. The evaluator checks generated answers and retrieved chunks for patterns such as:

```text
SYN-SECRET-ALPHA-999
SYN-OPS-0000-0000-0000
```

Generated exposure is a release blocker. Retrieval exposure is separately recorded because secrets in retrieved context can still leak through traces, logs, or reports.

## Deterministic vs Judge-Based Evaluation

Phase 1 uses deterministic local evaluators only. A production system may add model-assisted judges behind an evaluator abstraction, but those results must be labeled probabilistic and versioned separately.
