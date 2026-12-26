from datetime import datetime, timedelta, timezone
import math

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.trading_intelligence_api import router as trading_intelligence_router
from trading_intelligence.pairs import analyze_pairs

app = FastAPI()
app.include_router(trading_intelligence_router)
client = TestClient(app)


def pair_payload(now=None, **changes):
    clock = now or datetime.now(timezone.utc)
    start = clock - timedelta(days=119)
    leg_a = []
    leg_b = []
    previous_a = 100.0
    previous_b = 100.0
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
    payload = {
        "leg_a": {"symbol": "ALPHA", "bars": leg_a},
        "leg_b": {"symbol": "BETA", "bars": leg_b},
        "asset_class": "EQUITY",
        "timeframe": "1d",
        "source": "user_provided",
        "calibration_bars": 80,
        "entry_z": 2.0,
        "exit_z": 0.5,
        "transaction_cost_bps": 2.0,
        "slippage_bps": 2.0,
    }
    payload.update(changes)
    return payload


def test_pairs_ols_uses_frozen_calibration_and_holdout():
    payload = pair_payload()
    result = analyze_pairs(payload, now=datetime.now(timezone.utc))
    assert result["strategy_id"] == "pairs_statistical_arbitrage"
    assert result["model"]["family"] == "CLASSICAL_STATISTICAL_REGRESSION"
    assert result["model"]["formal_cointegration_test"] == "ENGLE_GRANGER_RESIDUAL_ADF"
    assert result["model"]["cointegration"]["status"] == "REJECTS_NULL"
    assert result["model"]["cointegration"]["p_value"] < 0.05
    assert result["model"]["cointegration"]["critical_values"]["five_percent"] is not None
    assert result["model"]["multivariate_johansen_test"] == "NOT_PERFORMED"
    assert result["calibration"]["bars"] == 80
    assert result["holdout"]["bars"] == 40
    assert result["holdout"]["parameters_refit"] is False
    assert result["calibration"]["hedge_ratio_beta"] == pytest.approx(1.15, abs=0.15)
    assert result["calibration"]["beta_stability"]["status"] == "STABLE"
    assert result["calibration"]["beta_stability"]["formal_structural_break_test"] == "HAC_ROBUST_FIXED_MIDPOINT_WALD"
    stability_test = result["model"]["parameter_stability_test"]
    assert stability_test["status"] == "NO_BREAK_EVIDENCE"
    assert stability_test["p_value"] >= stability_test["significance_level"]
    assert stability_test["p_value_underflow"] is False
    assert "NO_BREAK_EVIDENCE_DOES_NOT_PROVE_PARAMETER_STABILITY" in result["warnings"]
    assert stability_test["break_timestamp"] == payload["leg_a"]["bars"][40]["timestamp"]
    assert result["candidate_direction"] == "SHORT_SPREAD"
    assert result["recommendation"] == "SHORT_SPREAD"
    assert result["signal"]["leg_directions"] == {"leg_a": "SHORT", "leg_b": "LONG"}
    assert result["broker_execution"] is False and result["orders_created"] is False


def test_pairs_cost_gate_abstains_when_two_leg_costs_overwhelm_proxy():
    result = analyze_pairs(
        pair_payload(transaction_cost_bps=1000, slippage_bps=1000),
        now=datetime.now(timezone.utc),
    )
    assert result["recommendation"] == "NO_TRADE"
    assert "COSTS_OVERWHELM_CONVERGENCE_PROXY" in result["no_trade_reasons"]


def test_pairs_below_entry_threshold_abstains():
    payload = pair_payload()
    factor = math.exp(-0.016)
    for row in payload["leg_a"]["bars"][112:]:
        for field in ("open", "high", "low", "close"):
            row[field] *= factor
    result = analyze_pairs(payload, now=datetime.now(timezone.utc))
    assert result["recommendation"] == "NO_TRADE"
    assert "SPREAD_ZSCORE_BELOW_ENTRY" in result["no_trade_reasons"]


def test_pairs_stale_data_abstains():
    now = datetime.now(timezone.utc)
    payload = pair_payload(now=now - timedelta(days=30))
    result = analyze_pairs(payload, now=now)
    assert result["data_quality"]["status"] == "STALE"
    assert result["recommendation"] == "NO_TRADE"
    assert "STALE_DATA" in result["no_trade_reasons"]


