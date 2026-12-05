"""Regression invariants for shared caller-supplied initial-margin sizing."""

from trading_intelligence.risk_budget import allocate_portfolio_risk


def _candidate(symbol: str, edge: float) -> dict:
    return {
        "symbol": symbol,
        "side": "LONG",
        "entry_price": 100,
        "stop_price": 90,
        "expected_edge_bps": edge,
        "estimated_cost_bps": 0,
        "confidence": 0.8,
        "initial_margin_per_unit": 100,
        "quantity_step": 1,
    }


def test_shared_margin_budget_is_consumed_once_in_ranked_order() -> None:
    result = allocate_portfolio_risk(
        {
            "account_equity": 100_000,
            "portfolio_risk_percent": 2,
            "open_risk_amount": 0,
            "available_margin_amount": 150,
            "candidates": [
                _candidate("AAA", 30),
                _candidate("BBB", 20),
            ],
        }
    )

    first, second = result["allocations"]
    assert first["symbol"] == "AAA"
    assert first["decision"] == "PAPER_SIZING_CANDIDATE"
    assert first["units"] == 1
    assert first["estimated_initial_margin"] == 100
    assert second["symbol"] == "BBB"
    assert second["decision"] == "NO_TRADE"
    assert second["reason"] == "AVAILABLE_MARGIN_EXHAUSTED"
    assert result["available_margin_budget"] == 150
    assert result["remaining_margin_budget"] == 50
    assert sum(
        row["estimated_initial_margin"] or 0
        for row in result["allocations"]
    ) <= result["available_margin_budget"]


def test_margin_budget_does_not_round_quantity_up_to_fit() -> None:
    result = allocate_portfolio_risk(
        {
            "account_equity": 100_000,
            "portfolio_risk_percent": 2,
            "open_risk_amount": 0,
            "available_margin_amount": 99.99,
            "candidates": [_candidate("AAA", 30)],
        }
    )

    allocation = result["allocations"][0]
    assert allocation["decision"] == "NO_TRADE"
    assert allocation["reason"] == "AVAILABLE_MARGIN_EXHAUSTED"
    assert allocation["units"] == 0
    assert allocation["estimated_initial_margin"] == 0
    assert result["remaining_margin_budget"] == 99.99
