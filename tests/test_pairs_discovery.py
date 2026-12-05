from datetime import datetime, timedelta, timezone
import math

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.trading_intelligence_api import router as trading_intelligence_router
from trading_intelligence.multiple_testing import adjust_p_values
from trading_intelligence.pairs_discovery import discover_pairs

app = FastAPI()
app.include_router(trading_intelligence_router)
client = TestClient(app)


def pair_stub(symbol_a: str, symbol_b: str, p_value: float | None = 0.01):
    return {
        "leg_a": {"symbol": symbol_a}, "leg_b": {"symbol": symbol_b},
        "asset_class": "EQUITY", "timeframe": "1d", "source": "user_provided",
        "p_value": p_value,
    }


def fake_analysis(pair, now=None):
    p_value = pair.get("p_value")
    status = "UNAVAILABLE" if p_value is None else "REJECTS_NULL"
    return {
        "status": "RESEARCH_DIAGNOSTIC", "strategy_id": "pairs_statistical_arbitrage",
        "recommendation": "SHORT_SPREAD", "candidate_direction": "SHORT_SPREAD",
        "symbols": {"leg_a": pair["leg_a"]["symbol"], "leg_b": pair["leg_b"]["symbol"]},
        "model": {"cointegration": {"status": status, "p_value": p_value}},
        "signal": {"leg_directions": {"leg_a": "SHORT", "leg_b": "LONG"}},
        "no_trade_reasons": [],
    }


def market_pair_payload(now, symbol_a, symbol_b):
    start = now - timedelta(days=119)
    leg_a, leg_b = [], []
    previous_a = previous_b = 100.0
    residual = 0.0
    seed = 20261203
    for index in range(120):
        log_b = math.log(100.0) + 0.001 * index + 0.02 * math.sin(index / 8.0)
        seed = (1664525 * seed + 1013904223) % (2**32)
        innovation = (seed / (2**32) - 0.5) * 0.004
        residual = 0.60 * residual + innovation
        if index >= 112:
            residual = 0.003 + (index - 112) * 0.0018
        close_b = math.exp(log_b)
        close_a = math.exp(math.log(1.2) + 1.15 * log_b + residual)
        timestamp = (start + timedelta(days=index)).isoformat()
        leg_b.append({
            "open": previous_b, "high": max(previous_b, close_b) * 1.002,
            "low": min(previous_b, close_b) * 0.998, "close": close_b,
            "volume": 1000 + index, "timestamp": timestamp,
        })
        leg_a.append({
            "open": previous_a, "high": max(previous_a, close_a) * 1.002,
            "low": min(previous_a, close_a) * 0.998, "close": close_a,
            "volume": 1200 + index, "timestamp": timestamp,
        })
        previous_a, previous_b = close_a, close_b
    return {
        "leg_a": {"symbol": symbol_a, "bars": leg_a},
        "leg_b": {"symbol": symbol_b, "bars": leg_b},
        "asset_class": "EQUITY", "timeframe": "1d", "source": "synthetic_demo",
        "calibration_bars": 80, "entry_z": 2.0, "exit_z": 0.5,
        "transaction_cost_bps": 2.0, "slippage_bps": 2.0,
    }


def test_adjustment_matches_known_bh_and_by_values():
    p_values = [0.001, 0.01, 0.03]
    bh = adjust_p_values(p_values, "BENJAMINI_HOCHBERG")
    by = adjust_p_values(p_values, "BENJAMINI_YEKUTIELI")
    assert bh == pytest.approx([0.003, 0.015, 0.03])
    assert by == pytest.approx([0.0055, 0.0275, 0.055])
    assert all(by_value >= bh_value for by_value, bh_value in zip(by, bh))


def test_adjustment_preserves_input_order_and_monotonicity():
    p_values = [0.04, 0.001, 0.02, 0.001]
    adjusted = adjust_p_values(p_values, "BENJAMINI_YEKUTIELI")
    assert adjusted[1] == adjusted[3]
    ordered = sorted(zip(p_values, adjusted))
    assert [value for _, value in ordered] == sorted(value for _, value in ordered)


@pytest.mark.parametrize("values", [[-0.01], [1.01], [float("nan")], [float("inf")], [True], ["bad"]])
def test_adjustment_rejects_invalid_p_values(values):
    with pytest.raises(ValueError):
        adjust_p_values(values)


def test_adjustment_rejects_unknown_method():
    with pytest.raises(ValueError, match="method"):
        adjust_p_values([0.01, 0.02], "BONFERRONI")


