import pytest

from trading_intelligence.attribution import summarize_trade_attribution


def trades():
    return [
        {"symbol": "ABC", "strategy": "momentum", "side": "LONG", "gross_pnl": 120, "trade_costs": 20, "net_pnl": 100},
        {"symbol": "ABC", "strategy": "mean_reversion", "side": "SHORT", "gross_pnl": -30, "trade_costs": 5, "net_pnl": -35},
        {"symbol": "XYZ", "strategy": "momentum", "side": "LONG", "gross_pnl": 60, "trade_costs": 10, "net_pnl": 50},
    ]


def test_symbol_attribution_reconciles_to_portfolio_totals():
    result = summarize_trade_attribution(trades())
    assert result["status"] == "ATTRIBUTED"
    assert result["trade_count"] == 3
    assert (result["gross_pnl"], result["costs"], result["net_pnl"]) == (150, 35, 115)
    assert sum(row["net_pnl"] for row in result["groups"]) == 115
    assert [row["group"] for row in result["groups"]] == ["ABC", "XYZ"]


def test_strategy_and_side_groupings_are_supported():
    assert len(summarize_trade_attribution(trades(), "strategy")["groups"]) == 2
    assert len(summarize_trade_attribution(trades(), "side")["groups"]) == 2


def test_contribution_is_undefined_when_total_net_is_zero():
    sample = [
        {"symbol": "A", "gross_pnl": 10, "trade_costs": 0, "net_pnl": 10},
        {"symbol": "B", "gross_pnl": -10, "trade_costs": 0, "net_pnl": -10},
    ]
    result = summarize_trade_attribution(sample)
    assert all(row["contribution_percent"] is None for row in result["groups"])


@pytest.mark.parametrize("bad", [
    [{"symbol": "A", "gross_pnl": 10, "trade_costs": 2, "net_pnl": 9}],
    [{"symbol": "A", "gross_pnl": 10, "trade_costs": -1, "net_pnl": 11}],
    [{"symbol": "A", "gross_pnl": float("nan"), "trade_costs": 0, "net_pnl": 0}],
    [{"symbol": "", "gross_pnl": 1, "trade_costs": 0, "net_pnl": 1}],
    [{"symbol": "A", "gross_pnl": True, "trade_costs": 0, "net_pnl": 1}],
])
def test_invalid_or_non_reconciling_trade_records_fail_closed(bad):
    with pytest.raises(ValueError):
        summarize_trade_attribution(bad)


def test_group_field_is_allowlisted():
    with pytest.raises(ValueError, match="group_by"):
        summarize_trade_attribution(trades(), "account_id")


def test_backtest_api_exposes_symbol_strategy_and_side_attribution(monkeypatch):
    from types import SimpleNamespace
    from app import trading_intelligence_api as api

    monkeypatch.setattr(api, "run_backtest", lambda payload: {
        "status": "BACKTESTED", "symbol": "ABC", "strategy": "momentum",
        "trades": [
            {"side": "LONG", "gross_pnl": 108, "trade_costs": 8, "net_pnl": 100},
            {"side": "SHORT", "gross_pnl": -22, "trade_costs": 3, "net_pnl": -25},
        ],
    })

    class Payload:
        symbol = "ABC"
        strategy = "momentum"

        def model_dump(self):
            return {"symbol": self.symbol, "strategy": self.strategy}

    result = api.backtest(Payload())
    attribution = result["realized_attribution"]
    assert attribution["by_symbol"]["net_pnl"] == 75
    assert attribution["by_strategy"]["groups"][0]["group"] == "MOMENTUM"
    assert {row["group"] for row in attribution["by_side"]["groups"]} == {"LONG", "SHORT"}
    assert attribution["gross_basis"].startswith("Reconstructed pre-cost gross P&L")


def test_portfolio_profit_factors_are_net_of_recorded_costs():
    result = summarize_trade_attribution(trades())
    assert result["gross_profit_factor"] == pytest.approx(180 / 30)
    assert result["net_profit_factor"] == pytest.approx(150 / 35)


def test_portfolio_profit_factor_undefined_states_are_explicit():
    no_losses = [{"symbol": "A", "gross_pnl": 10, "trade_costs": 1, "net_pnl": 9}]
    flat = [{"symbol": "A", "gross_pnl": 0, "trade_costs": 0, "net_pnl": 0}]
    assert summarize_trade_attribution(no_losses)["net_profit_factor"] == "UNDEFINED_NO_NET_LOSSES"
    assert summarize_trade_attribution(flat)["net_profit_factor"] is None

def test_group_profit_factors_preserve_precision():
    sample = [
        {"symbol": "A", "gross_pnl": 10, "trade_costs": 1, "net_pnl": 9},
        {"symbol": "A", "gross_pnl": -3, "trade_costs": 1, "net_pnl": -4},
    ]
    result = summarize_trade_attribution(sample)
    group = result["groups"][0]
    assert group["gross_profit_factor"] == pytest.approx(10 / 3, abs=1e-8)
    assert group["net_profit_factor"] == pytest.approx(9 / 4, abs=1e-8)

