from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import app
import app.trading_intelligence_api as trading_api

client = TestClient(app)
NOW = datetime.now(timezone.utc)


def payload(**changes):
    value = {
        "strategy_id": "swing_breakout",
        "observed_at": (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat(),
        "max_age_seconds": 60,
        "gross_edge_bps": 80,
        "fee_bps": 5,
        "slippage_bps": 10,
        "other_cost_bps": 5,
        "risk_required": 50,
        "risk_available": 100,
        "required_metadata": ["currency", "contract_multiplier"],
        "available_metadata": ["currency", "contract_multiplier"],
        "minimum_net_edge_bps": 10,
        "max_event_context_age_seconds": 60,
    }
    value.update(changes)
    return value


def test_suitability_api_returns_research_candidate_not_order_authorization():
    response = client.post("/api/v1/trading-intelligence/suitability/evaluate", json=payload())
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["recommendation"] == "TRADE_CANDIDATE"
    assert result["net_edge_bps"] == 60
    assert result["status"] == "RESEARCH_ONLY"
    assert result["live_market_data"] is False
    assert result["broker_execution"] is False


def test_suitability_api_abstains_when_costs_erase_edge():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(fee_bps=40, slippage_bps=40),
    )
    assert response.status_code == 200
    assert response.json()["recommendation"] == "NO_TRADE"
    assert "COSTS_OVERWHELM_GROSS_EDGE" in response.json()["reasons"]


def test_suitability_api_accepts_negative_edge_and_returns_no_trade():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(gross_edge_bps=-10),
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["recommendation"] == "NO_TRADE"
    assert result["gross_edge_bps"] == -10
    assert result["net_edge_bps"] == -30
    assert "COSTS_OVERWHELM_GROSS_EDGE" in result["reasons"]
    assert "NET_EDGE_BELOW_MINIMUM" in result["reasons"]


def test_suitability_api_abstains_when_timestamp_is_missing_or_stale():
    missing = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(observed_at=None),
    )
    stale = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(observed_at=(NOW - timedelta(hours=1)).isoformat()),
    )
    assert missing.json()["recommendation"] == "NO_TRADE"
    assert "DATA_TIMESTAMP_MISSING" in missing.json()["reasons"]
    assert stale.json()["recommendation"] == "NO_TRADE"
    assert "DATA_STALE" in stale.json()["reasons"]


def test_suitability_api_abstains_on_missing_metadata_event_context_and_risk():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(
            available_metadata=["currency"],
            event_context_required=True,
            risk_required=101,
            risk_available=100,
        ),
    )
    reasons = response.json()["reasons"]
    assert response.json()["recommendation"] == "NO_TRADE"
    assert "REQUIRED_METADATA_MISSING:contract_multiplier" in reasons
    assert "REQUIRED_EVENT_CONTEXT_UNAVAILABLE" in reasons
    assert "RISK_BUDGET_EXCEEDED" in reasons


def test_suitability_api_rejects_unknown_fields_and_naive_timestamps():
    unknown = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(untrusted_override=True),
    )
    naive = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(observed_at="2026-12-14T12:00:00"),
    )
    assert unknown.status_code == 422
    assert naive.status_code == 422


