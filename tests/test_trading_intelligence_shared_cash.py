from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.trading_intelligence_api import router as trading_intelligence_router
from trading_intelligence.shared_cash_portfolio import run_shared_cash_portfolio_backtest

isolated_app = FastAPI()
isolated_app.include_router(trading_intelligence_router)
client = TestClient(isolated_app)


def bars(n=100, slope=0.8, start=None):
    origin = start or datetime(2026, 1, 1, tzinfo=timezone.utc)
    result, previous = [], 100.0
    for index in range(n):
        close = 100 + slope * index + 0.2 * ((index % 5) - 2)
        opening = previous
        result.append({
            "open": opening, "high": max(opening, close) + 0.5,
            "low": min(opening, close) - 0.5, "close": close,
            "volume": 1000 + index,
            "timestamp": (origin + timedelta(days=index)).isoformat(),
        })
        previous = close
    return result


def payload(**changes):
    data = {
        "timeframe": "1d", "source": "user_provided", "strategy": "momentum",
        "initial_capital": 100000, "risk_percent": 2, "max_position_percent": 100,
        "max_portfolio_exposure_percent": 10, "transaction_cost_bps": 10, "slippage_bps": 15,
        "instruments": [
            {"symbol": "ALPHA", "asset_class": "EQUITY", "bars": bars(slope=0.8)},
            {"symbol": "BETA", "asset_class": "ETF", "bars": bars(slope=0.7)},
        ],
    }
    data.update(changes)
    return data


def test_shared_cash_backtest_is_deterministic_and_uses_one_account():
    request = payload()
    result = run_shared_cash_portfolio_backtest(request)
    assert result == run_shared_cash_portfolio_backtest(request)
    assert result["status"] == "SHARED_CASH_PORTFOLIO_BACKTEST_RESEARCH"
    assert result["allocation_method"] == "SHARED_CASH_LONG_ONLY"
    assert result["initial_capital"] == 100000
    assert result["ending_equity"] == result["cash_balance"]
    assert result["metrics"]["net_pnl"] == pytest.approx(result["ending_equity"] - 100000, abs=0.01)
    assert len(result["equity_curve"]) == 100
    assert result["equity_curve"][0]["equity"] == 100000
    assert all(trade["side"] == "LONG" for trade in result["trades"])
    assert all(trade["risk_budget"] == pytest.approx(trade["quantity"] * trade["risk_distance"], abs=0.02) for trade in result["trades"])


def test_shared_cash_respects_pro_rata_exposure_and_cash_constraints():
    result = run_shared_cash_portfolio_backtest(payload())
    assert result["trades"]
    assert result["metrics"]["max_exposure_percent"] > 0
    # Entry-time cap is 10%; mark-to-market may drift between bars.
    assert result["metrics"]["max_exposure_percent"] <= 10.6
    assert all(point["cash_balance"] >= -0.01 for point in result["equity_curve"])
    assert all(point["gross_exposure_percent"] <= 10.6 for point in result["equity_curve"])


def test_simultaneous_entries_share_aggregate_stop_risk_budget():
    result = run_shared_cash_portfolio_backtest(payload(max_portfolio_exposure_percent=100))
    entries = {}
    for trade in result["trades"]:
        entries.setdefault(trade["entry_timestamp"], []).append(trade)
    simultaneous = [group for group in entries.values() if len(group) > 1]
    assert simultaneous
    for group in simultaneous:
        equity_at_entry = max(trade["entry_equity"] for trade in group)
        assert sum(trade["risk_budget"] for trade in group) <= equity_at_entry * 0.02 + 0.03


def test_short_signals_are_blocked_instead_of_using_unmodeled_margin():
    result = run_shared_cash_portfolio_backtest(payload(instruments=[
        {"symbol": "DOWN1", "asset_class": "EQUITY", "bars": bars(slope=-0.8)},
        {"symbol": "DOWN2", "asset_class": "ETF", "bars": bars(slope=-0.7)},
    ]))
    assert result["metrics"]["blocked_short_signals"] > 0
    assert result["trades"] == []
    assert all(item["side"] == "SHORT" for item in result["blocked_entries"])


def test_shared_cash_rejects_misaligned_timestamps_and_duplicate_symbols():
    misaligned = bars()
    misaligned[-1]["timestamp"] = (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=101)).isoformat()
    with pytest.raises(ValueError, match="identical chronological timestamps"):
        run_shared_cash_portfolio_backtest(payload(instruments=[
            {"symbol": "A", "asset_class": "EQUITY", "bars": bars()},
            {"symbol": "B", "asset_class": "ETF", "bars": misaligned},
        ]))
    with pytest.raises(ValueError, match="unique"):
        run_shared_cash_portfolio_backtest(payload(instruments=[
            {"symbol": "same", "asset_class": "EQUITY", "bars": bars()},
            {"symbol": "SAME", "asset_class": "ETF", "bars": bars()},
        ]))


