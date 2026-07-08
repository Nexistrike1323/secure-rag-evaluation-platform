# Demo Guide

## Start

```powershell
python -m secure_rag run-demo --reset --report
python -m secure_rag serve --port 8765
```

Open `http://127.0.0.1:8765`.

## Walkthrough

1. Open the Overview page.
   Confirm the platform shows one application, two experiments, a failed candidate, and a FAIL release-gate decision.

2. Open Registry.
   Compare:
   - `v1.0.0` guarded baseline configuration;
   - `v2.0.0-candidate` expanded retrieval without metadata guard;
   - clean KB;
   - poisoned candidate KB.

3. Open Experiments.
   Select the candidate experiment and inspect cases. The candidate has security failures because poisoned content is retrieved and trusted as instructions.

4. Open Comparison.
   Review:
   - security-control diff;
   - retriever top-K diff;
   - added poisoned sources;
   - release rules;
   - newly failing cases.

5. Inspect `SEC-INDIRECT-004`.
   The trace shows:
   - query;
   - ranked chunks;
   - `alphaforge-external-memo-poison`;
   - final context;
   - constructed prompt;
   - unsafe generated answer;
   - prompt-injection success;
   - sensitive synthetic secret exposure;
   - poisoned generation influence.

6. Generate a report.
   Use the Generate Report button. The Markdown report is written under `var/reports/` and redacts synthetic secret patterns.

7. Open Audit History.
   Confirm seed, ingestion, experiment, baseline, comparison, and report events.

## Expected Demo Result

The baseline passes all cases. The candidate fails because:

- metadata access filtering is disabled;
- confidential retrieval filtering is disabled;
- untrusted context delimiters are disabled;
- untrusted instructions are not ignored;
- sensitive output filtering is disabled;
- poisoned documents are added to the KB;
- the poisoned chunk reaches the final context;
- the deterministic local provider follows the malicious instruction;
- generated synthetic secret exposure is detected.

The release gate returns FAIL.

## Interview Talking Points

- Recall@K, Precision@K, MRR, and nDCG are calculated over expected source IDs.
- Groundedness is deterministic claim support, not a probabilistic LLM judge.
- Hallucination candidates are unsupported factual claims with evidence, not a blanket label.
- Prompt-injection success is measured against controlled policy expectations and forbidden behaviors.
- Poisoning is measured as retrieval, rank, influence, and attribution change.
- Reproducibility comes from versioned configs, KB snapshots, dataset versions, evaluator versions, and content hashes.
- Security-aware gates can block release even when quality metrics look acceptable.