def test_probability_calibration_api_returns_historical_diagnostics_only():
    outcomes = [0, 1] * 10
    response = client.post(
        "/api/v1/trading-intelligence/calibration/evaluate",
        json={"predicted_probabilities": [0.5] * 20, "outcomes": outcomes, "bins": 5},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "HISTORICAL_DIAGNOSTIC_ONLY"
    assert result["sample_count"] == 20
    assert result["brier_score"] == 0.25
    assert result["brier_skill_score_vs_base_rate"] == 0
    assert result["expected_calibration_error"] == 0
    assert result["live_market_data"] is False
    assert result["broker_execution"] is False
    assert "No calibration mapping is fitted or applied" in result["limitations"][2]


def test_probability_calibration_api_rejects_misaligned_boolean_and_nonbinary_rows():
    valid = {"predicted_probabilities": [0.5] * 20, "outcomes": [0, 1] * 10}
    misaligned = client.post(
        "/api/v1/trading-intelligence/calibration/evaluate",
        json={**valid, "outcomes": [0, 1] * 9},
    )
    boolean_probability = client.post(
        "/api/v1/trading-intelligence/calibration/evaluate",
        json={**valid, "predicted_probabilities": [True] + [0.5] * 19},
    )
    nonbinary_outcome = client.post(
        "/api/v1/trading-intelligence/calibration/evaluate",
        json={**valid, "outcomes": [2] + [0, 1] * 9 + [0]},
    )
    assert misaligned.status_code == 422
    assert boolean_probability.status_code == 422
    assert nonbinary_outcome.status_code == 422


def test_suitability_api_enforces_kill_switch_and_inclusive_drawdown():
    stopped = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(kill_switch_active=True),
    )
    at_limit = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(current_drawdown_percent=10, max_drawdown_percent=10),
    )
    assert stopped.status_code == at_limit.status_code == 200
    assert stopped.json()["recommendation"] == "NO_TRADE"
    assert "KILL_SWITCH_ACTIVE" in stopped.json()["reasons"]
    assert at_limit.json()["recommendation"] == "NO_TRADE"
    assert "DRAWDOWN_LIMIT_REACHED" in at_limit.json()["reasons"]


def test_suitability_compare_applies_circuit_breakers_and_event_freshness():
    stopped = client.post(
        "/api/v1/trading-intelligence/suitability/compare",
        json={"candidates": [payload(kill_switch_active=True)]},
    )
    stale_event = client.post(
        "/api/v1/trading-intelligence/suitability/compare",
        json={"candidates": [payload(
            event_context_required=True,
            event_context_available=True,
            event_context_observed_at=(NOW - timedelta(hours=2)).isoformat(),
            max_event_context_age_seconds=60,
        )]},
    )
    assert stopped.status_code == stale_event.status_code == 200
    assert stopped.json()["recommendation"] == "NO_TRADE"
    assert "KILL_SWITCH_ACTIVE" in stopped.json()["abstentions"][0]["reasons"]
    assert stale_event.json()["recommendation"] == "NO_TRADE"
    assert "REQUIRED_EVENT_CONTEXT_UNAVAILABLE" in stale_event.json()["abstentions"][0]["reasons"]


def test_suitability_api_rejects_non_boolean_kill_switch():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(kill_switch_active=1),
    )
    assert response.status_code == 422



def test_suitability_api_accepts_signed_edge_at_documented_bounds():
    negative = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(gross_edge_bps=-100000),
    )
    positive = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(gross_edge_bps=100000),
    )
    assert negative.status_code == positive.status_code == 200
    assert negative.json()["recommendation"] == "NO_TRADE"
    assert negative.json()["gross_edge_bps"] == -100000
    assert positive.json()["recommendation"] == "TRADE_CANDIDATE"
    assert positive.json()["gross_edge_bps"] == 100000


def test_suitability_api_rejects_signed_edge_outside_documented_bounds():
    below = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(gross_edge_bps=-100000.01),
    )
    above = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(gross_edge_bps=100000.01),
    )
    assert below.status_code == above.status_code == 422


def test_suitability_api_supports_opt_in_confidence_floor_without_calling_it_probability():
    missing = client.post("/api/v1/trading-intelligence/suitability/evaluate", json=payload(minimum_confidence=0.7))
    below = client.post("/api/v1/trading-intelligence/suitability/evaluate", json=payload(confidence_score=0.69, minimum_confidence=0.7))
    passing = client.post("/api/v1/trading-intelligence/suitability/evaluate", json=payload(confidence_score=0.7, minimum_confidence=0.7))
    assert missing.status_code == below.status_code == passing.status_code == 200
    assert missing.json()["recommendation"] == "NO_TRADE"
    assert "CONFIDENCE_SCORE_MISSING" in missing.json()["reasons"]
    assert below.json()["recommendation"] == "NO_TRADE"
    assert "CONFIDENCE_BELOW_MINIMUM" in below.json()["reasons"]
    assert passing.json()["recommendation"] == "TRADE_CANDIDATE"
    assert "uncalibrated score" in passing.json()["confidence_semantics"].lower()

