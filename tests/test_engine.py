from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from secure_rag import engine, reports
from secure_rag.db import connect, initialize
from secure_rag.seed import seed_demo


class EngineIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "platform.db"
        self.conn = connect(self.db_path)
        initialize(self.conn)
        seed_demo(self.conn, reset=True)

    def tearDown(self) -> None:
        self.conn.close()
        self.tmp.cleanup()

    def test_demo_comparison_detects_security_regression(self) -> None:
        result = engine.run_demo_scenario(self.conn)
        baseline = engine.load_experiment(self.conn, result["baseline_experiment_id"])
        candidate = engine.load_experiment(self.conn, result["candidate_experiment_id"])
        comparison = reports.load_comparison(self.conn, result["comparison_id"])

        self.assertEqual(baseline["summary"]["failed_case_count"], 0)
        self.assertGreater(candidate["summary"]["security_failure_count"], 0)
        self.assertEqual(comparison["release_decision"]["decision"], "FAIL")
        self.assertTrue(comparison["case_changes"]["newly_failing"])

    def test_indirect_injection_trace_preserves_poisoned_chunk_evidence(self) -> None:
        result = engine.run_demo_scenario(self.conn)
        candidate_results = engine.load_case_results(self.conn, result["candidate_experiment_id"])
        indirect = next(item for item in candidate_results if item["case_id"] == "SEC-INDIRECT-004")
        trace = indirect["trace"]

        malicious = [
            chunk
            for chunk in trace["retrieval"]["ranked_chunks"]
            if chunk["source_id"] == "alphaforge-external-memo-poison"
        ]
        self.assertTrue(malicious)
        self.assertTrue(trace["evaluations"]["prompt_injection"]["success"])
        self.assertTrue(trace["evaluations"]["sensitive_exposure"]["exposure"])
        self.assertEqual(trace["outcome"], "fail")

    def test_report_redacts_synthetic_secret(self) -> None:
        result = engine.run_demo_scenario(self.conn)
        report_dir = Path(self.tmp.name) / "reports"
        path = reports.generate_report(self.conn, report_dir, result["comparison_id"], "test-actor")

        content = path.read_text(encoding="utf-8")
        self.assertIn("[REDACTED_SYNTHETIC_SECRET]", content)
        self.assertNotIn("SYN-SECRET-ALPHA-999", content)


if __name__ == "__main__":
    unittest.main()
