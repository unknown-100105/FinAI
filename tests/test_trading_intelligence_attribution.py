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