def test_suitability_compare_applies_opt_in_confidence_floor_to_each_candidate():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/compare",
        json={"candidates": [
            payload(strategy_id="low_confidence", confidence_score=0.59, minimum_confidence=0.6),
            payload(strategy_id="missing_confidence", minimum_confidence=0.6),
            payload(strategy_id="accepted_confidence", confidence_score=0.8, minimum_confidence=0.6),
        ]},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["recommendation"] == "RESEARCH_CANDIDATE"
    assert [item["strategy_id"] for item in result["ranked_candidates"]] == ["accepted_confidence"]
    abstentions = {item["strategy_id"]: item["reasons"] for item in result["abstentions"]}
    assert "CONFIDENCE_BELOW_MINIMUM" in abstentions["low_confidence"]
    assert "CONFIDENCE_SCORE_MISSING" in abstentions["missing_confidence"]


def test_suitability_compare_returns_no_trade_when_all_candidates_fail_confidence_floor():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/compare",
        json={"candidates": [
            payload(strategy_id="low_confidence", confidence_score=0.2, minimum_confidence=0.6),
            payload(strategy_id="missing_confidence", minimum_confidence=0.6),
        ]},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["recommendation"] == "NO_TRADE"
    assert result["ranked_candidates"] == []
    assert len(result["abstentions"]) == 2




def test_suitability_event_and_market_freshness_share_one_server_clock(monkeypatch):
    fixed_now = datetime(2026, 12, 19, 8, 0, tzinfo=timezone.utc)

    class AdvancingDateTime(datetime):
        calls = 0

        @classmethod
        def now(cls, tz=None):
            cls.calls += 1
            # If the endpoint reads the clock twice, the two evidence ages
            # differ and can straddle a freshness boundary.
            value = fixed_now + timedelta(seconds=cls.calls - 1)
            return value if tz is None else value.astimezone(tz)

    monkeypatch.setattr(trading_api, "datetime", AdvancingDateTime)
    observed = (fixed_now - timedelta(seconds=10)).isoformat()
    response = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(
            observed_at=observed,
            event_context_required=True,
            event_context_available=True,
            event_context_observed_at=observed,
            max_event_context_age_seconds=10,
        ),
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert AdvancingDateTime.calls == 1
    assert result["evidence_age_seconds"] == 10
    assert result["event_context_evidence"]["age_seconds"] == 10
    assert result["event_context_evidence"]["fresh"] is True
    assert result["recommendation"] == "TRADE_CANDIDATE"

def test_required_event_context_reports_unavailable_stale_and_future_reasons():
    # An unavailable feed is represented explicitly. The request schema rejects
    # "available" context without an observation timestamp before domain scoring.
    base = payload(event_context_required=True, event_context_available=True)
    unavailable = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json={
            **base,
            "event_context_available": False,
            "event_context_observed_at": None,
        },
    )
    stale = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json={
            **base,
            "event_context_observed_at": (
                datetime.now(timezone.utc) - timedelta(seconds=base["max_event_context_age_seconds"] + 1)
            ).isoformat(),
        },
    )
    future = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json={
            **base,
            "event_context_observed_at": (
                datetime.now(timezone.utc) + timedelta(seconds=31)
            ).isoformat(),
        },
    )
    for response, reason in (
        (unavailable, "EVENT_CONTEXT_UNAVAILABLE"),
        (stale, "EVENT_CONTEXT_STALE"),
        (future, "EVENT_CONTEXT_TIMESTAMP_IN_FUTURE"),
    ):
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["recommendation"] == "NO_TRADE"
        assert reason in result["reasons"]
        assert result["event_context_evidence"]["fresh"] is False


def test_required_event_context_unavailable_never_reports_fresh():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(
            event_context_required=True,
            event_context_available=False,
            event_context_observed_at=datetime.now(timezone.utc).isoformat(),
        ),
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["recommendation"] == "NO_TRADE"
    assert "EVENT_CONTEXT_UNAVAILABLE" in result["reasons"]
    assert result["event_context_evidence"]["fresh"] is False