def test_breakeven_trades_are_reported_without_counting_as_wins_or_losses():
    sample = [
        {"symbol": "A", "gross_pnl": 5, "trade_costs": 5, "net_pnl": 0},
        {"symbol": "A", "gross_pnl": 8, "trade_costs": 3, "net_pnl": 5},
        {"symbol": "B", "gross_pnl": -4, "trade_costs": 1, "net_pnl": -5},
    ]
    result = summarize_trade_attribution(sample)
    assert result["wins"] == 1
    assert result["losses"] == 1
    assert result["breakeven_trades"] == 1
    assert result["breakeven_rate_percent"] == pytest.approx(100 / 3)
    groups = {row["group"]: row for row in result["groups"]}
    assert groups["A"]["breakeven_trades"] == 1
    assert groups["A"]["breakeven_rate_percent"] == 50
    assert groups["B"]["breakeven_trades"] == 0
    assert groups["B"]["breakeven_rate_percent"] == 0


def test_empty_attribution_reports_null_breakeven_rate():
    result = summarize_trade_attribution([])
    assert result["breakeven_trades"] == 0
    assert result["breakeven_rate_percent"] is None
    assert result["groups"] == []


def test_realized_path_drawdown_and_loss_streak_follow_input_order():
    sample = [
        {"symbol": "A", "gross_pnl": 100, "trade_costs": 0, "net_pnl": 100},
        {"symbol": "A", "gross_pnl": -30, "trade_costs": 0, "net_pnl": -30},
        {"symbol": "A", "gross_pnl": -40, "trade_costs": 0, "net_pnl": -40},
        {"symbol": "A", "gross_pnl": 10, "trade_costs": 0, "net_pnl": 10},
    ]
    result = summarize_trade_attribution(sample)
    assert result["realized_pnl_path_drawdown"] == 70
    assert result["maximum_consecutive_net_losses"] == 2
    assert result["ending_cumulative_realized_pnl"] == 40
    assert result["path_order_basis"] == "INPUT_SEQUENCE"


def test_realized_path_diagnostics_are_zero_for_empty_and_non_loss_samples():
    assert summarize_trade_attribution([])["realized_pnl_path_drawdown"] == 0
    assert summarize_trade_attribution([])["maximum_consecutive_net_losses"] == 0
    sample = [{"symbol": "A", "gross_pnl": 5, "trade_costs": 0, "net_pnl": 5}]
    result = summarize_trade_attribution(sample)
    assert result["realized_pnl_path_drawdown"] == 0
    assert result["maximum_consecutive_net_losses"] == 0


def test_group_path_diagnostics_are_computed_within_each_group():
    sample = [
        {"symbol": "A", "gross_pnl": 100, "trade_costs": 0, "net_pnl": 100},
        {"symbol": "B", "gross_pnl": -20, "trade_costs": 0, "net_pnl": -20},
        {"symbol": "A", "gross_pnl": -30, "trade_costs": 0, "net_pnl": -30},
        {"symbol": "B", "gross_pnl": -10, "trade_costs": 0, "net_pnl": -10},
        {"symbol": "A", "gross_pnl": 5, "trade_costs": 0, "net_pnl": 5},
    ]
    result = summarize_trade_attribution(sample)
    groups = {row["group"]: row for row in result["groups"]}
    assert groups["A"]["realized_pnl_path_drawdown"] == 30
    assert groups["A"]["maximum_consecutive_net_losses"] == 1
    assert groups["A"]["ending_cumulative_realized_pnl"] == 75
    assert groups["B"]["realized_pnl_path_drawdown"] == 30
    assert groups["B"]["maximum_consecutive_net_losses"] == 2
    assert groups["B"]["ending_cumulative_realized_pnl"] == -30
    assert all(row["path_order_basis"] == "INPUT_SEQUENCE" for row in groups.values())


def test_finite_trade_values_that_overflow_group_aggregates_are_rejected():
    sample = [
        {"symbol": "A", "gross_pnl": 1e308, "trade_costs": 0, "net_pnl": 1e308},
        {"symbol": "A", "gross_pnl": 1e308, "trade_costs": 0, "net_pnl": 1e308},
    ]
    with pytest.raises(ValueError, match="aggregate exceeds"):
        summarize_trade_attribution(sample)


def test_finite_trade_values_that_overflow_realized_path_are_rejected():
    sample = [
        {"symbol": "A", "gross_pnl": 1e308, "trade_costs": 0, "net_pnl": 1e308},
        {"symbol": "B", "gross_pnl": 1e308, "trade_costs": 0, "net_pnl": 1e308},
    ]
    with pytest.raises(ValueError, match="Portfolio gross P&L"):
        summarize_trade_attribution(sample)



def test_finite_trade_values_that_overflow_profit_factor_ratio_are_rejected():
    sample = [
        {"symbol": "A", "gross_pnl": 1e308, "trade_costs": 0, "net_pnl": 1e308},
        {"symbol": "B", "gross_pnl": -5e-324, "trade_costs": 0, "net_pnl": -5e-324},
    ]
    with pytest.raises(ValueError, match="profit factor ratio exceeds"):
        summarize_trade_attribution(sample)
