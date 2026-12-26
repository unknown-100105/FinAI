import pytest

from finai_intelligence.amio import AMIO
from llm.provider_resilience import ProviderPool


def test_amio_routes_without_provider_to_keyless_template():
    result = AMIO().route("multilingual_explanation")
    assert result["orchestrator"] == "AMIO"
    assert result["selected_engine"] == "EVIDENCE_GROUNDED_TEMPLATE"
    assert result["provider_eligibility"]["status"] == "NO_ELIGIBLE_PROVIDER"
    assert result["remote_data_consent_required"] is False
    assert result["inference_performed"] is False


def test_amio_uses_injected_provider_pool_only_for_remote_explanation():
    pool = ProviderPool()
    pool.register("test-provider", lambda payload: {"text": "grounded", "request_id": payload["id"]})
    amio = AMIO(pool)

    route = amio.route("multilingual_explanation")
    assert route["selected_engine"] == "HOSTED_MULTILINGUAL_LLM"
    assert route["provider_eligibility"]["eligible_provider_ids"] == ["test-provider"]
    assert route["remote_data_consent_required"] is True

    result = amio.invoke(
        "multilingual_explanation",
        {"id": "req-1", "prompt": "Explain the supplied result"},
        validator=lambda response: isinstance(response.get("text"), str),
        remote_data_consent=True,
    )
    assert result["provider_id"] == "test-provider"
    assert result["result"]["text"] == "grounded"
    assert result["remote_data_consent"] == "GRANTED_FOR_THIS_INVOCATION"
    assert result["live_trading_enabled"] is False


def test_amio_denies_remote_transfer_without_explicit_per_invocation_consent():
    calls = []
    pool = ProviderPool()
    pool.register("test-provider", lambda payload: calls.append(payload) or {"text": "sent"})
    amio = AMIO(pool)
    payload = {"prompt": "private financial context"}

    with pytest.raises(PermissionError, match="remote_data_consent=True"):
        amio.invoke("multilingual_explanation", payload)

    with pytest.raises(PermissionError, match="remote_data_consent=True"):
        amio.invoke(
            "multilingual_explanation",
            payload,
            remote_data_consent=False,
        )

    # Consent must be the literal boolean True; truthy values are not consent.
    with pytest.raises(PermissionError, match="remote_data_consent=True"):
        amio.invoke(
            "multilingual_explanation",
            payload,
            remote_data_consent=1,
        )

    assert calls == []


def test_amio_never_routes_risk_sizing_to_provider_even_when_configured():
    pool = ProviderPool()
    pool.register("test-provider", lambda payload: {"text": "not a risk engine"})
    amio = AMIO(pool)

    result = amio.route("risk_sizing")
    assert result["selected_engine"] == "DETERMINISTIC_RULE_ENGINE"
    with pytest.raises(ValueError, match="non-remote engine"):
        amio.invoke("risk_sizing", {"amount": 100})


def test_amio_does_not_treat_open_circuit_as_eligible():
    pool = ProviderPool(failure_threshold=1)
    pool.register("unhealthy", lambda payload: (_ for _ in ()).throw(TimeoutError()))
    pool.register("fallback", lambda payload: {"text": "ok"})
    pool.invoke({})

    # The first provider has an open circuit; only the still-closed fallback
    # appears eligible. The pool retains actual failover responsibility.
    result = AMIO(pool).route("multilingual_explanation")
    assert result["provider_eligibility"]["eligible_provider_ids"] == ["fallback"]


def test_amio_does_not_claim_inference_or_live_health_from_route_metadata():
    pool = ProviderPool()
    pool.register("configured", lambda payload: {"text": "ok"})
    result = AMIO(pool).route("multilingual_explanation")
    assert result["inference_performed"] is False
    assert result["provider_eligibility"]["is_live_health_proof"] is False
