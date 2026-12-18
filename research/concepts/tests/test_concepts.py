import unittest

from research.concepts.model import analyze, ConceptAnalysisError
from research.concepts.benchmark import run as run_fixture_benchmark


class ConceptBottleneckTests(unittest.TestCase):
    def _ids(self, text, mode="multilingual"):
        return [item["concept_id"] for item in analyze(text, mode=mode)["concepts"]]

    def test_english_concept_detection(self):
        self.assertEqual(self._ids("I need an emergency fund." )[0], "emergency_fund")

    def test_tamil_native_script_detection(self):
        self.assertEqual(self._ids("அவசர நிதி உருவாக்க வேண்டும்")[0], "emergency_fund")

    def test_hindi_native_script_detection(self):
        self.assertEqual(self._ids("मेरा क्रेडिट स्कोर सुधारना है")[0], "credit_health")

    def test_english_only_mode_does_not_claim_native_script_coverage(self):
        self.assertEqual(self._ids("பணப்புழக்கம் வேண்டும்", mode="english"), [])
        self.assertEqual(self._ids("तरलता चाहिए", mode="english"), [])

    def test_boundary_matching_avoids_tax_inside_taxi(self):
        self.assertNotIn("tax", self._ids("I need a taxi to the station"))

    def test_top_k_is_respected(self):
        result = analyze("loan interest cost debt", top_k=1)
        self.assertEqual(len(result["concepts"]), 1)

    def test_multiple_matches_produce_higher_heuristic_score(self):
        one = analyze("interest rate")["concepts"][0]["confidence_score"]
        multiple = analyze("interest rate and interest cost")["concepts"][0]["confidence_score"]
        self.assertGreaterEqual(multiple, one)

    def test_scores_are_explicitly_not_probabilities(self):
        result = analyze("credit score")
        self.assertIn("not a probability", result["confidence_semantics"])
        score = result["concepts"][0]["confidence_score"]
        self.assertGreaterEqual(score, 0.45)
        self.assertLessEqual(score, 0.99)

    def test_debt_and_interest_compositional_signal(self):
        result = analyze("My debt has a high interest cost")
        ids = {item["concept_id"] for item in result["concepts"]}
        self.assertTrue({"debt", "interest_cost"}.issubset(ids))
        rules = {item["rule_id"] for item in result["rule_inferences"]}
        self.assertIn("borrowing_cost_review", rules)

    def test_risk_horizon_rule_requires_all_three_concepts(self):
        result = analyze("Investing with moderate risk tolerance over a long term")
        rules = {item["rule_id"] for item in result["rule_inferences"]}
        self.assertIn("risk_horizon_alignment", rules)

    def test_fraud_payment_rule_is_triggered_by_both_concepts(self):
        result = analyze("OTP phishing and UPI payment security")
        rules = {item["rule_id"] for item in result["rule_inferences"]}
        self.assertIn("digital_payment_safety", rules)

    def test_no_match_is_explicit_and_empty(self):
        result = analyze("xyz qwerty")
        self.assertEqual(result["concepts"], [])
        self.assertEqual(result["rule_inferences"], [])

    def test_rejects_empty_non_string_and_oversized_input(self):
        for value in ("", "  ", None, 123, "x" * 4001):
            with self.subTest(value=type(value).__name__):
                with self.assertRaises(ConceptAnalysisError):
                    analyze(value)

    def test_rejects_invalid_mode(self):
        with self.assertRaises(ConceptAnalysisError):
            analyze("budget", mode="automatic")

    def test_rejects_invalid_top_k(self):
        for value in (0, 21, True, 1.5, "3"):
            with self.subTest(value=value):
                with self.assertRaises(ConceptAnalysisError):
                    analyze("budget", top_k=value)

    def test_english_negation_marks_concept_and_suppresses_composition(self):
        result = analyze("I do not have debt but interest cost")
        debt = next(item for item in result["concepts"] if item["concept_id"] == "debt")
        self.assertEqual(debt["polarity"], "negated")
        rules = {item["rule_id"] for item in result["rule_inferences"]}
        self.assertNotIn("borrowing_cost_review", rules)

    def test_tamil_postposed_negation_is_detected(self):
        result = analyze("எனக்கு கடன் இல்லை")
        debt = next(item for item in result["concepts"] if item["concept_id"] == "debt")
        self.assertEqual(debt["polarity"], "negated")

    def test_hindi_postposed_negation_is_detected(self):
        result = analyze("मुझे ऋण नहीं है")
        debt = next(item for item in result["concepts"] if item["concept_id"] == "debt")
        self.assertEqual(debt["polarity"], "negated")

    def test_mixed_polarity_keeps_concept_active(self):
        result = analyze("I have debt but no debt")
        debt = next(item for item in result["concepts"] if item["concept_id"] == "debt")
        self.assertEqual(debt["polarity"], "mixed")

    def test_multilingual_fixture_benchmark_meets_coverage_guard(self):
        report = run_fixture_benchmark()
        self.assertGreaterEqual(report["overall"]["multilingual"]["accuracy"], 0.95)

    def test_overlapping_aliases_count_as_one_evidence_span(self):
        short = analyze("budget")["concepts"][0]
        long = analyze("monthly budget")["concepts"][0]
        self.assertEqual(short["concept_id"], "budgeting")
        self.assertEqual(long["concept_id"], "budgeting")
        self.assertEqual(len(long["matched_terms"]), 1)
        self.assertEqual(long["matched_terms"][0]["phrase"], "monthly budget")
        self.assertEqual(long["confidence_score"], short["confidence_score"])

    def test_repeated_non_overlapping_mentions_remain_distinct(self):
        single = analyze("monthly budget")["concepts"][0]
        repeated = analyze("monthly budget, monthly budget")["concepts"][0]
        self.assertEqual(len(single["matched_terms"]), 1)
        self.assertEqual(len(repeated["matched_terms"]), 2)
        self.assertGreater(repeated["confidence_score"], single["confidence_score"])

    def test_rule_inference_is_not_personalized_advice(self):
        result = analyze("I have a budget and savings")
        rules = {item["rule_id"] for item in result["rule_inferences"]}
        self.assertIn("budget_savings_alignment", rules)
        self.assertIn("not personalized financial advice", " ".join(result["limitations"]))


if __name__ == "__main__":
    unittest.main()
