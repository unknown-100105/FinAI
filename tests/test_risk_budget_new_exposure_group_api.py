from datetime import datetime, timezone

from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget


def test_open_positions_snapshot_seeds_candidate_group_with_zero_exposure():
    request = PortfolioRiskBudgetRequest(
        account_equity=10_000,
        portfolio_risk_percent=1,
        max_position_percent=100,
        max_group_exposure_percent=20,
        existing_group_exposure_amounts={"TECH": 100},
        open_positions=[{
            "symbol": "OLD",
            "quantity": 1,
            "average_cost": 100,
            "stop_price": 90,
            "multiplier": 1,
            "exposure_group": "TECH",
        }],
        candidates=[{
            "symbol": "NEW",
            "entry_price": 50,
            "stop_price": 45,
            "expected_edge_bps": 100,
            "confidence": 1,
            "exposure_group": "HEALTH",
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )

    result = portfolio_risk_budget(request)
    allocation = result["allocations"][0]

    assert result["status"] == "ALLOCATED"
    assert allocation["decision"] == "PAPER_SIZING_CANDIDATE"
    assert allocation["exposure_group"] == "HEALTH"
    assert allocation["notional"] > 0
    assert allocation["notional"] <= 2_000
    # API serializes Decimal amounts as fixed-point strings.
    assert float(result["open_stop_risk"]["total_stop_risk"]) == 10


def test_incomplete_stop_snapshot_halts_without_losing_new_group_classification():
    request = PortfolioRiskBudgetRequest(
        account_equity=10_000,
        portfolio_risk_percent=1,
        max_group_exposure_percent=20,
        open_positions=[{
            "symbol": "OLD",
            "quantity": 1,
            "average_cost": 100,
            "stop_price": 90,
            # Missing multiplier deliberately makes stop risk unknown.
            "exposure_group": "TECH",
        }],
        candidates=[{
            "symbol": "NEW",
            "entry_price": 50,
            "stop_price": 45,
            "expected_edge_bps": 100,
            "confidence": 1,
            "exposure_group": "HEALTH",
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )

    result = portfolio_risk_budget(request)

    assert result["status"] == "HALTED"
    assert result["halt_reason"] == "OPEN_POSITION_STOP_RISK_UNKNOWN"
    assert result["open_stop_risk"]["complete"] is False
    assert result["open_stop_risk"]["total_stop_risk"] is None
    assert result["allocations"][0]["decision"] == "NO_TRADE"
    assert result["allocations"][0]["units"] == 0


def test_open_positions_with_equivalent_group_labels_are_aggregated_before_allocator():
    request = PortfolioRiskBudgetRequest(
        account_equity=10_000,
        portfolio_risk_percent=1,
        max_position_percent=100,
        max_group_exposure_percent=20,
        existing_group_exposure_amounts={" technology   services ": 200},
        open_positions=[
            {
                "symbol": "OLD1",
                "quantity": 1,
                "average_cost": 100,
                "stop_price": 90,
                "multiplier": 1,
                "exposure_group": "Technology Services",
            },
            {
                "symbol": "OLD2",
                "quantity": 1,
                "average_cost": 100,
                "stop_price": 90,
                "multiplier": 1,
                "exposure_group": " technology   services ",
            },
        ],
        candidates=[{
            "symbol": "NEW",
            "entry_price": 50,
            "stop_price": 45,
            "expected_edge_bps": 100,
            "confidence": 1,
            "exposure_group": "TECHNOLOGY SERVICES",
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )

    result = portfolio_risk_budget(request)

    assert result["existing_group_exposure_amounts"] == {"TECHNOLOGY SERVICES": 200.0}
    assert result["allocations"][0]["exposure_group"] == "TECHNOLOGY SERVICES"
    assert result["allocations"][0]["notional"] <= 1_800
