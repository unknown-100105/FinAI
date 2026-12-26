from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from trading_intelligence.backtest import run_backtest
from trading_intelligence.sensitivity import run_execution_sensitivity

client = TestClient(app)


def candles(n=100, slope=0.4):
    now = datetime.now(timezone.utc)
    result = []
    previous = 100.0
    for i in range(n):
        close = 100 + slope * i + 0.2 * ((i % 5) - 2)
        opening = previous
        result.append({
            "open": opening,
            "high": max(opening, close) + 0.5,
            "low": min(opening, close) - 0.5,
            "close": close,
            "volume": 1000 + i,
            "timestamp": (now - timedelta(days=n - i)).isoformat(),
        })
        previous = close
    return result


def payload(**changes):
    data = {
        "symbol": "TEST",
        "asset_class": "EQUITY",
        "timeframe": "1d",
        "source": "user_provided",
        "strategy": "momentum",
        "initial_capital": 100000,
        "risk_percent": 1,
        "max_position_percent": 20,
        "transaction_cost_bps": 10,
        "slippage_bps": 15,
        "bars": candles(),
        "scenarios": [
            {"name": "Higher execution costs", "transaction_cost_bps": 40, "slippage_bps": 45},
            {"name": "Half risk budget", "risk_percent": 0.5},
        ],
    }
    data.update(changes)
    return data


def test_sensitivity_is_deterministic_and_matches_baseline_backtest():
    request = payload()
    first = run_execution_sensitivity(request)
    assert first == run_execution_sensitivity(request)
    baseline_input = {key: value for key, value in request.items() if key != "scenarios"}
    expected = run_backtest(baseline_input)
    assert first["status"] == "EXECUTION_SENSITIVITY_RESEARCH"
    assert first["baseline"]["metrics"]["net_pnl"] == expected["metrics"]["net_pnl"]
    assert len(first["scenarios"]) == 2
    assert first["scenarios"][0]["delta_vs_baseline"]["total_costs"] > 0


def test_higher_cost_scenario_does_not_improve_net_pnl():
    result = run_execution_sensitivity(payload())
    baseline = result["baseline"]["metrics"]
    stressed = result["scenarios"][0]["metrics"]
    assert stressed["total_costs"] > baseline["total_costs"]
    assert stressed["net_pnl"] <= baseline["net_pnl"]


def test_sensitivity_reports_scenario_parameter_and_metric_deltas():
    result = run_execution_sensitivity(payload())
    conservative = result["scenarios"][1]
    assert conservative["parameters"]["risk_percent"] == 0.5
    assert conservative["delta_vs_baseline"]["trade_count"] == 0
    assert "return_percentage_points" in conservative["delta_vs_baseline"]


def test_sensitivity_rejects_duplicate_names_and_empty_overrides():
    duplicate = payload(scenarios=[
        {"name": "same", "risk_percent": 0.5},
        {"name": " SAME ", "slippage_bps": 20},
    ])
    with pytest.raises(ValueError, match="unique"):
        run_execution_sensitivity(duplicate)
    empty = payload(scenarios=[{"name": "empty"}])
    with pytest.raises(ValueError, match="at least one"):
        run_execution_sensitivity(empty)


def test_sensitivity_rejects_unknown_fields_and_too_many_scenarios():
    unknown = payload(scenarios=[{"name": "bad", "provider_key": "secret"}])
    with pytest.raises(ValueError, match="unsupported override"):
        run_execution_sensitivity(unknown)
    too_many = payload(scenarios=[{"name": f"case-{i}", "risk_percent": 0.5} for i in range(7)])
    with pytest.raises(ValueError, match="between 1 and 6"):
        run_execution_sensitivity(too_many)


def test_sensitivity_reuses_backtest_setting_validation():
    invalid = payload(scenarios=[{"name": "bad risk", "risk_percent": 3}])
    with pytest.raises(ValueError, match="Risk percent"):
        run_execution_sensitivity(invalid)


def test_sensitivity_api_returns_baseline_and_scenario_deltas():
    response = client.post("/api/v1/trading-intelligence/execution-sensitivity", json=payload())
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "EXECUTION_SENSITIVITY_RESEARCH"
    assert body["baseline"]["metrics"]["total_trades"] >= 0
    assert len(body["scenarios"]) == 2
    assert body["data_source"] == "USER_PROVIDED"


def test_sensitivity_api_rejects_extra_fields_and_invalid_scenario_bounds():
    extra = payload()
    extra["scenarios"][0]["provider_key"] = "must not be accepted"
    assert client.post("/api/v1/trading-intelligence/execution-sensitivity", json=extra).status_code == 422
    invalid = payload(scenarios=[{"name": "bad", "slippage_bps": 5001}])
    assert client.post("/api/v1/trading-intelligence/execution-sensitivity", json=invalid).status_code == 422
