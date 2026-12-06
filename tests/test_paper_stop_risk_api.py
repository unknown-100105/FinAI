from datetime import datetime, timezone

from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget


def _candidate():
    return {
        "symbol": "NEW1", "entry_price": 100, "stop_price": 95,
        "expected_edge_bps": 100, "estimated_cost_bps": 5,
        "confidence": 0.9, "observed_at": datetime.now(timezone.utc).isoformat(),
    }


def test_risk_budget_uses_aggregated_existing_position_stop_risk():
    request = PortfolioRiskBudgetRequest(
        account_equity=100_000, portfolio_risk_percent=1,
        open_risk_amount=150, max_position_percent=100,
        open_positions=[
            {"symbol": "HELD1", "quantity": 10, "average_cost": 100, "stop_price": 95, "multiplier": 1},
            {"symbol": "HELD2", "quantity": 2, "average_cost": 200, "stop_price": 190, "multiplier": 5},
        ],
        candidates=[_candidate()],
    )
    result = portfolio_risk_budget(request)
    assert result["open_stop_risk"]["complete"] is True
    assert result["open_stop_risk"]["total_stop_risk"] == "150.00"
    assert result["existing_open_risk"] == 150
    assert result["remaining_risk_budget"] <= 850


def test_risk_budget_blocks_all_candidates_when_any_open_position_is_unprotected():
    request = PortfolioRiskBudgetRequest(
        account_equity=100_000, portfolio_risk_percent=1,
        open_positions=[
            {"symbol": "HELD1", "quantity": 10, "average_cost": 100, "stop_price": 95, "multiplier": 1},
            {"symbol": "HELD2", "quantity": 2, "average_cost": 200},
        ],
        candidates=[_candidate()],
    )
    result = portfolio_risk_budget(request)
    assert result["status"] == "HALTED"
    assert result["halt_reason"] == "OPEN_POSITION_STOP_RISK_UNKNOWN"
    assert result["existing_open_risk"] is None
    assert result["new_risk_allocated"] == 0
    assert result["allocations"][0]["decision"] == "NO_TRADE"
    assert result["allocations"][0]["units"] == 0


def test_risk_budget_rejects_duplicate_existing_positions():
    import pytest
    from fastapi import HTTPException

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000, portfolio_risk_percent=1,
        open_positions=[
            {"symbol": "ABC", "quantity": 1, "average_cost": 100, "stop_price": 90, "multiplier": 1},
            {"symbol": "abc", "quantity": 1, "average_cost": 100, "stop_price": 90, "multiplier": 1},
        ],
        candidates=[_candidate()],
    )
    with pytest.raises(HTTPException) as exc:
        portfolio_risk_budget(request)
    assert exc.value.status_code == 422



def test_position_snapshot_can_replace_legacy_open_risk_input():
    request = PortfolioRiskBudgetRequest(
        account_equity=100_000, portfolio_risk_percent=1,
        open_positions=[
            {"symbol": "HELD1", "quantity": 10, "average_cost": 100, "stop_price": 95, "multiplier": 1},
        ],
        candidates=[_candidate()],
    )
    result = portfolio_risk_budget(request)
    assert result["open_stop_risk"]["complete"] is True
    assert result["open_stop_risk"]["total_stop_risk"] == "50.00"
    assert result["existing_open_risk"] == 50


def test_incomplete_snapshot_is_returned_for_audit_when_sizing_halts():
    request = PortfolioRiskBudgetRequest(
        account_equity=100_000, portfolio_risk_percent=1,
        open_positions=[
            {"symbol": "HELD1", "quantity": 10, "average_cost": 100, "stop_price": 95, "multiplier": 1},
            {"symbol": "HELD2", "quantity": 2, "average_cost": 200},
        ],
        candidates=[_candidate()],
    )
    result = portfolio_risk_budget(request)
    assert result["open_stop_risk"]["complete"] is False
    assert result["open_stop_risk"]["total_stop_risk"] is None
    assert result["open_stop_risk"]["unprotected_symbols"] == ["HELD2"]


def test_risk_budget_rejects_conflicting_aggregate_and_position_snapshot():
    import pytest
    from fastapi import HTTPException

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000, portfolio_risk_percent=1,
        open_risk_amount=999,
        open_positions=[
            {"symbol": "HELD1", "quantity": 10, "average_cost": 100, "stop_price": 95, "multiplier": 1},
        ],
        candidates=[_candidate()],
    )
    with pytest.raises(HTTPException) as exc:
        portfolio_risk_budget(request)
    assert exc.value.status_code == 422
    assert "does not match" in exc.value.detail
