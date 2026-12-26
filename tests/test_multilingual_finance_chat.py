import pytest
from fastapi.testclient import TestClient

from app.main import app
from finance_engine.engine import FinanceEngine
from finai_intelligence.multilingual_finance import (
    detect_script_language,
    handle_financial_chat,
    resolve_language,
)

client = TestClient(app)

EMI_CASES = [
    ("en", "Calculate EMI for ₹10 lakh at 8.5% for 20 years"),
    ("ta", "₹10 லட்சம் கடன் EMI 8.5% வட்டி 20 ஆண்டுகள்"),
    ("te", "₹10 లక్షలు రుణం EMI 8.5% వడ్డీ 20 సంవత్సరాలు"),
    ("kn", "₹10 ಲಕ್ಷ ಸಾಲ EMI 8.5% ಬಡ್ಡಿ 20 ವರ್ಷ"),
    ("ml", "₹10 ലക്ഷം വായ്പ EMI 8.5% പലിശ 20 വർഷം"),
]

SIP_CASES = [
    ("en", "SIP monthly investment ₹5000 at 12% for 10 years"),
    ("ta", "SIP மாத முதலீடு ₹5000 12% 10 ஆண்டுகள்"),
    ("te", "SIP నెలవారీ పెట్టుబడి ₹5000 12% 10 సంవత్సరాలు"),
    ("kn", "SIP ಮಾಸಿಕ ಹೂಡಿಕೆ ₹5000 12% 10 ವರ್ಷ"),
    ("ml", "SIP പ്രതിമാസ നിക്ഷേപം ₹5000 12% 10 വർഷം"),
]


@pytest.mark.parametrize("language,prompt", EMI_CASES)
def test_deterministic_emi_is_available_in_all_five_languages(language, prompt):
    result = handle_financial_chat(prompt, language)

    expected = FinanceEngine.calculate_emi(1_000_000, 8.5, 240)
    assert result is not None
    assert result["status"] == "CALCULATED"
    assert result["intent"] == "EMI_QUERY"
    assert result["response_language"] == language
    assert result["result"]["monthly_emi"] == expected.monthly_emi
    assert result["result"]["total_payment"] == expected.total_payment
    assert result["result"]["total_interest"] == expected.total_interest
    assert result["response"]


@pytest.mark.parametrize("language,prompt", SIP_CASES)
def test_deterministic_sip_is_available_in_all_five_languages(language, prompt):
    result = handle_financial_chat(prompt, language)

    expected = FinanceEngine.calculate_sip(5000, 12, 10)
    assert result is not None
    assert result["status"] == "CALCULATED"
    assert result["intent"] == "SIP_QUERY"
    assert result["response_language"] == language
    assert result["result"]["estimated_value"] == expected.estimated_value
    assert result["result"]["total_invested"] == expected.total_invested
    assert result["result"]["estimated_profit"] == expected.estimated_profit


def test_sip_amount_is_not_confused_with_duration_or_return_order():
    result = handle_financial_chat("SIP for 10 years at 12% with 5000", "English")

    assert result is not None
    assert result["status"] == "CALCULATED"
    assert result["result"]["monthly_investment"] == 5000
    assert result["result"]["annual_return"] == 12
    assert result["result"]["years"] == 10


def test_auto_detection_recognizes_all_four_indic_scripts_and_english():
    samples = [
        ("Calculate EMI for 100000 at 8% for 10 years", "en"),
        ("கடன் EMI கணக்கிடுங்கள்", "ta"),
        ("రుణం EMI లెక్కించండి", "te"),
        ("ಸಾಲ EMI ಲೆಕ್ಕಿಸಿ", "kn"),
        ("വായ്പ EMI കണക്കാക്കുക", "ml"),
    ]
    for text, expected in samples:
        assert resolve_language(text, "Auto-detect") == expected


def test_explicit_language_selection_overrides_script_guess():
    assert resolve_language("Calculate EMI for 100000 at 8% for 10 years", "Tamil") == "ta"


def test_chat_api_returns_localized_emi_response_and_language_metadata():
    response = client.post(
        "/api/v1/chat",
        json={
            "text": "₹10 லட்சம் கடன் EMI 8.5% வட்டி 20 ஆண்டுகள்",
            "language": "Auto-detect",
            "persona": "neutral",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "CALCULATED"
    assert payload["intent"] == "EMI_QUERY"
    assert payload["response_language"] == "ta"
    assert "மாதாந்திர EMI" in payload["response"]


def test_chat_api_localizes_supported_knowledge_topics():
    response = client.post(
        "/api/v1/chat",
        json={
            "text": "பல்வகைப்படுத்தல் என்றால் என்ன?",
            "language": "Auto-detect",
            "persona": "neutral",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "OFFLINE_ANSWER"
    assert payload["response_language"] == "ta"
    assert "பல்வகைப்படுத்தல்" in payload["response"]


def test_unsupported_non_english_question_returns_honest_language_fallback():
    result = handle_financial_chat("இந்த பங்கின் விலை என்ன?", "Tamil")
    assert result is None


def test_auto_detection_supports_selected_romanized_markers():
    samples = [
        ("kadan thavanai vatti", "ta"),
        ("appu vaddi pettubadi", "te"),
        ("saala baddi hoodike", "kn"),
        ("vaaypa palisha nikshe pam", "ml"),
    ]
    for text, expected in samples:
        assert resolve_language(text, "Auto-detect") == expected


def test_chat_api_does_not_present_english_rag_excerpts_as_localized_answers():
    response = client.post(
        "/api/v1/chat",
        json={
            "text": "இந்த பங்கின் விலை என்ன?",
            "language": "Auto-detect",
            "persona": "neutral",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["response_language"] == "ta"
    assert payload["status"] == "OFFLINE_FALLBACK"
    assert "FinAI" in payload["response"]
