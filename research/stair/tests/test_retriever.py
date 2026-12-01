"""Tests for the ToC-context lexical baseline (not paper-faithful STAIR)."""
import unittest

from research.stair import TocNode
from research.stair.retriever import retrieve_toc


def sample_toc():
    return (
        TocNode("finance", "Personal Finance", (
            TocNode("budget", "Budgeting", (
                TocNode("emergency", "Emergency Fund", content_excerpt="liquid cash reserves for unexpected expenses"),
                TocNode("cashflow", "Monthly Cash Flow", content_excerpt="monthly income expenses savings surplus"),
            )),
            TocNode("debt", "Debt Management", (
                TocNode("repayment", "Loan Repayment", content_excerpt="principal interest payment schedule"),
            )),
            TocNode("investing", "Investing", (
                TocNode("sip", "Systematic Investment Plan", content_excerpt="mutual fund monthly contributions"),
                TocNode("diversification", "Diversification", content_excerpt="asset allocation across sectors and instruments"),
                TocNode("risk", "Risk Profile", content_excerpt="risk tolerance investment horizon"),
            )),
        )),
    )


class TocRetrieverTests(unittest.TestCase):
    def test_context_mode_retrieves_leaf_from_excerpt_and_path(self):
        results = retrieve_toc(sample_toc(), "unexpected expenses liquid cash reserves", mode="context")
        self.assertEqual(results[0]["node_id"], "emergency")
        self.assertTrue(results[0]["valid_leaf_target"])
        self.assertEqual(results[0]["path"], ["Personal Finance", "Budgeting", "Emergency Fund"])

    def test_context_mode_supports_multiple_financial_topics(self):
        queries = {
            "monthly income expenses savings": "cashflow",
            "principal interest payment schedule": "repayment",
            "mutual fund monthly contributions": "sip",
            "asset allocation across sectors": "diversification",
            "risk tolerance investment horizon": "risk",
        }
        for query, target in queries.items():
            with self.subTest(query=query):
                results = retrieve_toc(sample_toc(), query, mode="context")
                self.assertTrue(results, "expected at least one scored leaf")
                self.assertEqual(results[0]["node_id"], target)

    def test_title_only_baseline_has_no_match_for_excerpt_query(self):
        self.assertEqual(retrieve_toc(sample_toc(), "unexpected expenses liquid cash reserves", mode="title"), [])

    def test_only_valid_leaf_targets_are_returned(self):
        results = retrieve_toc(sample_toc(), "personal finance budgeting")
        self.assertNotIn("finance", {item["node_id"] for item in results})
        self.assertNotIn("budget", {item["node_id"] for item in results})
        self.assertTrue(all(item["valid_leaf_target"] for item in results))

    def test_ranking_is_deterministic_and_top_k_is_applied(self):
        first = retrieve_toc(sample_toc(), "monthly income expenses savings", top_k=2)
        second = retrieve_toc(sample_toc(), "monthly income expenses savings", top_k=2)
        self.assertEqual(first, second)
        self.assertLessEqual(len(first), 2)
        self.assertEqual([item["rank"] for item in first], [1, 2])

    def test_query_and_option_validation(self):
        toc = sample_toc()
        for query in ("", "   ", "?" * 513):
            with self.subTest(query=query[:10]):
                with self.assertRaises(ValueError):
                    retrieve_toc(toc, query)
        for top_k in (0, 11, True, 1.5):
            with self.subTest(top_k=top_k):
                with self.assertRaises(ValueError):
                    retrieve_toc(toc, "finance", top_k=top_k)
        with self.assertRaises(ValueError):
            retrieve_toc(toc, "finance", mode="unknown")

    def test_empty_toc_and_punctuation_only_query_return_empty(self):
        self.assertEqual(retrieve_toc((), "finance"), [])
        self.assertEqual(retrieve_toc(sample_toc(), "???"), [])


if __name__ == "__main__":
    unittest.main()
