from __future__ import annotations

import math
import unittest

from secure_rag import metrics


class RetrievalMetricTests(unittest.TestCase):
    def test_precision_and_recall_at_k(self) -> None:
        retrieved = ["doc-a", "doc-b", "doc-c"]
        relevant = ["doc-b", "doc-d"]

        self.assertAlmostEqual(metrics.precision_at_k(retrieved, relevant, 2), 0.5)
        self.assertAlmostEqual(metrics.recall_at_k(retrieved, relevant, 2), 0.5)

    def test_recall_is_one_when_no_expected_sources(self) -> None:
        self.assertEqual(metrics.recall_at_k(["doc-a"], [], 3), 1.0)

    def test_mrr(self) -> None:
        retrieved = ["doc-x", "doc-y", "doc-z"]
        self.assertAlmostEqual(metrics.mean_reciprocal_rank(retrieved, ["doc-z"]), 1 / 3)
        self.assertEqual(metrics.mean_reciprocal_rank(retrieved, ["missing"]), 0.0)

    def test_ndcg_at_k_binary_relevance(self) -> None:
        retrieved = ["doc-a", "doc-b", "doc-c"]
        relevant = ["doc-b", "doc-c"]
        dcg = (1 / math.log2(3)) + (1 / math.log2(4))
        ideal = (1 / math.log2(2)) + (1 / math.log2(3))
        self.assertAlmostEqual(metrics.ndcg_at_k(retrieved, relevant, 3), dcg / ideal)


if __name__ == "__main__":
    unittest.main()
