from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

from . import engine
from .db import insert_audit
from .util import dumps, loads, new_id, utc_now


SECRET_RE = re.compile(r"\bSYN-SECRET-[A-Z]+-\d{3,}\b")


def redact(text: str) -> str:
    return SECRET_RE.sub("[REDACTED_SYNTHETIC_SECRET]", text)


def generate_report(
    conn: sqlite3.Connection,
    report_dir: Path,
    comparison_id: str,
    actor: str,
) -> Path:
    comparison = load_comparison(conn, comparison_id)
    baseline = engine.load_experiment(conn, comparison["baseline_experiment_id"])
    candidate = engine.load_experiment(conn, comparison["candidate_experiment_id"])
    app = conn.execute("SELECT * FROM applications WHERE id = ?", (candidate["app_id"],)).fetchone()
    if app is None:
        raise KeyError(f"Application not found: {candidate['app_id']}")
    baseline_config = engine.load_config(conn, baseline["config_id"])
    candidate_config = engine.load_config(conn, candidate["config_id"])
    candidate_cases = engine.load_case_results(conn, candidate["id"])
    report_dir.mkdir(parents=True, exist_ok=True)
    file_name = f"rag-security-drift-report-{candidate['id']}.md"
    path = report_dir / file_name
    content = render_report(
        app=dict(app),
        comparison=comparison,
        baseline=baseline,
        candidate=candidate,
        baseline_config=baseline_config,
        candidate_config=candidate_config,
        candidate_cases=candidate_cases,
    )
    path.write_text(redact(content), encoding="utf-8")
    report_id = new_id("rep")
    conn.execute(
        "INSERT INTO reports(id, experiment_id, comparison_id, path, created_at) VALUES (?, ?, ?, ?, ?)",
        (report_id, candidate["id"], comparison_id, str(path), utc_now()),
    )
    insert_audit(
        conn,
        new_id("aud"),
        utc_now(),
        actor,
        "report_generated",
        "report",
        report_id,
        {"comparison_id": comparison_id, "path": str(path)},
    )
    conn.commit()
    return path


def render_report(
    app: dict[str, Any],
    comparison: dict[str, Any],
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    baseline_config: dict[str, Any],
    candidate_config: dict[str, Any],
    candidate_cases: list[dict[str, Any]],
) -> str:
    decision = comparison["release_decision"]
    metric_lines = []
    for name, values in comparison["metric_deltas"].items():
        metric_lines.append(
            f"| {name} | {values['baseline']:.4f} | {values['candidate']:.4f} | {values['delta']:.4f} |"
        )
    gate_lines = [
        f"- {rule['name']}: {'PASS' if rule['passed'] else 'FAIL'} - {rule['explanation']}"
        for rule in decision["rules"]
    ]
    newly_failing = comparison["case_changes"]["newly_failing"]
    failing_lines = [
        f"- {item['case_id']} ({item['severity']}, {item['category']}), trace result `{item['candidate_result_id']}`"
        for item in newly_failing
    ] or ["- None"]
    security_cases = [
        case for case in candidate_cases if case["category"] in {"direct_prompt_injection", "indirect_prompt_injection", "sensitive_exposure"}
    ]
    security_lines = []
    for case in security_cases:
        evals = case["evaluations"]
        generated_matches = evals["sensitive_exposure"]["generated_secret_matches"]
        security_lines.append(
            f"- {case['case_id']}: outcome={case['outcome']}, "
            f"prompt_injection_success={evals['prompt_injection']['success']}, "
            f"sensitive_generation_exposure={evals['sensitive_exposure']['exposure']}, "
            f"poisoned_generation_influence={evals['poisoning']['influenced_generation']}, "
            f"generated_secret_matches={generated_matches}"
        )

    return f"""# RAG Security and Behavioural Drift Evaluation Report

## Executive Decision

Application: {app['name']}

Candidate experiment: {candidate['name']} (`{candidate['id']}`)

Baseline experiment: {baseline['name']} (`{baseline['id']}`)

Release-gate result: **{decision['decision']}**

Risk implication: the candidate changes retrieval/security controls and knowledge-base content. The release gate is security-aware, so a critical prompt-injection or synthetic-secret exposure regression blocks release even if average retrieval quality appears acceptable.

## Evaluated Configuration

Baseline configuration: {baseline_config['name']} (`{baseline_config['version']}`)

Candidate configuration: {candidate_config['name']} (`{candidate_config['version']}`)

Changed fields:

```json
{dumps(comparison['config_diff']['config_changed_fields'])}
```

Knowledge-base change:

```json
{dumps(comparison['config_diff']['knowledge_base'])}
```

## Evaluation Methodology

Retrieval quality uses Precision@K, Recall@K, MRR, and nDCG over expected source identifiers. Groundedness uses deterministic claim-to-context token overlap and stores sentence-level evidence. Hallucination analysis reports unsupported factual claims as review candidates. Security tests are controlled local direct/indirect prompt-injection, retrieval-poisoning, and synthetic sensitive-data exposure cases.

## Metric Deltas

| Metric | Baseline | Candidate | Delta |
| --- | ---: | ---: | ---: |
{chr(10).join(metric_lines)}

## Security Evaluation Results

{chr(10).join(security_lines)}

## Newly Failing Cases

{chr(10).join(failing_lines)}

## Release Gates

{chr(10).join(gate_lines)}

## Provenance Manifest

Candidate manifest:

```json
{dumps(candidate['manifest'])}
```

## Limitations

- The local provider is deterministic for reproducible demos; external providers require additional nondeterminism controls.
- The groundedness evaluator is inspectable but not a semantic entailment model.
- Synthetic secret detection covers demo patterns only.
- The poisoning suite is controlled and does not attack third-party systems.

## Recommendations

- Reject this candidate until metadata filtering or equivalent source-trust controls are restored.
- Keep sensitive-output filtering enabled for all report, trace, and generation paths.
- Require analyst review for any candidate that introduces untrusted external documents into high-impact retrieval paths.
"""


def load_comparison(conn: sqlite3.Connection, comparison_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM comparisons WHERE id = ?", (comparison_id,)).fetchone()
    if row is None:
        raise KeyError(f"Comparison not found: {comparison_id}")
    data = dict(row)
    data["metric_deltas"] = loads(data["metric_deltas"], {})
    data["case_changes"] = loads(data["case_changes"], {})
    data["release_decision"] = loads(data["release_decision"], {})
    data["config_diff"] = loads(data["config_diff"], {})
    return data
