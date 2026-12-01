"""Interpretable financial concept bottleneck candidate (rule/lexicon-based).

This is NOT Next-Concept Modeling (NCM). It is a transparent concept extractor with
hand-authored multilingual aliases and rule-based compositional signals. Scores are
heuristic match scores, not calibrated probabilities.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata
from typing import Any


MAX_TEXT_LENGTH = 4000
MAX_TOP_K = 20


class ConceptAnalysisError(ValueError):
    """Invalid input for the concept analysis candidate."""


@dataclass(frozen=True)
class Concept:
    concept_id: str
    label: str
    category: str
    aliases: tuple[tuple[str, str], ...]


def _aliases(en: tuple[str, ...] = (), ta: tuple[str, ...] = (), hi: tuple[str, ...] = ()) -> tuple[tuple[str, str], ...]:
    return tuple((lang, phrase) for lang, phrases in (("en", en), ("ta", ta), ("hi", hi)) for phrase in phrases)


CONCEPTS: tuple[Concept, ...] = (
    Concept("budgeting", "Budgeting", "planning", _aliases(("budget", "monthly budget", "budget planner"), ("பட்ஜெட்", "மாத செலவுத் திட்டம்"), ("बजट", "मासिक बजट"))),
    Concept("cash_flow", "Cash flow", "planning", _aliases(("cash flow", "cashflow", "income and expenses", "income minus expenses", "monthly surplus", "monthly deficit"), ("வரவு செலவு", "வருமானம்", "செலவுகள்", "பண ஓட்டம்"), ("नकदी प्रवाह", "आय और खर्च", "आमदनी खर्च"))),
    Concept("emergency_fund", "Emergency fund", "resilience", _aliases(("emergency fund", "emergency savings", "rainy day fund", "contingency reserve"), ("அவசர நிதி", "அவசர சேமிப்பு"), ("आपातकालीन निधि", "आपात बचत"))),
    Concept("debt", "Debt", "liability", _aliases(("debt", "loan balance", "outstanding loan", "borrowings", "repay my loan"), ("கடன்", "கடனை"), ("कर्ज", "ऋण", "उधार"))),
    Concept("credit_health", "Credit health", "credit", _aliases(("credit score", "cibil", "credit report", "credit history"), ("கிரெடிட் ஸ்கோர்", "கடன் மதிப்பெண்"), ("क्रेडिट स्कोर", "क्रेडिट रिपोर्ट"))),
    Concept("interest_cost", "Interest cost", "liability", _aliases(("interest rate", "interest cost", "interest paid", "compound interest", "loan interest"), ("வட்டி",), ("ब्याज",))),
    Concept("investing", "Investing", "investment", _aliases(("investing", "investment", "mutual fund", "stocks", "equity", "bond", "sip", "etf", "fixed deposit", "fd"), ("முதலீடு", "முதலீடுகள்"), ("निवेश", "म्यूचुअल फंड", "शेयर", "बॉन्ड"))),
    Concept("diversification", "Diversification", "investment", _aliases(("diversification", "diversify", "asset allocation", "spread investments", "spread my portfolio"), ("பல்வகைப்படுத்தல்", "சொத்து ஒதுக்கீடு"), ("विविधीकरण", "परिसंपत्ति आवंटन"))),
    Concept("risk_tolerance", "Risk tolerance", "risk", _aliases(("risk tolerance", "risk appetite", "conservative investor", "aggressive investor", "moderate risk"), ("ஆபத்து சகிப்புத்தன்மை", "இடர் விருப்பம்"), ("जोखिम सहनशीलता", "जोखिम क्षमता"))),
    Concept("investment_horizon", "Investment horizon", "investment", _aliases(("investment horizon", "time horizon", "long term", "short term", "ten years", "10 years", "five years", "5 years"), ("முதலீட்டு காலம்", "முதலீட்டு காலவரை"), ("निवेश अवधि", "निवेश समयावधि"))),
    Concept("liquidity", "Liquidity", "resilience", _aliases(("liquidity", "liquid asset", "withdraw quickly", "cashable"), ("பணப்புழக்கம்", "உடனடி பணம்"), ("तरलता", "नकदी उपलब्धता"))),
    Concept("inflation", "Inflation", "macro", _aliases(("inflation", "price rise", "purchasing power", "cost of living increase"), ("பணவீக்கம்", "வாங்கும் திறன்"), ("मुद्रास्फीति", "महंगाई", "क्रय शक्ति"))),
    Concept("fees", "Fees and charges", "cost", _aliases(("expense ratio", "fees", "charges", "brokerage", "transaction cost"), ("கட்டணம்", "செலவுக் கட்டணம்"), ("शुल्क", "फीस", "व्यय अनुपात"))),
    Concept("tax", "Tax", "compliance", _aliases(("capital gains tax", "income tax", "taxation", "tds", "tax"), ("வரி", "மூல வரி"), ("कर", "आयकर", "पूंजीगत लाभ"))),
    Concept("insurance", "Insurance", "protection", _aliases(("insurance", "coverage", "premium", "policy exclusions"), ("காப்பீடு", "காப்பீட்டு பாதுகாப்பு"), ("बीमा", "बीमा कवरेज", "प्रीमियम"))),
    Concept("fraud_prevention", "Fraud prevention", "security", _aliases(("phishing", "scam", "fraud", "otp", "fake app", "upi fraud"), ("மோசடி", "ஏமாற்று", "போலி செயலி"), ("धोखाधड़ी", "ठगी", "फ़िशिंग"))),
    Concept("retirement", "Retirement", "planning", _aliases(("retirement", "pension", "nps", "provident fund"), ("ஓய்வு", "ஓய்வூதியம்"), ("सेवानिवृत्ति", "पेंशन"))),
    Concept("market_volatility", "Market volatility", "risk", _aliases(("market volatility", "volatility", "price swings", "market swings"), ("சந்தை ஏற்ற இறக்கம்", "விலை மாற்றம்"), ("बाज़ार में उतार-चढ़ाव", "अस्थिरता"))),
    Concept("savings", "Savings", "planning", _aliases(("savings", "saving", "save money", "monthly savings"), ("சேமிப்பு", "சேமிக்க"), ("बचत", "पैसे बचाना"))),
    Concept("payment_security", "Payment security", "security", _aliases(("upi security", "payment security", "secure payment", "payment safety", "digital payment security"), ("பணம் பாதுகாப்பு", "பணம் செலுத்தும் பாதுகாப்பு"), ("भुगतान सुरक्षा", "सुरक्षित भुगतान"))),
)

_BY_ID = {concept.concept_id: concept for concept in CONCEPTS}


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _alias_occurrences(text: str, alias: str) -> list[tuple[int, int]]:
    """Find alias spans; native-script aliases use substring matching."""
    if any(ord(char) > 127 for char in alias):
        spans = []
        cursor = 0
        while True:
            start = text.find(alias, cursor)
            if start < 0:
                return spans
            end = start + len(alias)
            spans.append((start, end))
            cursor = end
    pattern = rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"
    return [match.span() for match in re.finditer(pattern, text)]


def _is_negated(text: str, start: int, end: int, language: str) -> bool:
    """Conservative local-scope negation heuristic for English/Tamil/Hindi."""
    prefix = text[max(0, start - 80):start]
    suffix = text[end:min(len(text), end + 80)]
    if language == "en":
        markers = r"(?:do not|does not|did not|is not|are not|was not|were not|don't|doesn't|didn't|isn't|aren't|wasn't|weren't|can't|cannot|won't|wouldn't|never|no|without)"
        return re.search(rf"\b{markers}\b(?:\s+[\w']+){{0,3}}\s*$", prefix) is not None
    if language == "ta":
        markers = r"(?:இல்லை|வேண்டாம்|முடியாது|அல்ல)"
        before = re.search(rf"{markers}(?:\s+[^\s]+){{0,3}}\s*$", prefix) is not None
        after = re.search(rf"^\s*(?:[^\s]+\s+){{0,3}}{markers}", suffix) is not None
        return before or after
    if language == "hi":
        markers = r"(?:नहीं|मत|बिना)"
        before = re.search(rf"{markers}(?:\s+[^\s]+){{0,3}}\s*$", prefix) is not None
        after = re.search(rf"^\s*(?:[^\s]+\s+){{0,3}}{markers}", suffix) is not None
        return before or after
    return False

def _rule_inferences(concept_ids: set[str]) -> list[dict[str, Any]]:
    rules = (
        ("liquid_buffer_awareness", {"emergency_fund", "liquidity"}, "Emergency reserves and liquid access are both mentioned; assess the reserve's accessibility and intended coverage.", ("emergency_fund", "liquidity")),
        ("borrowing_cost_review", {"debt", "interest_cost"}, "Debt and interest cost are both mentioned; compare repayment terms and total borrowing cost.", ("debt", "interest_cost")),
        ("risk_horizon_alignment", {"investing", "risk_tolerance", "investment_horizon"}, "Investment, risk preference, and time horizon are all mentioned; assess them together rather than in isolation.", ("investing", "risk_tolerance", "investment_horizon")),
        ("digital_payment_safety", {"fraud_prevention", "payment_security"}, "Fraud and payment safety concepts co-occur; use verified payment channels and never disclose authentication codes.", ("fraud_prevention", "payment_security")),
        ("investment_tax_awareness", {"investing", "tax"}, "Investment and tax concepts co-occur; verify current instrument-specific rules from official sources.", ("investing", "tax")),
        ("budget_savings_alignment", {"budgeting", "savings"}, "Budgeting and savings are both mentioned; compare the savings target with actual cash flow.", ("budgeting", "savings")),
    )
    output = []
    for rule_id, required, explanation, supports in rules:
        if required.issubset(concept_ids):
            output.append({"rule_id": rule_id, "supporting_concepts": list(supports), "explanation": explanation})
    return output


def analyze(text: str, *, mode: str = "multilingual", top_k: int = 8) -> dict[str, Any]:
    """Extract explicit lexical concepts and transparent rule signals.

    mode='english' uses only English aliases; mode='multilingual' uses all aliases.
    This is a deterministic research baseline; scores are not probabilities.
    """
    if not isinstance(text, str):
        raise ConceptAnalysisError("text must be a string")
    if not text.strip():
        raise ConceptAnalysisError("text must not be empty")
    if len(text) > MAX_TEXT_LENGTH:
        raise ConceptAnalysisError(f"text must not exceed {MAX_TEXT_LENGTH} characters")
    if mode not in {"english", "multilingual"}:
        raise ConceptAnalysisError("mode must be 'english' or 'multilingual'")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= MAX_TOP_K:
        raise ConceptAnalysisError(f"top_k must be an integer between 1 and {MAX_TOP_K}")

    normalized = _normalize(text)
    matches = []
    for concept in CONCEPTS:
        # Alias dictionaries often contain both a phrase and its shorter form
        # (for example, "monthly budget" and "budget"). Treat overlapping spans
        # as one evidence mention and keep the longest match so alias overlap
        # cannot inflate the heuristic score. Separate repeated mentions remain.
        candidates = []
        for lang, phrase in concept.aliases:
            if mode == "english" and lang != "en":
                continue
            normalized_phrase = _normalize(phrase)
            for start, end in _alias_occurrences(normalized, normalized_phrase):
                polarity = "negated" if _is_negated(normalized, start, end, lang) else "affirmed"
                candidates.append((start, end, {"language": lang, "phrase": phrase, "polarity": polarity}))
        selected_spans = []
        matched = []
        for start, end, term in sorted(
            candidates,
            key=lambda item: (-(item[1] - item[0]), item[0], item[2]["language"], item[2]["phrase"]),
        ):
            if any(start < prior_end and end > prior_start for prior_start, prior_end in selected_spans):
                continue
            selected_spans.append((start, end))
            matched.append(term)
        if matched:
            matched = sorted(matched, key=lambda item: (-len(item["phrase"]), item["language"], item["phrase"]))
            score = min(0.99, 0.45 + 0.08 * (len(matched) - 1) + 0.01 * min(2, len(matched[0]["phrase"]) // 16))
            polarities = {term["polarity"] for term in matched}
            concept_polarity = "mixed" if len(polarities) > 1 else next(iter(polarities))
            matches.append({
                "concept_id": concept.concept_id,
                "label": concept.label,
                "category": concept.category,
                "confidence_score": round(score, 3),
                "polarity": concept_polarity,
                "matched_terms": matched,
            })
    matches.sort(key=lambda item: (-item["confidence_score"], -len(item["matched_terms"]), -len(item["matched_terms"][0]["phrase"]), item["concept_id"]))
    selected = matches[:top_k]
    active_ids = {
        item["concept_id"] for item in selected
        if item["polarity"] != "negated"
    }
    return {
        "model": "lexicon_concept_bottleneck_candidate",
        "mode": mode,
        "concepts": selected,
        "rule_inferences": _rule_inferences(active_ids),
        "polarity_semantics": "local negation scope heuristic; mixed matches retain an active concept; not a general grammar",
        "confidence_semantics": "heuristic match score, not a probability or calibrated confidence",
        "limitations": [
            "Lexicon-based extraction cannot reliably interpret negation, sarcasm, implied concepts, or unseen vocabulary.",
            "Native-script alias coverage is limited and has not been evaluated with representative speakers.",
            "Rule inferences are deterministic co-occurrence signals, not personalized financial advice.",
            "This candidate is isolated from production chat and routing.",
        ],
    }
