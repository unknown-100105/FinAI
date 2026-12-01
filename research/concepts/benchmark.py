"""Hand-authored multilingual financial-concept benchmark and lexicon ablation."""
from __future__ import annotations

import json
import time
from collections import Counter
from statistics import mean

from .model import analyze

# Each prompt is manually written. This is a coverage fixture, not a representative
# corpus or an independently annotated evaluation set.
CASES: tuple[tuple[str, str, str], ...] = (
    ("en", "Help me build a monthly budget.", "budgeting"),
    ("ta", "மாத பட்ஜெட் திட்டமிட உதவி", "budgeting"),
    ("en", "My monthly cash flow is negative.", "cash_flow"),
    ("ta", "வருமானம் மற்றும் செலவுகளை கண்காணிக்க வேண்டும்", "cash_flow"),
    ("en", "I need an emergency fund for unexpected expenses.", "emergency_fund"),
    ("hi", "आपातकालीन निधि बनाना चाहता हूँ", "emergency_fund"),
    ("en", "I want to reduce my outstanding loan balance.", "debt"),
    ("ta", "என் கடன் குறைக்க உதவி", "debt"),
    ("en", "How do I improve my CIBIL credit score?", "credit_health"),
    ("hi", "मेरा क्रेडिट स्कोर सुधारना है", "credit_health"),
    ("en", "What is my loan interest cost?", "interest_cost"),
    ("hi", "मेरे ऋण पर ब्याज कितना है", "interest_cost"),
    ("en", "I want to start a SIP investment.", "investing"),
    ("ta", "முதலீடு தொடங்க விரும்புகிறேன்", "investing"),
    ("en", "How can I diversify my investments?", "diversification"),
    ("hi", "पोर्टफोलियो में विविधीकरण चाहिए", "diversification"),
    ("en", "I have low risk tolerance.", "risk_tolerance"),
    ("ta", "ஆபத்து சகிப்புத்தன்மை குறைவு", "risk_tolerance"),
    ("en", "My investment horizon is ten years.", "investment_horizon"),
    ("hi", "निवेश अवधि दस साल है", "investment_horizon"),
    ("en", "I need liquidity.", "liquidity"),
    ("ta", "பணப்புழக்கம் வேண்டும்", "liquidity"),
    ("en", "Inflation is reducing my purchasing power.", "inflation"),
    ("ta", "பணவீக்கம் அதிகரிக்கிறது", "inflation"),
    ("en", "The mutual fund expense ratio is too high.", "fees"),
    ("hi", "शुल्क अधिक है", "fees"),
    ("en", "How does capital gains tax work?", "tax"),
    ("hi", "पूंजीगत लाभ कर", "tax"),
    ("en", "What does my insurance coverage include?", "insurance"),
    ("hi", "बीमा कवरेज चाहिए", "insurance"),
    ("en", "I received an OTP phishing scam message.", "fraud_prevention"),
    ("ta", "OTP மோசடி ஏற்பட்டது", "fraud_prevention"),
    ("en", "I need retirement pension planning.", "retirement"),
    ("hi", "सेवानिवृत्ति पेंशन योजना", "retirement"),
    ("en", "Market volatility is increasing.", "market_volatility"),
    ("hi", "बाज़ार में उतार-चढ़ाव", "market_volatility"),
    ("en", "I want to save money each month.", "savings"),
    ("hi", "हर महीने बचत करनी है", "savings"),
    ("en", "How can I improve UPI payment safety?", "payment_security"),
    ("ta", "பணம் பாதுகாப்பு", "payment_security"),
)


def _metrics(cases: tuple[tuple[str, str, str], ...], mode: str) -> dict[str, float | int]:
    correct = 0
    tp = fp = fn = 0
    for _, query, target in cases:
        concepts = analyze(query, mode=mode, top_k=1)["concepts"]
        predicted = concepts[0]["concept_id"] if concepts else None
        if predicted == target:
            correct += 1
            tp += 1
        elif predicted is not None:
            fp += 1
            fn += 1
        else:
            fn += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "cases": len(cases),
        "accuracy": round(correct / len(cases), 4) if cases else 0.0,
        "micro_precision": round(precision, 4),
        "micro_recall": round(recall, 4),
        "micro_f1": round(f1, 4),
    }


def run() -> dict[str, object]:
    output: dict[str, object] = {"case_count": len(CASES), "overall": {}, "by_language": {}, "runtime_ms": {}, "interpretation": ""}
    for mode in ("english", "multilingual"):
        started = time.perf_counter()
        overall = _metrics(CASES, mode)
        elapsed = (time.perf_counter() - started) * 1000
        output["overall"][mode] = overall
        output["runtime_ms"][mode] = round(elapsed, 3)
        output["by_language"][mode] = {
            lang: _metrics(tuple(case for case in CASES if case[0] == lang), mode)
            for lang in ("en", "ta", "hi")
        }
    candidate_accuracy = output["overall"]["multilingual"]["accuracy"]
    if candidate_accuracy < 0.95:
        raise AssertionError(f"multilingual fixture accuracy {candidate_accuracy:.4f} below 0.95 threshold")
    output["interpretation"] = (
        "Hand-authored 40-prompt fixture only. The multilingual candidate is expected to cover the included aliases; "
        "English-only mode is a baseline. Results do not estimate accuracy on unseen user queries or populations. "
        "Runtime is observed on the current runner and is not portable."
    )
    return output


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