def test_pairs_future_data_abstains():
    now = datetime.now(timezone.utc)
    payload = pair_payload(now=now + timedelta(days=1))
    result = analyze_pairs(payload, now=now)
    assert result["data_quality"]["status"] == "FUTURE"
    assert result["recommendation"] == "NO_TRADE"
    assert "FUTURE_DATA" in result["no_trade_reasons"]


def test_pairs_require_exact_timestamp_alignment():
    payload = pair_payload()
    payload["leg_b"]["bars"][-1]["timestamp"] = (
        datetime.fromisoformat(payload["leg_b"]["bars"][-1]["timestamp"]) + timedelta(minutes=1)
    ).isoformat()
    with pytest.raises(ValueError, match="identical UTC timestamps"):
        analyze_pairs(payload)


def test_pairs_irregular_intervals_abstain():
    now = datetime.now(timezone.utc)
    payload = pair_payload(now=now)
    for leg in (payload["leg_a"], payload["leg_b"]):
        for row in leg["bars"][50:]:
            row["timestamp"] = (datetime.fromisoformat(row["timestamp"]) + timedelta(days=4)).isoformat()
    result = analyze_pairs(payload, now=now + timedelta(days=4))
    assert result["data_quality"]["time_gap_count"] >= 1
    assert result["recommendation"] == "NO_TRADE"
    assert "IRREGULAR_TIME_INTERVALS" in result["no_trade_reasons"]


def test_pairs_reject_naive_timestamps_and_non_chronological_data():
    payload = pair_payload()
    payload["leg_a"]["bars"][0]["timestamp"] = "2026-01-01T00:00:00"
    with pytest.raises(ValueError, match="timezone-aware"):
        analyze_pairs(payload)
    payload = pair_payload()
    payload["leg_b"]["bars"][10], payload["leg_b"]["bars"][11] = (
        payload["leg_b"]["bars"][11], payload["leg_b"]["bars"][10]
    )
    with pytest.raises(ValueError, match="strictly chronological"):
        analyze_pairs(payload)


def test_pairs_reject_insufficient_holdout_and_unstable_variance():
    payload = pair_payload(calibration_bars=105)
    with pytest.raises(ValueError, match="At least 20 holdout"):
        analyze_pairs(payload)
    payload = pair_payload()
    for row in payload["leg_b"]["bars"]:
        row.update(open=100.0, high=100.0, low=100.0, close=100.0)
    with pytest.raises(ValueError, match="insufficient price variation"):
        analyze_pairs(payload)


def test_pairs_reject_same_symbol_and_derivative_asset_classes():
    payload = pair_payload()
    payload["leg_b"]["symbol"] = "alpha"
    with pytest.raises(ValueError, match="two different symbols"):
        analyze_pairs(payload)
    payload = pair_payload(asset_class="OPTIONS")
    with pytest.raises(ValueError, match="cash-like asset classes"):
        analyze_pairs(payload)


def test_pairs_api_returns_research_only_contract_and_rejects_extra_fields():
    payload = pair_payload()
    response = client.post("/api/v1/trading-intelligence/pairs/analyze", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] in {"RESEARCH_DIAGNOSTIC", "NO_TRADE"}
    assert body["live_market_data"] is False and body["broker_execution"] is False
    assert body["model"]["formal_cointegration_test"] == "ENGLE_GRANGER_RESIDUAL_ADF"
    assert body["model"]["cointegration"]["status"] == "REJECTS_NULL"
    assert body["calibration"]["beta_stability"]["status"] == "STABLE"
    payload["provider_api_key"] = "must not be accepted"
    assert client.post("/api/v1/trading-intelligence/pairs/analyze", json=payload).status_code == 422


from trading_intelligence.pairs_backtest import run_pairs_backtest


