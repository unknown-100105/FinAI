"""Unit tests for the isolated, dependency-free provenance claim matcher."""
import unittest

from research.knowledge_substrate.claim_check import check_claims


def evidence(text, identity="ev_fixture"):
    return {
        "evidence_id": identity,
        "source_title": "Fixture evidence",
        "source_uri": "https://example.org/fixture",
        "excerpt": text,
    }


def verdict(claim, *records):
    return check_claims([claim], list(records))["claims"][0]


class ClaimCheckTests(unittest.TestCase):
    def test_numeric_match_with_equivalent_percent_format(self):
        item = verdict("Annual interest rate is 8.5%.", evidence("Annual interest rate is 8.5 percent."))
        self.assertEqual(item["verdict"], "SUPPORTED")

    def test_numeric_value_mismatch(self):
        item = verdict("Annual interest rate is 9.5%.", evidence("Annual interest rate is 8.5 percent."))
        self.assertEqual(item["verdict"], "CONTRADICTED")

    def test_missing_unit_is_ambiguous(self):
        item = verdict("Annual interest rate is 8.5%.", evidence("Annual interest rate is 8.5."))
        self.assertEqual(item["verdict"], "INSUFFICIENT")

    def test_explicit_currency_conflict(self):
        item = verdict("Account value is 10000 INR.", evidence("Account value is 10000 USD."))
        self.assertEqual(item["verdict"], "CONTRADICTED")

    def test_simple_plural_and_verb_normalization(self):
        item = verdict(
            "Emergency funds protect against unexpected expenses.",
            evidence("An emergency fund protects against unexpected expenses."),
        )
        self.assertEqual(item["verdict"], "SUPPORTED")

    def test_simple_negation_mismatch(self):
        item = verdict("No debt is present in the account.", evidence("Debt is present in the account."))
        self.assertEqual(item["verdict"], "CONTRADICTED")

    def test_same_source_internally_conflicting_sentences(self):
        item = verdict(
            "Interest rate is 8.5%.",
            evidence("Interest rate is 9.5%. Another product has interest rate 8.5%."),
        )
        self.assertEqual(item["verdict"], "CONFLICTING")
        self.assertEqual(len(item["supporting_evidence"][0]["supporting_excerpts"]), 1)
        self.assertEqual(len(item["contradicting_evidence"][0]["contradicting_excerpts"]), 1)

    def test_conflicting_sources_are_not_collapsed(self):
        item = verdict(
            "Interest rate is 8.5%.",
            evidence("Interest rate is 8.5%.", "ev_a"),
            evidence("Interest rate is 9.5%.", "ev_b"),
        )
        self.assertEqual(item["verdict"], "CONFLICTING")
        self.assertEqual(len(item["supporting_evidence"]), 1)
        self.assertEqual(len(item["contradicting_evidence"]), 1)

    def test_unrelated_sentence_cannot_supply_numeric_match(self):
        item = verdict(
            "Interest rate is 8.5%.",
            evidence("Interest rate is 9.5%. The loan amount is 8.5%."),
        )
        self.assertEqual(item["verdict"], "CONTRADICTED")

    def test_no_evidence_match_is_insufficient(self):
        item = verdict("The lender offers flexible investment choices.", evidence("Emergency funds protect against unexpected expenses."))
        self.assertEqual(item["verdict"], "INSUFFICIENT")


if __name__ == "__main__":
    unittest.main()
