"""Conservative, keyless claim-to-evidence matching for provenance research.

This checks lexical coverage, numeric values and explicit units. It is not an NLP
entailment model or a fact-checker: high lexical overlap can still be misleading.
"""
from __future__ import annotations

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
    r"(?P<unit>%|percent(?:age)?|bps?|basis[ \t]+points)?"
    r"(?:[ \t]*(?P<currency_suffix>inr|usd|eur|gbp|₹|\$|€|£))?(?![\w])",
    flags=re.IGNORECASE,
)

_CURRENCY = {
    "₹": "INR", "rs": "INR", "rs.": "INR", "inr": "INR",
    "$": "USD", "usd": "USD", "€": "EUR", "eur": "EUR",
    "£": "GBP", "gbp": "GBP",
}
_UNIT = {"%": "percent", "percent": "percent", "percentage": "percent",
          "bp": "bps", "bps": "bps", "basis points": "bps"}


def _normalise_token(token: str) -> str:
    token = token.casefold()
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 5 and token.endswith("sses"):
        return token[:-2]
    if len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def _tokens(text: str) -> set[str]:
    return {
        _normalise_token(token)
        for token in _WORD.findall(text)
        if token.casefold() not in _STOPWORDS
    }


def _number_values(text: str) -> list[tuple[Decimal, str | None, str | None]]:
    values = []
    for match in _NUMBER.finditer(text):
        try:
            value = Decimal(match.group("number").replace(",", ""))
        except InvalidOperation:
            continue
        currency = match.group("currency") or match.group("currency_suffix")
        unit = match.group("unit")
        values.append((
            value,
            _CURRENCY.get(currency.casefold() if currency else currency) if currency else None,
            _UNIT.get(unit.casefold() if unit else unit) if unit else None,
        ))
    return values


def _numeric_coverage(claim_numbers, evidence_numbers) -> tuple[str, bool]:
    """Return MATCH, AMBIGUOUS or MISMATCH plus whether source has numeric values."""
    if not claim_numbers:
        return "MATCH", bool(evidence_numbers)
    remaining = list(evidence_numbers)
    ambiguous = False
    for expected in claim_numbers:
        value, currency, unit = expected
        same_value = [index for index, actual in enumerate(remaining) if actual[0] == value]
        exact_index = next((index for index in same_value
            if remaining[index][1] == currency and remaining[index][2] == unit), None)
        if exact_index is not None:
            remaining.pop(exact_index)
            continue
        uncertain_index = next((index for index in same_value
            if (remaining[index][1] == currency or currency is None or remaining[index][1] is None)
            and (remaining[index][2] == unit or unit is None or remaining[index][2] is None)), None)
        if uncertain_index is not None:
            ambiguous = True
            remaining.pop(uncertain_index)
            continue
        return "MISMATCH", bool(evidence_numbers)
    return ("AMBIGUOUS" if ambiguous else "MATCH"), bool(evidence_numbers)


def _sentences(text: str) -> list[str]:
    pieces = re.split(r"(?<=[.!?])\\s+|[\\r\\n]+", text)
    return [piece.strip() for piece in pieces if piece.strip()] or [text]


def _check_sentence(claim_tokens, claim_numbers, claim_negations, sentence):
    source_tokens = _tokens(sentence)
    lexical = (len(claim_tokens & source_tokens) / len(claim_tokens)) if claim_tokens else 0.0
    numeric_status, source_has_numbers = _numeric_coverage(claim_numbers, _number_values(sentence))
    negation_conflict = bool(claim_negations) != bool(source_tokens & _NEGATION)
    if claim_numbers:
        if numeric_status == "MATCH" and (not claim_tokens or lexical >= 0.6) and not negation_conflict:
            verdict = "SUPPORTED"
        elif numeric_status == "MISMATCH" and source_has_numbers and lexical >= 0.6:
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
    return verdict, lexical


def check_claims(claims: list[str], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate claims against sentence-scoped evidence; no network or model calls."""
    output = []
    for claim in claims:
        claim_tokens = _tokens(claim)
        claim_numbers = _number_values(claim)
        claim_negations = claim_tokens & _NEGATION
        per_record = []
        for record in evidence:
            source = str(record.get("excerpt") or record.get("content") or "")
            checks = [
                (sentence, *_check_sentence(claim_tokens, claim_numbers, claim_negations, sentence))
                for sentence in _sentences(source)
            ]
            supported = [sentence for sentence, verdict, _ in checks if verdict == "SUPPORTED"]
            contradicted = [sentence for sentence, verdict, _ in checks if verdict == "CONTRADICTED"]
            if supported and contradicted:
                verdict = "CONFLICTING"
            elif supported:
                verdict = "SUPPORTED"
            elif contradicted:
                verdict = "CONTRADICTED"
            else:
                verdict = "INSUFFICIENT"
            per_record.append({
                "evidence_id": record["evidence_id"],
                "source_title": record["source_title"],
                "source_uri": record["source_uri"],
                "verdict": verdict,
                "lexical_coverage": round(max((score for _, _, score in checks), default=0.0), 4),
                "supporting_excerpts": supported[:3],
                "contradicting_excerpts": contradicted[:3],
            })
        statuses = {item["verdict"] for item in per_record}
        has_support = bool(statuses & {"SUPPORTED", "CONFLICTING"})
        has_contradiction = bool(statuses & {"CONTRADICTED", "CONFLICTING"})
        if has_support and has_contradiction:
            overall = "CONFLICTING"
        elif has_support:
            overall = "SUPPORTED"
        elif has_contradiction:
            overall = "CONTRADICTED"
        else:
            overall = "INSUFFICIENT"
        output.append({
            "claim": claim,
            "verdict": overall,
            "supporting_evidence": [item for item in per_record if item["verdict"] in {"SUPPORTED", "CONFLICTING"}],
            "contradicting_evidence": [item for item in per_record if item["verdict"] in {"CONTRADICTED", "CONFLICTING"}],
            "evidence_checks": per_record,
        })
    return {
        "status": "CHECKED",
        "claims": output,
        "method": "sentence-scoped lexical coverage, numeric value/unit matching and simple negation",
        "disclaimer": (
            "Research heuristic, not natural-language entailment or factual verification. "
            "Lexical overlap may mislead; absence of a match is not proof that a claim is false. "
            "Review the linked source and surrounding context."
        ),
    }
