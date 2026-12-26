"""Determinism and contract tests for the graph-propagation ablation."""
import unittest

from research.portfolio_risk.propagation_benchmark import run


class PropagationBenchmarkTests(unittest.TestCase):
    def test_seeded_results_are_reproducible(self):
        first = run(cases=8, seed=7)
        second = run(cases=8, seed=7)
        # Runtime varies across calls; all seeded scenario metrics should match.
        self.assertEqual({k: v for k, v in first.items() if k != "mean_runtime_ms"},
                       {k: v for k, v in second.items() if k != "mean_runtime_ms"})

    def test_benchmark_reports_all_required_metrics(self):
        report = run(cases=12, seed=20261201)
        self.assertEqual(report["cases"], 12)
        self.assertGreaterEqual(report["mean_node_count"], 5)
        self.assertLessEqual(report["mean_node_count"], 20)
        self.assertGreaterEqual(report["mean_edge_count"], report["mean_node_count"] - 1)
        for field in (
            "mean_direct_loss_percent",
            "mean_propagated_loss_percent",
            "mean_incremental_loss_percent",
            "max_incremental_loss_percent",
            "mean_runtime_ms",
        ):
            self.assertIsInstance(report[field], float)
        self.assertIn("does not validate", report["interpretation"])

    def test_nonpositive_case_count_rejected(self):
        for cases in (0, -1):
            with self.assertRaisesRegex(ValueError, "cases must be positive"):
                run(cases=cases)


if __name__ == "__main__":
    unittest.main()
