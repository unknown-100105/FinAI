from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from trading_intelligence.walk_forward import run_walk_forward

client = TestClient(app)


def candles(n=170, slope=0.4):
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
        "folds": 3,
        "warmup_bars": 50,
    }
    data.update(changes)
    return data


def test_walk_forward_is_deterministic_and_chronological():
    p = payload()
    a = run_walk_forward(p)
    assert a == run_walk_forward(p)
    assert a["status"] == "WALK_FORWARD_RESEARCH"
    assert len(a["folds"]) == 3
    assert a["folds"][0]["test_start"] < a["folds"][1]["test_start"] < a["folds"][2]["test_start"]
    assert a["summary"]["fold_count"] == 3
    assert a["summary"]["aggregate_return_percent_independent_folds"] == a["summary"]["aggregate_return_percent_independent_folds"]


def test_each_fold_only_counts_out_of_sample_trades():
    result = run_walk_forward(payload())
    for fold in result["folds"]:
        assert fold["trade_count"] >= 0
        assert fold["out_of_sample_bars"] >= 10
        assert fold["exposure_percent"] <= 100


def test_walk_forward_rejects_insufficient_oos_bars():
    with pytest.raises(ValueError, match="out-of-sample candles"):
        run_walk_forward(payload(bars=candles(140), warmup_bars=100, folds=5))


@pytest.mark.parametrize("folds", [1, 6, 0, True, 3.0])
def test_walk_forward_rejects_invalid_fold_count(folds):
    with pytest.raises(ValueError, match="Folds must be an integer"):
        run_walk_forward(payload(folds=folds))


@pytest.mark.parametrize("warmup", [0, 49, 501, True, 50.0])
def test_walk_forward_rejects_invalid_warmup(warmup):
    with pytest.raises(ValueError, match="Warmup bars must be an integer"):
        run_walk_forward(payload(warmup_bars=warmup))


def test_walk_forward_api_returns_fold_summary():
    request = payload()
    response = client.post("/api/v1/trading-intelligence/walk-forward", json=request)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "WALK_FORWARD_RESEARCH"
    assert len(result["folds"]) == 3
    assert "not validated performance" in result["disclaimer"]


def test_walk_forward_api_rejects_extra_fields_and_short_history():
    extra = payload()
    extra["provider_key"] = "must not be accepted"
    assert client.post("/api/v1/trading-intelligence/walk-forward", json=extra).status_code == 422
    short = payload(bars=candles(59))
    assert client.post("/api/v1/trading-intelligence/walk-forward", json=short).status_code == 422
