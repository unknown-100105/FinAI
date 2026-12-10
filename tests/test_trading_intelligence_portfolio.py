from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.trading_intelligence_api import router as trading_intelligence_router
from trading_intelligence.portfolio_backtest import run_portfolio_backtest

# Keep endpoint tests isolated from app.main's process-local mutating-request limiter.
isolated_app = FastAPI()
isolated_app.include_router(trading_intelligence_router)
client = TestClient(isolated_app)


def bars(n=80, slope=0.4, start=None):
    origin = start or datetime(2026, 1, 1, tzinfo=timezone.utc)
    result = []
    previous = 100.0
    for index in range(n):
        close = 100 + slope * index + 0.2 * ((index % 5) - 2)
        opening = previous
        result.append({
            "open": opening,
            "high": max(opening, close) + 0.5,
            "low": min(opening, close) - 0.5,
            "close": close,
            "volume": 1000 + index,
            "timestamp": (origin + timedelta(days=index)).isoformat(),
        })
        previous = close
    return result


def payload(**changes):
    data = {
        "timeframe": "1d",
        "source": "user_provided",
        "strategy": "momentum",
        "initial_capital": 100000,
        "risk_percent": 1,
        "max_position_percent": 20,
        "transaction_cost_bps": 10,
        "slippage_bps": 15,
        "instruments": [
            {"symbol": "ALPHA", "asset_class": "EQUITY", "bars": bars(slope=0.4)},
            {"symbol": "BETA", "asset_class": "ETF", "bars": bars(slope=-0.4)},
        ],
    }
    data.update(changes)
    return data


def test_portfolio_backtest_is_deterministic_and_aggregates_sleeves():
    request = payload()
    first = run_portfolio_backtest(request)
    assert first == run_portfolio_backtest(request)
    assert first["status"] == "PORTFOLIO_BACKTESTED_RESEARCH"
    assert first["instrument_count"] == 2
    assert sum(item["allocated_capital"] for item in first["per_instrument"]) == 100000
    assert len(first["equity_curve"]) == 80
    assert first["equity_curve"][0]["equity"] == 100000
    assert first["ending_equity"] == sum(item["ending_equity"] for item in first["per_instrument"])
    assert first["metrics"]["net_pnl"] == round(first["ending_equity"] - 100000, 2)


def test_portfolio_backtest_uses_equal_fixed_capital_sleeves():
    result = run_portfolio_backtest(payload(
        initial_capital=100001,
        instruments=[
            {"symbol": "A", "asset_class": "EQUITY", "bars": bars()},
            {"symbol": "B", "asset_class": "ETF", "bars": bars(slope=0.2)},
            {"symbol": "C", "asset_class": "INDEX", "bars": bars(slope=-0.2)},
        ],
    ))
    assert [item["allocated_capital"] for item in result["per_instrument"]] == [33333.67, 33333.67, 33333.66]
    assert sum(item["allocation_percent"] for item in result["per_instrument"]) == pytest.approx(100.0)



def test_portfolio_backtest_normalizes_initial_capital_to_cents():
    result = run_portfolio_backtest(payload(initial_capital=100000.001))
    assert result["initial_capital"] == 100000.0
    assert sum(item["allocated_capital"] for item in result["per_instrument"]) == 100000.0


def test_portfolio_backtest_rejects_timestamp_misalignment():
    misaligned = bars()
    misaligned[-1]["timestamp"] = (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=81)).isoformat()
    request = payload(instruments=[
        {"symbol": "ALPHA", "asset_class": "EQUITY", "bars": bars()},
        {"symbol": "BETA", "asset_class": "ETF", "bars": misaligned},
    ])
    with pytest.raises(ValueError, match="identical chronological timestamps"):
        run_portfolio_backtest(request)


def test_portfolio_backtest_rejects_duplicate_symbols_case_insensitively():
    request = payload(instruments=[
        {"symbol": "alpha", "asset_class": "EQUITY", "bars": bars()},
        {"symbol": "ALPHA", "asset_class": "ETF", "bars": bars()},
    ])
    with pytest.raises(ValueError, match="unique"):
        run_portfolio_backtest(request)


def test_portfolio_backtest_rejects_derivatives_without_contract_engine():
    request = payload()
    request["instruments"][1]["asset_class"] = "OPTIONS"
    with pytest.raises(ValueError, match="contract-specific"):
        run_portfolio_backtest(request)


def test_portfolio_backtest_rejects_invalid_instrument_count_and_total_bars():
    with pytest.raises(ValueError, match="between 2 and 8"):
        run_portfolio_backtest(payload(instruments=[payload()["instruments"][0]]))
    instruments = [
        {"symbol": f"S{i}", "asset_class": "EQUITY", "bars": bars(n=1001)}
        for i in range(8)
    ]
    with pytest.raises(ValueError, match="8000 total candles"):
        run_portfolio_backtest(payload(instruments=instruments))


def test_portfolio_backtest_reports_trade_attribution_and_research_boundaries():
    result = run_portfolio_backtest(payload())
    assert result["trades"]
    assert all("symbol" in trade and "asset_class" in trade for trade in result["trades"])
    assert result["allocation_method"] == "EQUAL_FIXED_CAPITAL_SLEEVES"
    assert "not a shared-cash execution simulator" in result["disclaimer"]
    assert "borrow, locate, collateral, margin" in " ".join(result["assumptions"])


def test_portfolio_backtest_api_returns_aggregated_metrics():
    response = client.post("/api/v1/trading-intelligence/portfolio-backtest", json=payload())
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "PORTFOLIO_BACKTESTED_RESEARCH"
    assert body["metrics"]["total_trades"] == len(body["trades"])
    assert len(body["per_instrument"]) == 2
    assert body["data_source"] == "USER_PROVIDED"
    attribution = body["realized_attribution"]
    assert attribution["by_symbol"]["trade_count"] == len(body["trades"])
    assert attribution["by_strategy"]["groups"][0]["group"] == "MOMENTUM"
    assert attribution["by_side"]["trade_count"] == len(body["trades"])
    # Closed-trade records are rounded to currency precision individually;
    # the portfolio equity curve accumulates unrounded fills before its final
    # rounding, so aggregate totals can differ by a few cents.
    assert abs(attribution["by_symbol"]["net_pnl"] - body["metrics"]["net_pnl"]) <= 0.02


def test_portfolio_backtest_api_rejects_extra_fields_and_derivatives():
    extra = payload()
    extra["provider_api_key"] = "must not be accepted"
    assert client.post("/api/v1/trading-intelligence/portfolio-backtest", json=extra).status_code == 422
    derivative = payload()
    derivative["instruments"][0]["asset_class"] = "FUTURES"
    assert client.post("/api/v1/trading-intelligence/portfolio-backtest", json=derivative).status_code == 422


def test_portfolio_backtest_api_rejects_misaligned_timestamps():
    request = payload()
    request["instruments"][1]["bars"][-1]["timestamp"] = (
        datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=82)
    ).isoformat()
    response = client.post("/api/v1/trading-intelligence/portfolio-backtest", json=request)
    assert response.status_code == 422
