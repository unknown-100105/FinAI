from trading_intelligence.attribution import summarize_trade_attribution


def test_attribution_reports_expectancy_and_profit_factor_by_group():
    trades = [
        {"symbol": "ABC", "strategy": "trend", "side": "LONG", "gross_pnl": 120, "trade_costs": 20, "net_pnl": 100},
        {"symbol": "ABC", "strategy": "trend", "side": "LONG", "gross_pnl": -50, "trade_costs": 10, "net_pnl": -60},
        {"symbol": "XYZ", "strategy": "mean_reversion", "side": "SHORT", "gross_pnl": 30, "trade_costs": 5, "net_pnl": 25},
    ]
    result = summarize_trade_attribution(trades, "symbol")
    assert result["expectancy_per_trade"] == 21.6667
    abc = next(group for group in result["groups"] if group["group"] == "ABC")
    assert abc["expectancy_per_trade"] == 20
    assert abc["average_win"] == 100
    assert abc["average_loss"] == -60
    assert abc["gross_profit_factor"] == 2.4


def test_attribution_marks_profit_factor_undefined_without_gross_losses():
    trades = [
        {"symbol": "ABC", "strategy": "trend", "side": "LONG", "gross_pnl": 10, "trade_costs": 1, "net_pnl": 9},
    ]
    group = summarize_trade_attribution(trades)["groups"][0]
    assert group["gross_profit_factor"] == "UNDEFINED_NO_GROSS_LOSSES"
    assert group["average_loss"] is None