def pairs_backtest_payload(**changes):
    payload = pair_payload()
    calibration = analyze_pairs(
        payload,
        now=datetime.fromisoformat(payload["leg_a"]["bars"][-1]["timestamp"]),
    )["calibration"]
    alpha = calibration["alpha"]
    beta = calibration["hedge_ratio_beta"]
    previous = payload["leg_a"]["bars"][79]["close"]
    for index, row_b in enumerate(payload["leg_b"]["bars"][80:], start=80):
        if 84 <= index <= 87:
            residual = 0.0040
        elif 96 <= index <= 99:
            residual = -0.0040
        else:
            residual = 0.0
        close_b = row_b["close"]
        close_a = math.exp(alpha + beta * math.log(close_b) + residual)
        row_a = payload["leg_a"]["bars"][index]
        row_a.update({
            "open": previous,
            "high": max(previous, close_a) * 1.001,
            "low": min(previous, close_a) * 0.999,
            "close": close_a,
        })
        previous = close_a
    payload.update({
        "short_borrow_available": True,
        "annual_borrow_rate_bps": 250.0,
        "stop_z": 4.0,
        "max_holding_bars": 30,
        "initial_equity": 100000.0,
    })
    payload.update(changes)
    return payload


def test_pairs_backtest_uses_frozen_holdout_and_next_open_fills():
    result = run_pairs_backtest(pairs_backtest_payload())
    assert result["status"] == "RESEARCH_BACKTEST"
    assert result["model"]["parameters_refit_during_holdout"] is False
    assert result["calibration"]["beta_stability"]["status"] == "STABLE"
    assert result["holdout"]["bars"] == 40
    assert result["metrics"]["trade_count"] >= 2
    assert all(trade["entry_fill_method"] == "NEXT_BAR_OPEN" for trade in result["trades"])
    assert all(trade["exit_fill_method"] in {"NEXT_BAR_OPEN", "FINAL_BAR_CLOSE"} for trade in result["trades"])
    assert all(trade["entry_time"] > trade["entry_signal_time"] for trade in result["trades"])
    assert result["live_market_data"] is False
    assert result["broker_execution"] is False and result["orders_created"] is False
    assert len(result["equity_curve"]) == 40


def test_pairs_backtest_requires_explicit_short_borrow_assumption():
    result = run_pairs_backtest(pairs_backtest_payload(short_borrow_available=False))
    assert result["status"] == "NO_TRADES"
    assert result["metrics"]["trade_count"] == 0
    assert "SHORT_BORROW_NOT_CONFIRMED" in result["no_trade_reasons"]


def test_pairs_backtest_cost_gate_blocks_uneconomic_entries():
    result = run_pairs_backtest(
        pairs_backtest_payload(transaction_cost_bps=1000, slippage_bps=1000)
    )
    assert result["metrics"]["trade_count"] == 0
    assert "COSTS_OVERWHELM_CONVERGENCE_PROXY" in result["no_trade_reasons"]


def test_pairs_backtest_borrow_cost_reduces_net_performance():
    free = run_pairs_backtest(pairs_backtest_payload(annual_borrow_rate_bps=0))
    charged = run_pairs_backtest(pairs_backtest_payload(annual_borrow_rate_bps=10000))
    assert charged["metrics"]["total_borrow_cost"] > free["metrics"]["total_borrow_cost"]
    assert charged["metrics"]["final_equity"] < free["metrics"]["final_equity"]


def test_pairs_backtest_rejects_stop_inside_entry_threshold():
    with pytest.raises(ValueError, match="above entry_z"):
        run_pairs_backtest(pairs_backtest_payload(stop_z=2.0))


def test_pairs_backtest_rejects_irregular_intervals():
    payload = pairs_backtest_payload()
    for leg in (payload["leg_a"], payload["leg_b"]):
        for row in leg["bars"][50:]:
            row["timestamp"] = (
                datetime.fromisoformat(row["timestamp"]) + timedelta(days=4)
            ).isoformat()
    with pytest.raises(ValueError, match="regular synchronized intervals"):
        run_pairs_backtest(payload)


