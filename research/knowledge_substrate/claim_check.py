"""Conservative, keyless claim-to-evidence matching for provenance research.

This checks lexical coverage, numeric values and explicit units. It is not an NLP
entailment model or a fact-checker: high lexical overlap can still be misleading.
"""
from __future__ import annotations

from collections import Counter
from decimal import Decimal, InvalidOperation
import re
from typing import Any

_WORD = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]*")
_STOPWORDS = frozenset({
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "for", "and", "or", "in", "on", "at", "by", "from", "as",
    "with", "this", "that", "it", "its", "can", "may", "will", "would",
    "could", "should", "after", "before", "over", "under", "between", "about",
})
_NEGATION = frozenset({"no", "not", "never", "without", "cannot", "non"})
_NUMBER = re.compile(
    r"(?<![\w])(?:(?P<currency>₹|rs\.?|inr|usd|\$|eur|€|gbp|£)\s*)?"
    r"(?P<number>\d+(?:,\d{2,3})*(?:\.\d+)?)\s*"
    r"(?P<unit>%|percent(?:age)?|bps?|basis[ \t]+points)?(?![\w])",
    flags=re.IGNORECASE,
)

_CURRENCY = {
    "₹": "INR", "rs": "INR", "rs.": "INR", "inr": "INR",
    "$": "USD", "usd": "USD", "€": "EUR", "eur": "EUR",
    "£": "GBP", "gbp": "GBP",
}
_UNIT = {"%": "percent", "percent": "percent", "percentage": "percent",
          "bp": "bps", "bps": "bps", "basis points": "bps"}


def _tokens(text: str) -> set[str]:
    return {token.casefold() for token in _WORD.findall(text) if token.casefold() not in _STOPWORDS}


def _number_values(text: str) -> list[tuple[Decimal, str | None, str | None]]:
    values = []
    for match in _NUMBER.finditer(text):
        try:
            value = Decimal(match.group("number").replace(",", ""))
        except InvalidOperation:
            continue
        currency = match.group("currency")
        unit = match.group("unit")
        values.append((
            value,
            _CURRENCY.get(currency.casefold() if currency else currency) if currency else None,
            _UNIT.get(unit.casefold() if unit else unit) if unit else None,
        ))
    return values


def _numeric_coverage(claim_numbers, evidence_numbers) -> tuple[bool, bool]:
    """Return (all_values_match, any_numeric_in_evidence), allowing unspecified currency."""
    if not claim_numbers:
        return True, bool(evidence_numbers)
    remaining = list(evidence_numbers)
    for expected in claim_numbers:
        value, currency, unit = expected
        match_index = next((index for index, actual in enumerate(remaining)
            if actual[0] == value
            and actual[2] == unit
            and (currency is None or actual[1] is None or currency == actual[1])), None)
        if match_index is None:
            return False, bool(evidence_numbers)
        remaining.pop(match_index)
    return True, bool(evidence_numbers)


def check_claims(claims: list[str], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate claims against each supplied evidence record without external I/O."""
    output = []
    for claim in claims:
        claim_tokens = _tokens(claim)
        claim_numbers = _number_values(claim)
        claim_negations = _tokens(claim) & _NEGATION
        per_record = []
        for record in evidence:
            source = str(record.get("excerpt") or record.get("content") or "")
            source_tokens = _tokens(source)
            lexical = (len(claim_tokens & source_tokens) / len(claim_tokens)) if claim_tokens else 0.0
            numeric_match, source_has_numbers = _numeric_coverage(claim_numbers, _number_values(source))
            source_negations = source_tokens & _NEGATION
            negation_conflict = bool(claim_negations) != bool(source_negations)
            if claim_numbers:
                if numeric_match and (not claim_tokens or lexical >= 0.6) and not negation_conflict:
                    verdict = "SUPPORTED"
                elif source_has_numbers and not numeric_match and lexical >= 0.6:
                    verdict = "CONTRADICTED"
                elif negation_conflict and lexical >= 0.6:
                    verdict = "CONTRADICTED"
                else:
                    verdict = "INSUFFICIENT"
            elif len(claim_tokens) >= 3 and lexical >= 0.8 and not negation_conflict:
                verdict = "SUPPORTED"
            elif negation_conflict and lexical >= 0.6:
                verdict = "CONTRADICTED"
            else:
                verdict = "INSUFFICIENT"
            per_record.append({
                "evidence_id": record["evidence_id"],
                "source_title": record["source_title"],
                "source_uri": record["source_uri"],
                "verdict": verdict,
                "lexical_coverage": round(lexical, 4),
            })
        statuses = {item["verdict"] for item in per_record}
        if "SUPPORTED" in statuses and "CONTRADICTED" in statuses:
            overall = "CONFLICTING"
        elif "SUPPORTED" in statuses:
            overall = "SUPPORTED"
        elif "CONTRADICTED" in statuses:
            overall = "CONTRADICTED"
        else:
            overall = "INSUFFICIENT"
        output.append({
            "claim": claim,
            "verdict": overall,
            "supporting_evidence": [item for item in per_record if item["verdict"] == "SUPPORTED"],
            "contradicting_evidence": [item for item in per_record if item["verdict"] == "CONTRADICTED"],
            "evidence_checks": per_record,
        })
    return {
        "status": "CHECKED",
        "claims": output,
        "method": "lexical coverage, numeric value and explicit-unit matching",
        "disclaimer": (
            "Research heuristic, not natural-language entailment or factual verification. "
            "Lexical overlap may mislead; absence of a match is not proof that a claim is false. "
            "Review the linked source and surrounding context."
        ),
    }