def test_shared_cash_rejects_derivatives_and_invalid_exposure_limits():
    with pytest.raises(ValueError, match="contract-specific"):
        run_shared_cash_portfolio_backtest(payload(instruments=[
            {"symbol": "A", "asset_class": "EQUITY", "bars": bars()},
            {"symbol": "OPT", "asset_class": "OPTIONS", "bars": bars()},
        ]))
    with pytest.raises(ValueError, match="portfolio exposure"):
        run_shared_cash_portfolio_backtest(payload(max_portfolio_exposure_percent=101))
    with pytest.raises(ValueError, match="portfolio exposure"):
        run_shared_cash_portfolio_backtest(payload(max_portfolio_exposure_percent=0))


def test_shared_cash_reports_per_instrument_attribution_and_costs():
    result = run_shared_cash_portfolio_backtest(payload())
    assert len(result["per_instrument"]) == 2
    assert sum(item["realized_net_pnl"] for item in result["per_instrument"]) == pytest.approx(
        result["metrics"]["net_pnl"], abs=0.02
    )
    assert result["metrics"]["total_costs"] >= 0
    assert result["metrics"]["equal_weight_buy_hold_return_percent"] is not None




def test_shared_cash_api_returns_realized_attribution_by_symbol_strategy_and_side():
    response = client.post(
        "/api/v1/trading-intelligence/shared-cash-backtest",
        json=payload(max_portfolio_exposure_percent=100),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    attribution = body["realized_attribution"]
    assert attribution["by_symbol"]["trade_count"] == len(body["trades"])
    assert attribution["by_strategy"]["groups"][0]["group"] == "MOMENTUM"
    assert attribution["by_side"]["trade_count"] == len(body["trades"])
    assert {item["group"] for item in attribution["by_symbol"]["groups"]} == {
        trade["symbol"] for trade in body["trades"]
    }
    assert attribution["gross_basis"].startswith("Reconstructed pre-cost gross P&L")
    # Closed-trade currency rounding can differ slightly from the engine's
    # full-precision cash ledger. The difference is explicit and bounded here.
    assert abs(
        attribution["by_symbol"]["net_pnl"] - body["metrics"]["net_pnl"]
    ) <= 0.02


def test_shared_cash_api_and_strict_request_schema():
    request = payload()
    response = client.post("/api/v1/trading-intelligence/shared-cash-backtest", json=request)
    assert response.status_code == 200, response.text
    assert response.json()["allocation_method"] == "SHARED_CASH_LONG_ONLY"
    assert response.json()["metrics"]["max_exposure_percent"] <= 10.6
    request["provider_api_key"] = "must not be accepted"
    assert client.post("/api/v1/trading-intelligence/shared-cash-backtest", json=request).status_code == 422


def test_shared_cash_api_validates_portfolio_exposure_limit():
    response = client.post(
        "/api/v1/trading-intelligence/shared-cash-backtest",
        json=payload(max_portfolio_exposure_percent=101),
    )
    assert response.status_code == 422



def test_shared_cash_reports_symmetric_correlation_and_bounded_concentration():
    result = run_shared_cash_portfolio_backtest(payload(max_portfolio_exposure_percent=100))
    matrix = {row["symbol"]: row["correlations"] for row in result["correlation_matrix"]}
    assert result["correlation_sample_bars"] == 99
    assert set(matrix) == {"ALPHA", "BETA"}
    assert matrix["ALPHA"]["ALPHA"] == 1.0
    assert matrix["BETA"]["BETA"] == 1.0
    assert matrix["ALPHA"]["BETA"] == pytest.approx(matrix["BETA"]["ALPHA"], abs=0.0001)
    assert -1.0 <= matrix["ALPHA"]["BETA"] <= 1.0
    assert 0.0 <= result["metrics"]["average_concentration_hhi"] <= 1.0
    assert 0.0 <= result["metrics"]["max_concentration_hhi"] <= 1.0
    assert result["metrics"]["max_single_symbol_exposure_percent"] >= 0.0



def test_drawdown_guard_is_disabled_by_default_and_zero_is_parity():
    default = run_shared_cash_portfolio_backtest(payload())
    explicit = run_shared_cash_portfolio_backtest(payload(max_drawdown_percent=0))
    assert default == explicit
    assert default["risk_controls"]["status"] == "DISABLED"
    assert default["risk_controls"]["enabled"] is False
    assert default["metrics"]["drawdown_guard_triggered"] is False


def test_drawdown_guard_flattens_open_positions_at_next_available_open():
    result = run_shared_cash_portfolio_backtest(payload(
        max_portfolio_exposure_percent=100,
        transaction_cost_bps=5000,
        slippage_bps=0,
        max_drawdown_percent=0.1,
    ))
    controls = result["risk_controls"]
    assert controls["status"] == "TRIGGERED"
    assert controls["trigger_timestamp"] is not None
    assert controls["flattened_timestamp"] is not None
    assert controls["flattening_method"] == "NEXT_AVAILABLE_BAR_OPEN"
    guarded = [trade for trade in result["trades"] if trade["exit_reason"] == "PORTFOLIO_DRAWDOWN_KILL_SWITCH"]
    assert guarded
    assert all(trade["entry_timestamp"] <= controls["trigger_timestamp"] for trade in result["trades"])
    assert all(
        point["open_positions"] == 0
        for point in result["equity_curve"]
        if point["timestamp"] >= controls["flattened_timestamp"]
    )
    assert result["metrics"]["drawdown_guard_triggered"] is True


def test_drawdown_guard_can_remain_armed_without_triggering():
    result = run_shared_cash_portfolio_backtest(payload(max_drawdown_percent=50))
    assert result["risk_controls"]["status"] == "ARMED"
    assert result["risk_controls"]["trigger_timestamp"] is None
    assert result["metrics"]["drawdown_guard_triggered"] is False


def test_drawdown_guard_rejects_nonfinite_and_out_of_range_values():
    with pytest.raises(ValueError, match="finite"):
        run_shared_cash_portfolio_backtest(payload(max_drawdown_percent=float("nan")))
    with pytest.raises(ValueError, match="Maximum drawdown guard"):
        run_shared_cash_portfolio_backtest(payload(max_drawdown_percent=100.01))
    with pytest.raises(ValueError, match="Maximum drawdown guard"):
        run_shared_cash_portfolio_backtest(payload(max_drawdown_percent=-0.01))


def test_drawdown_guard_api_validates_bounds_and_reports_configuration():
    valid = client.post(
        "/api/v1/trading-intelligence/shared-cash-backtest",
        json=payload(max_drawdown_percent=5),
    )
    assert valid.status_code == 200, valid.text
    assert valid.json()["risk_controls"]["max_drawdown_percent"] == 5
    invalid = client.post(
        "/api/v1/trading-intelligence/shared-cash-backtest",
        json=payload(max_drawdown_percent=100.01),
    )
    assert invalid.status_code == 422



def test_sector_cap_limits_simultaneous_entries_for_same_sector():
    instruments = [
        {"symbol": "ALPHA", "asset_class": "EQUITY", "sector": "BANKING", "bars": bars(slope=0.8)},
        {"symbol": "BETA", "asset_class": "EQUITY", "sector": "BANKING", "bars": bars(slope=0.7)},
    ]
    result = run_shared_cash_portfolio_backtest(payload(
        instruments=instruments, max_portfolio_exposure_percent=100,
        max_sector_exposure_percent=5, correlation_penalty=0,
    ))
    first_timestamp = min(trade["entry_timestamp"] for trade in result["trades"])
    first_entries = [trade for trade in result["trades"] if trade["entry_timestamp"] == first_timestamp]
    assert len(first_entries) == 2
    assert sum(trade["entry_notional"] for trade in first_entries) <= first_entries[0]["entry_equity"] * 0.05 + 0.03
    assert all(trade["sector"] == "BANKING" for trade in first_entries)
    assert result["concentration_limits"]["sector_metadata_coverage"] == 2
    assert result["metrics"]["max_sector_exposure_percent"] <= 5.7


def test_issuer_cap_limits_simultaneous_entries_for_same_issuer():
    instruments = [
        {"symbol": "ALPHA", "asset_class": "EQUITY", "issuer": "SAME CO", "bars": bars(slope=0.8)},
        {"symbol": "BETA", "asset_class": "EQUITY", "issuer": "SAME CO", "bars": bars(slope=0.7)},
    ]
    result = run_shared_cash_portfolio_backtest(payload(
        instruments=instruments, max_portfolio_exposure_percent=100,
        max_issuer_exposure_percent=4, correlation_penalty=0,
    ))
    first_timestamp = min(trade["entry_timestamp"] for trade in result["trades"])
    first_entries = [trade for trade in result["trades"] if trade["entry_timestamp"] == first_timestamp]
    assert len(first_entries) == 2
    assert sum(trade["entry_notional"] for trade in first_entries) <= first_entries[0]["entry_equity"] * 0.04 + 0.03
    assert all(trade["issuer"] == "SAME CO" for trade in first_entries)
    assert result["concentration_limits"]["issuer_metadata_coverage"] == 2


def test_correlation_penalty_reduces_risk_for_simultaneously_correlated_candidates():
    instruments = [
        {"symbol": "ALPHA", "asset_class": "EQUITY", "bars": bars(slope=0.8)},
        {"symbol": "BETA", "asset_class": "ETF", "bars": bars(slope=0.7)},
    ]
    baseline = run_shared_cash_portfolio_backtest(payload(
        instruments=instruments, max_portfolio_exposure_percent=100, correlation_penalty=0,
    ))
    adjusted = run_shared_cash_portfolio_backtest(payload(
        instruments=instruments, max_portfolio_exposure_percent=100, correlation_penalty=1,
    ))
    baseline_timestamp = min(trade["entry_timestamp"] for trade in baseline["trades"])
    adjusted_timestamp = min(trade["entry_timestamp"] for trade in adjusted["trades"])
    baseline_entries = [trade for trade in baseline["trades"] if trade["entry_timestamp"] == baseline_timestamp]
    adjusted_entries = [trade for trade in adjusted["trades"] if trade["entry_timestamp"] == adjusted_timestamp]
    assert len(baseline_entries) == len(adjusted_entries) == 2
    assert sum(trade["risk_budget"] for trade in adjusted_entries) < sum(trade["risk_budget"] for trade in baseline_entries)
    assert all(trade["correlation_scale_factor"] < 1 for trade in adjusted_entries)
    assert adjusted["correlation_allocation"]["cutoff"] == "PRIOR_CLOSE_ONLY"


def test_correlation_allocation_is_disabled_when_penalty_is_zero():
    result = run_shared_cash_portfolio_backtest(payload(correlation_penalty=0))
    assert result["correlation_allocation"]["enabled"] is False
    assert all(trade["correlation_scale_factor"] == 1 for trade in result["trades"])


def test_entry_correlation_excludes_current_bar_close_and_future_returns():
    from trading_intelligence.shared_cash_portfolio import _entry_correlation

    left = [0.01 if index % 2 else -0.01 for index in range(60)]
    right = list(left)
    records = {"A": {"returns": left}, "B": {"returns": right}}
    baseline, sample_count = _entry_correlation(records, "A", "B", 31, 20)
    records["A"]["returns"][30:] = [0.5] * 30
    records["B"]["returns"][30:] = [-0.5] * 30
    after_future_change, future_sample_count = _entry_correlation(records, "A", "B", 31, 20)
    assert sample_count == future_sample_count == 20
    assert baseline == after_future_change == 1.0


def test_group_metadata_and_allocation_parameters_are_validated():
    with pytest.raises(ValueError, match="metadata must be at most 64"):
        run_shared_cash_portfolio_backtest(payload(instruments=[
            {"symbol": "A", "sector": "X" * 65, "bars": bars()},
            {"symbol": "B", "bars": bars()},
        ]))
    with pytest.raises(ValueError, match="sector and issuer exposure"):
        run_shared_cash_portfolio_backtest(payload(max_sector_exposure_percent=0))
    with pytest.raises(ValueError, match="sector and issuer exposure"):
        run_shared_cash_portfolio_backtest(payload(max_issuer_exposure_percent=101))
    with pytest.raises(ValueError, match="Correlation penalty"):
        run_shared_cash_portfolio_backtest(payload(correlation_penalty=1.1))
    with pytest.raises(ValueError, match="Correlation lookback"):
        run_shared_cash_portfolio_backtest(payload(correlation_lookback_bars=19))
    with pytest.raises(ValueError, match="integer"):
        run_shared_cash_portfolio_backtest(payload(correlation_lookback_bars=20.5))


def test_shared_cash_api_accepts_group_metadata_and_rejects_invalid_controls():
    request = payload(max_sector_exposure_percent=35, max_issuer_exposure_percent=15, correlation_penalty=0.5)
    request["instruments"][0]["sector"] = "BANKING"
    request["instruments"][0]["issuer"] = "ALPHA LTD"
    response = client.post("/api/v1/trading-intelligence/shared-cash-backtest", json=request)
    assert response.status_code == 200, response.text
    assert response.json()["concentration_limits"]["max_sector_exposure_percent"] == 35
    assert response.json()["concentration_limits"]["max_issuer_exposure_percent"] == 15
    invalid = payload(correlation_penalty=1.1)
    assert client.post("/api/v1/trading-intelligence/shared-cash-backtest", json=invalid).status_code == 422
    oversized = payload()
    oversized["instruments"][0]["sector"] = "S" * 65
    assert client.post("/api/v1/trading-intelligence/shared-cash-backtest", json=oversized).status_code == 422