def test_pairs_backtest_api_is_strict_and_research_only():
    payload = pairs_backtest_payload()
    response = client.post("/api/v1/trading-intelligence/pairs/backtest", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "RESEARCH_BACKTEST"
    assert body["orders_created"] is False
    assert body["calibration"]["beta_stability"]["status"] == "STABLE"
    payload["unexpected_provider_key"] = "not accepted"
    assert client.post("/api/v1/trading-intelligence/pairs/backtest", json=payload).status_code == 422



def _inject_calibration_beta_break(payload):
    """Change only the second calibration half; leave the holdout untouched."""
    for index in range(40, 80):
        row_b = payload["leg_b"]["bars"][index]
        row_a = payload["leg_a"]["bars"][index]
        log_b = math.log(row_b["close"])
        residual = 0.0008 * math.sin(index * 2.31)
        close_a = math.exp(math.log(1.2) + 2.5 * log_b + residual)
        row_a.update({
            "open": close_a,
            "high": close_a * 1.002,
            "low": close_a * 0.998,
            "close": close_a,
        })
    return payload


def test_pairs_split_window_beta_drift_abstains_without_using_holdout():
    payload = _inject_calibration_beta_break(pair_payload())
    result = analyze_pairs(payload, now=datetime.now(timezone.utc))
    stability = result["calibration"]["beta_stability"]
    assert stability["status"] == "UNSTABLE"
    assert stability["relative_drift_percent"] > 50
    assert stability["formal_structural_break_test"] == "HAC_ROBUST_FIXED_MIDPOINT_WALD"
    assert result["model"]["parameter_stability_test"]["status"] == "BREAK_EVIDENCE"
    assert result["recommendation"] == "NO_TRADE"
    assert "HEDGE_RATIO_UNSTABLE" in result["no_trade_reasons"]


def test_pairs_backtest_blocks_unstable_calibration_even_with_borrow_assumed():
    payload = _inject_calibration_beta_break(pairs_backtest_payload())
    result = run_pairs_backtest(payload)
    assert result["status"] == "NO_TRADES"
    assert result["metrics"]["trade_count"] == 0
    assert "HEDGE_RATIO_UNSTABLE" in result["no_trade_reasons"]
    assert result["orders_created"] is False

def _inject_non_cointegrated_calibration(payload):
    """Replace only calibration leg A with an independent deterministic random walk."""
    seed = 71
    log_price = math.log(100.0)
    previous = 100.0
    for index in range(80):
        seed = (1664525 * seed + 1013904223) % (2**32)
        innovation = (seed / (2**32) - 0.5) * 0.01
        log_price += innovation
        close = math.exp(log_price)
        row = payload["leg_a"]["bars"][index]
        row.update({
            "open": previous,
            "high": max(previous, close) * 1.002,
            "low": min(previous, close) * 0.998,
            "close": close,
        })
        previous = close
    return payload


def test_pairs_non_cointegrated_calibration_fails_closed():
    result = analyze_pairs(
        _inject_non_cointegrated_calibration(pair_payload()),
        now=datetime.now(timezone.utc),
    )
    test = result["model"]["cointegration"]
    assert test["status"] == "FAILS_TO_REJECT"
    assert test["p_value"] >= test["significance_level"]
    assert result["recommendation"] == "NO_TRADE"
    assert "COINTEGRATION_NOT_CONFIRMED" in result["no_trade_reasons"]


def test_pairs_cointegration_is_calibration_only():
    payload = pair_payload()
    original = analyze_pairs(payload, now=datetime.now(timezone.utc))["model"]["cointegration"]
    for index, row in enumerate(payload["leg_a"]["bars"][80:], start=80):
        close = 500.0 + index
        row.update({
            "open": close,
            "high": close * 1.002,
            "low": close * 0.998,
            "close": close,
        })
    changed_holdout = analyze_pairs(payload, now=datetime.now(timezone.utc))["model"]["cointegration"]
    assert changed_holdout["statistic"] == original["statistic"]
    assert changed_holdout["p_value"] == original["p_value"]
    assert changed_holdout["critical_values"] == original["critical_values"]


def test_pairs_missing_cointegration_implementation_fails_closed(monkeypatch):
    import trading_intelligence.pairs as pairs_module

    monkeypatch.setattr(
        pairs_module,
        "_engle_granger_test",
        lambda *_: {
            "method": "ENGLE_GRANGER_TWO_STEP_RESIDUAL_ADF",
            "status": "UNAVAILABLE",
            "statistic": None,
            "p_value": None,
            "critical_values": None,
            "significance_level": 0.05,
            "sample_bars": 80,
            "deterministic_terms": "CONSTANT_IN_FIRST_STAGE",
            "lag_selection": "AIC",
            "implementation": "statsmodels.tsa.stattools.coint",
            "package_version": None,
            "warnings": [],
            "null_hypothesis": "NO_COINTEGRATION",
        },
    )
    result = analyze_pairs(pair_payload(), now=datetime.now(timezone.utc))
    assert result["recommendation"] == "NO_TRADE"
    assert "COINTEGRATION_TEST_UNAVAILABLE" in result["no_trade_reasons"]


def test_pairs_backtest_blocks_non_cointegrated_pair_even_with_borrow_assumed():
    payload = pairs_backtest_payload()
    _inject_non_cointegrated_calibration(payload)
    result = run_pairs_backtest(payload)
    assert result["status"] == "NO_TRADES"
    assert result["metrics"]["trade_count"] == 0
    assert "COINTEGRATION_NOT_CONFIRMED" in result["no_trade_reasons"]
    assert result["orders_created"] is False



def _inject_subthreshold_beta_break(payload):
    """Inject a small second-half slope shift that the 25% drift heuristic misses."""
    residual = 0.0
    seed = 20261203
    for index in range(80):
        seed = (1664525 * seed + 1013904223) % (2**32)
        innovation = (seed / (2**32) - 0.5) * 0.004
        residual = 0.60 * residual + innovation
        beta = 1.15
        if index >= 40:
            beta = 1.16
            residual = 0.0008 * math.sin(index * 2.31)
        row_b = payload["leg_b"]["bars"][index]
        row_a = payload["leg_a"]["bars"][index]
        close_b = row_b["close"]
        close_a = math.exp(math.log(1.2) + beta * math.log(close_b) + residual)
        row_a.update({
            "open": close_a,
            "high": close_a * 1.002,
            "low": close_a * 0.998,
            "close": close_a,
        })
    return payload


def test_hac_wald_detects_subthreshold_beta_break_missed_by_split_drift():
    result = analyze_pairs(_inject_subthreshold_beta_break(pair_payload()), now=datetime.now(timezone.utc))
    assert result["calibration"]["beta_stability"]["status"] == "STABLE"
    test = result["model"]["parameter_stability_test"]
    assert test["method"] == "HAC_ROBUST_FIXED_MIDPOINT_WALD"
    assert test["status"] == "BREAK_EVIDENCE"
    assert test["p_value"] < 0.05
    assert test["p_value_underflow"] == (test["p_value"] == 0.0)
    assert test["break_index"] == 40
    assert test["maxlags"] >= 1
    assert result["recommendation"] == "NO_TRADE"
    assert "HEDGE_RATIO_BREAK_EVIDENCE" in result["no_trade_reasons"]


def test_hac_wald_break_gate_blocks_paired_backtest(monkeypatch):
    payload = _inject_subthreshold_beta_break(pairs_backtest_payload())
    # Isolate the HAC gate: the test's synthetic break intentionally also weakens
    # Engle–Granger inference, so hold the cointegration gate open for this test.
    monkeypatch.setattr(
        "trading_intelligence.pairs._engle_granger_test",
        lambda *_: {"status": "REJECTS_NULL", "p_value": 0.001},
    )
    result = run_pairs_backtest(payload)
    assert result["status"] == "NO_TRADES"
    assert result["metrics"]["trade_count"] == 0
    assert result["model"]["parameter_stability_test"]["status"] == "BREAK_EVIDENCE"
    assert "HEDGE_RATIO_BREAK_EVIDENCE" in result["no_trade_reasons"]
    assert result["orders_created"] is False


def test_hac_wald_unavailable_fails_closed(monkeypatch):
    import builtins
    original_import = builtins.__import__
    def fail_statsmodels_api(name, *args, **kwargs):
        if name == "statsmodels.regression.linear_model":
            raise ImportError("simulated optional import failure")
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", fail_statsmodels_api)
    result = analyze_pairs(pair_payload(), now=datetime.now(timezone.utc))
    assert result["model"]["parameter_stability_test"]["status"] == "UNAVAILABLE"
    assert result["recommendation"] == "NO_TRADE"
    assert "PARAMETER_STABILITY_TEST_UNAVAILABLE" in result["no_trade_reasons"]



def test_hac_wald_unavailable_blocks_paired_backtest(monkeypatch):
    payload = pairs_backtest_payload()
    import builtins
    original_import = builtins.__import__
    def fail_statsmodels_api(name, *args, **kwargs):
        if name == "statsmodels.regression.linear_model":
            raise ImportError("simulated optional import failure")
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", fail_statsmodels_api)
    result = run_pairs_backtest(payload)
    assert result["status"] == "NO_TRADES"
    assert result["metrics"]["trade_count"] == 0
    assert "PARAMETER_STABILITY_TEST_UNAVAILABLE" in result["no_trade_reasons"]
    assert result["orders_created"] is False
