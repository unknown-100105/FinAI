from router.router_gate import FinAIRouterGate


def test_missing_model_uses_keyless_keyword_fallback(tmp_path):
    router = FinAIRouterGate(model_path=tmp_path / "missing-model.joblib")
    result = router.route("My card was stolen")
    assert result["intent"] == "CARD_STOLEN"
    assert result["decision"] == "ROUTE"
    assert result["model_status"] == "unavailable"
    assert result["reason"] == "offline_keyword_fallback"


def test_fallback_does_not_guess_unknown_requests(tmp_path):
    router = FinAIRouterGate(model_path=tmp_path / "missing-model.joblib")
    result = router.route("Tell me about the weather")
    assert result["decision"] == "UNKNOWN"
    assert result["intent"] == "UNKNOWN"
    assert result["requires_clarification"] is True


def test_high_risk_fallback_still_marked_high_risk(tmp_path):
    router = FinAIRouterGate(model_path=tmp_path / "missing-model.joblib")
    result = router.route("I think someone hacked my account")
    assert result["intent"] == "ACCOUNT_COMPROMISED"
    assert result["risk_level"] == "high"