def test_discovery_uses_by_fdr_and_abstains_on_pair_failing_adjustment(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    result = discover_pairs({
        "pairs": [pair_stub("A", "B", 0.001), pair_stub("C", "D", 0.01), pair_stub("E", "F", 0.03)],
        "false_discovery_rate": 0.05,
    })
    assert result["tested_hypothesis_count"] == 3
    assert result["raw_five_percent_rejections"] == 3
    assert result["fdr_significant_count"] == 2
    assert result["candidate_count"] == 2
    assert result["results"][0]["multiple_testing"]["by_adjusted_p_value"] == pytest.approx(0.0055)
    assert result["results"][1]["multiple_testing"]["by_adjusted_p_value"] == pytest.approx(0.0275)
    assert result["results"][2]["multiple_testing"]["by_adjusted_p_value"] == pytest.approx(0.055)
    assert result["results"][2]["recommendation"] == "NO_TRADE"
    assert "COINTEGRATION_FDR_NOT_SIGNIFICANT" in result["results"][2]["no_trade_reasons"]
    assert result["results"][2]["signal"]["leg_directions"] is None
    assert result["broker_execution"] is False and result["orders_created"] is False


def test_discovery_fails_closed_when_fewer_than_two_valid_tests(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    result = discover_pairs({"pairs": [pair_stub("A", "B", 0.01), pair_stub("C", "D", None)]})
    assert result["tested_hypothesis_count"] == 1
    assert result["candidate_count"] == 0
    assert result["results"][0]["recommendation"] == "NO_TRADE"
    assert result["family_complete"] is False
    assert "INCOMPLETE_OR_INSUFFICIENT_VALID_HYPOTHESES_FOR_FDR" in result["results"][0]["no_trade_reasons"]


def test_discovery_fails_closed_for_partial_family_even_with_two_valid_p_values(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    result = discover_pairs({
        "pairs": [pair_stub("A", "B", 0.001), pair_stub("C", "D", 0.01), pair_stub("E", "F", None)],
    })
    assert result["tested_hypothesis_count"] == 2
    assert result["family_complete"] is False
    assert result["candidate_count"] == 0
    assert all(item["multiple_testing"]["status"] == "UNAVAILABLE" for item in result["results"])
    assert all(item["recommendation"] == "NO_TRADE" for item in result["results"])


def test_discovery_requires_matching_calibration_window(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    pairs = [pair_stub("A", "B"), pair_stub("C", "D")]
    pairs[1]["calibration_bars"] = 100
    with pytest.raises(ValueError, match="calibration_bars"):
        discover_pairs({"pairs": pairs})


def test_discovery_rejects_reversed_duplicate_pairs(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    with pytest.raises(ValueError, match="Duplicate unordered pair"):
        discover_pairs({"pairs": [pair_stub("A", "B"), pair_stub("B", "A")]})


def test_discovery_requires_one_comparable_universe(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    pairs = [pair_stub("A", "B"), pair_stub("C", "D")]
    pairs[1]["timeframe"] = "1h"
    with pytest.raises(ValueError, match="share asset_class"):
        discover_pairs({"pairs": pairs})


def test_discovery_rejects_invalid_family_size_and_q(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    with pytest.raises(ValueError, match="requires 2"):
        discover_pairs({"pairs": [pair_stub("A", "B")]})
    with pytest.raises(ValueError, match="false_discovery_rate"):
        discover_pairs({"pairs": [pair_stub("A", "B"), pair_stub("C", "D")], "false_discovery_rate": 0.5})


def test_pairs_discovery_api_returns_research_only_by_contract():
    now = datetime.now(timezone.utc)
    payload = {
        "pairs": [
            market_pair_payload(now, "ALPHA", "BETA"),
            market_pair_payload(now, "GAMMA", "DELTA"),
        ],
        "false_discovery_rate": 0.05,
    }
    response = client.post("/api/v1/trading-intelligence/pairs/discover", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["correction_method"] == "BENJAMINI_YEKUTIELI"
    assert body["tested_hypothesis_count"] == 2
    assert body["live_market_data"] is False
    assert body["broker_execution"] is False and body["orders_created"] is False
    assert len(body["results"]) == 2
    assert all(item["multiple_testing"]["status"] == "APPLIED" for item in body["results"])


def test_pairs_discovery_api_rejects_extra_fields_and_duplicate_pairs():
    now = datetime.now(timezone.utc)
    first = market_pair_payload(now, "ALPHA", "BETA")
    second = market_pair_payload(now, "BETA", "ALPHA")
    response = client.post(
        "/api/v1/trading-intelligence/pairs/discover",
        json={"pairs": [first, second], "provider_api_key": "not accepted"},
    )
    assert response.status_code == 422
    response = client.post("/api/v1/trading-intelligence/pairs/discover", json={"pairs": [first, second]})
    assert response.status_code == 422



def test_discovery_manifest_is_stable_when_pair_family_order_changes(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    fixed_now = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
    first = discover_pairs({
        "pairs": [pair_stub("A", "B", 0.001), pair_stub("C", "D", 0.02)],
        "false_discovery_rate": 0.05,
    }, now=fixed_now)
    reordered = discover_pairs({
        "pairs": [pair_stub("C", "D", 0.02), pair_stub("A", "B", 0.001)],
        "false_discovery_rate": 0.05,
    }, now=fixed_now)
    assert first["universe_manifest"]["membership_sha256"] == reordered["universe_manifest"]["membership_sha256"]
    assert first["universe_manifest"]["request_sha256"] == reordered["universe_manifest"]["request_sha256"]
    assert first["universe_manifest"]["pair_ids"] == [["A", "B"], ["C", "D"]]


def test_discovery_manifest_distinguishes_membership_from_analysis_inputs(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    fixed_now = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
    base = discover_pairs({"pairs": [pair_stub("A", "B", 0.001), pair_stub("C", "D", 0.02)]}, now=fixed_now)
    reversed_leg = discover_pairs({"pairs": [pair_stub("B", "A", 0.001), pair_stub("C", "D", 0.02)]}, now=fixed_now)
    changed_data = discover_pairs({"pairs": [pair_stub("A", "B", 0.003), pair_stub("C", "D", 0.02)]}, now=fixed_now)
    changed_q = discover_pairs({
        "pairs": [pair_stub("A", "B", 0.001), pair_stub("C", "D", 0.02)],
        "false_discovery_rate": 0.10,
    }, now=fixed_now)
    changed_family = discover_pairs({"pairs": [pair_stub("A", "B", 0.001), pair_stub("E", "F", 0.02)]}, now=fixed_now)
    assert base["universe_manifest"]["membership_sha256"] == reversed_leg["universe_manifest"]["membership_sha256"]
    assert base["universe_manifest"]["request_sha256"] != reversed_leg["universe_manifest"]["request_sha256"]
    assert base["universe_manifest"]["membership_sha256"] == changed_data["universe_manifest"]["membership_sha256"]
    assert base["universe_manifest"]["request_sha256"] != changed_data["universe_manifest"]["request_sha256"]
    assert base["universe_manifest"]["request_sha256"] != changed_q["universe_manifest"]["request_sha256"]
    assert base["universe_manifest"]["membership_sha256"] != changed_family["universe_manifest"]["membership_sha256"]


def test_discovery_manifest_does_not_claim_pre_registration_or_source_authenticity(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    result = discover_pairs({"pairs": [pair_stub("A", "B"), pair_stub("C", "D")]})
    manifest = result["universe_manifest"]
    assert manifest["schema"] == "FINAI_PAIRS_UNIVERSE_V1"
    assert manifest["pair_count"] == 2
    assert manifest["selection_provenance"] == "USER_SUPPLIED_UNVERIFIED"
    assert manifest["pre_registration_verified"] is False
    assert "do not prove" in manifest["disclaimer"]



def test_discovery_uses_one_shared_utc_evaluation_clock(monkeypatch):
    observed = []
    def capture(pair, now=None):
        observed.append(now)
        return fake_analysis(pair, now=now)
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", capture)
    supplied = datetime(2026, 12, 3, 5, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    result = discover_pairs({"pairs": [pair_stub("A", "B"), pair_stub("C", "D")]}, now=supplied)
    expected = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
    assert observed == [expected, expected]
    assert result["analysis_as_of"] == "2026-12-03T00:00:00+00:00"


def test_discovery_request_digest_includes_evaluation_clock(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    payload = {"pairs": [pair_stub("A", "B", 0.001), pair_stub("C", "D", 0.02)]}
    first = discover_pairs(payload, now=datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc))
    later = discover_pairs(payload, now=datetime(2026, 12, 3, 0, 1, tzinfo=timezone.utc))
    assert first["universe_manifest"]["membership_sha256"] == later["universe_manifest"]["membership_sha256"]
    assert first["universe_manifest"]["request_sha256"] != later["universe_manifest"]["request_sha256"]


def test_discovery_rejects_naive_evaluation_clock(monkeypatch):
    monkeypatch.setattr("trading_intelligence.pairs_discovery.analyze_pairs", fake_analysis)
    with pytest.raises(ValueError, match="timezone-aware"):
        discover_pairs(
            {"pairs": [pair_stub("A", "B"), pair_stub("C", "D")]},
            now=datetime(2026, 12, 3, 0, 0),
        )
