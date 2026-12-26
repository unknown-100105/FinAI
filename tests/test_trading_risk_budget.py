import pytest

from trading_intelligence.risk_budget import allocate_portfolio_risk


def test_shared_budget_caps_total_stop_risk_and_ranks_net_edge():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [
            {"symbol": "B", "entry_price": 100, "stop_price": 95,
             "expected_edge_bps": 80, "estimated_cost_bps": 10, "confidence": 0.8},
            {"symbol": "A", "entry_price": 50, "stop_price": 45,
             "expected_edge_bps": 120, "estimated_cost_bps": 10, "confidence": 0.7},
        ],
    })
    assert result["status"] == "ALLOCATED"
    assert result["allocations"][0]["symbol"] == "A"
    assert result["new_risk_allocated"] <= 1000
    assert result["remaining_risk_budget"] >= 0


def test_stop_execution_cost_reserve_reduces_sized_units_and_is_reported():
    base = {
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "COSTED", "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 100, "quantity_step": 1,
        }],
    }
    without_reserve = allocate_portfolio_risk(base)["allocations"][0]
    with_reserve = allocate_portfolio_risk({
        **base,
        "candidates": [{**base["candidates"][0], "stop_execution_cost_bps": 100}],
    })["allocations"][0]

    assert with_reserve["stop_execution_cost_bps"] == 100
    assert with_reserve["stop_execution_cost_per_unit"] == pytest.approx(0.9)
    assert with_reserve["risk_per_unit"] == pytest.approx(10.9)
    assert with_reserve["units"] < without_reserve["units"]
    assert with_reserve["risk_amount"] <= 1000


@pytest.mark.parametrize("value", [-0.01, 10000.01, float("nan"), float("inf")])
def test_invalid_stop_execution_cost_reserve_is_rejected(value):
    with pytest.raises(ValueError, match="stop_execution_cost_bps"):
        allocate_portfolio_risk({
            "account_equity": 10_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "BAD-COST", "entry_price": 100, "stop_price": 90,
                "expected_edge_bps": 100, "stop_execution_cost_bps": value,
            }],
        })


def test_costs_over_edge_and_kill_switch_fail_closed():
    result = allocate_portfolio_risk({
        "account_equity": 100_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "kill_switch_active": True,
        "candidates": [
            {"symbol": "X", "entry_price": 100, "stop_price": 98,
             "expected_edge_bps": 5, "estimated_cost_bps": 10, "confidence": 0.9},
        ],
    })
    assert result["status"] == "HALTED"
    assert result["allocations"][0]["decision"] == "NO_TRADE"
    assert result["allocations"][0]["units"] == 0


def test_drawdown_limit_halts_and_open_risk_reduces_budget():
    halted = allocate_portfolio_risk({
        "account_equity": 50_000, "portfolio_risk_percent": 2,
        "open_risk_amount": 0,
        "current_drawdown_percent": 10, "max_drawdown_percent": 10,
        "candidates": [{"symbol": "X", "entry_price": 10, "stop_price": 9,
                        "expected_edge_bps": 100, "confidence": 1}],
    })
    assert halted["status"] == "HALTED"
    assert halted["allocations"][0]["decision"] == "NO_TRADE"

    reduced = allocate_portfolio_risk({
        "account_equity": 50_000, "portfolio_risk_percent": 2,
        "open_risk_amount": 900, "max_position_percent": 100,
        "candidates": [{"symbol": "X", "entry_price": 10, "stop_price": 9,
                        "expected_edge_bps": 100, "confidence": 1}],
    })
    assert reduced["portfolio_risk_budget"] == 1000
    assert reduced["new_risk_allocated"] <= 100


@pytest.mark.parametrize("payload", [
    {"account_equity": float("nan"), "portfolio_risk_percent": 1, "open_risk_amount": 0, "candidates": []},
    {"account_equity": 1000, "portfolio_risk_percent": 0, "open_risk_amount": 0, "candidates": [{}]},
    {"account_equity": 1000, "portfolio_risk_percent": 1, "open_risk_amount": 0,
     "candidates": [{"symbol": "X", "entry_price": 10, "stop_price": 10,
                    "expected_edge_bps": 20}]},
])
def test_invalid_inputs_rejected(payload):
    with pytest.raises(ValueError):
        allocate_portfolio_risk(payload)


def test_api_endpoint_returns_fail_closed_allocation():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=20_000,
        portfolio_risk_percent=1,
        open_risk_amount=0,
        kill_switch_active=False,
        candidates=[{
            "symbol": "ABC", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 75, "estimated_cost_bps": 10, "confidence": 0.8,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    response = portfolio_risk_budget(request)
    assert response["live_execution"] is False
    assert response["allocations"][0]["decision"] == "PAPER_SIZING_CANDIDATE"
    assert response["new_risk_allocated"] <= 200


def test_api_schema_rejects_extra_fields():
    from pydantic import ValidationError
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest

    with pytest.raises(ValidationError):
        PortfolioRiskBudgetRequest(
            account_equity=20_000, portfolio_risk_percent=1,
            unexpected_live_broker=True,
            candidates=[{
                "symbol": "ABC", "entry_price": 100, "stop_price": 95,
                "expected_edge_bps": 75,
            }],
        )


def test_duplicate_symbols_are_rejected_case_insensitively():
    payload = {
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [
            {"symbol": "abc", "entry_price": 100, "stop_price": 95,
             "expected_edge_bps": 100},
            {"symbol": " ABC ", "entry_price": 100, "stop_price": 90,
             "expected_edge_bps": 90},
        ],
    }
    with pytest.raises(ValueError, match="Duplicate candidate symbol"):
        allocate_portfolio_risk(payload)


def test_zero_drawdown_threshold_disables_optional_guard():
    result = allocate_portfolio_risk({
        "account_equity": 50_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "current_drawdown_percent": 0,
        "max_drawdown_percent": 0,
        "candidates": [{
            "symbol": "ABC", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100, "estimated_cost_bps": 5,
        }],
    })
    assert result["status"] == "ALLOCATED"
    assert result["allocations"][0]["decision"] == "PAPER_SIZING_CANDIDATE"


def test_short_position_requires_stop_above_entry_and_sizes_loss_distance():
    result = allocate_portfolio_risk({
        "account_equity": 10_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "SHORT1", "side": "SHORT", "entry_price": 100,
            "stop_price": 110, "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["side"] == "SHORT"
    assert allocation["risk_per_unit"] == 10
    assert allocation["risk_amount"] <= 100


@pytest.mark.parametrize("side,stop", [("LONG", 101), ("SHORT", 99)])
def test_stop_on_wrong_side_of_entry_is_rejected(side, stop):
    with pytest.raises(ValueError, match="Stop must be below entry"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "BADSTOP", "side": side, "entry_price": 100,
                "stop_price": stop, "expected_edge_bps": 100,
            }],
        })


def test_contract_multiplier_scales_stop_risk_and_notional():
    result = allocate_portfolio_risk({
        "account_equity": 100_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "FUT1", "entry_price": 100, "stop_price": 95,
            "multiplier": 10, "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["risk_per_unit"] == 50
    assert allocation["notional"] == allocation["units"] * 100 * 10
    assert allocation["risk_amount"] <= 1000


@pytest.mark.parametrize("multiplier", [0, -1, float("inf")])
def test_invalid_contract_multiplier_is_rejected(multiplier):
    with pytest.raises(ValueError):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "FUT1", "entry_price": 100, "stop_price": 95,
                "multiplier": multiplier, "expected_edge_bps": 100,
            }],
        })



def test_quantity_step_rounds_down_without_exceeding_risk_budget():
    result = allocate_portfolio_risk({
        "account_equity": 1000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "LOT1", "entry_price": 10, "stop_price": 9,
            "quantity_step": 0.3, "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["units"] == pytest.approx(9.9)
    assert allocation["units"] / 0.3 == pytest.approx(round(allocation["units"] / 0.3))
    assert allocation["risk_amount"] <= 10


@pytest.mark.parametrize("step", [0, -0.1, float("inf")])
def test_invalid_quantity_step_is_rejected(step):
    with pytest.raises(ValueError, match="quantity_step"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "LOT1", "entry_price": 100, "stop_price": 95,
                "quantity_step": step, "expected_edge_bps": 100,
            }],
        })


def test_quantity_step_larger_than_affordable_size_returns_no_trade():
    result = allocate_portfolio_risk({
        "account_equity": 1000,
        "portfolio_risk_percent": 0.1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "LOT2", "entry_price": 100, "stop_price": 99,
            "quantity_step": 2, "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "NO_TRADE"
    assert allocation["reason"] == "NO_AFFORDABLE_POSITION"
    assert allocation["units"] == 0



@pytest.mark.parametrize("data_status", ["STALE", "MISSING", "UNAVAILABLE"])
def test_stale_or_missing_market_data_fails_closed(data_status):
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "DATA1", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 500, "confidence": 1,
            "data_status": data_status,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "NO_TRADE"
    assert allocation["reason"] == "MARKET_DATA_STALE_OR_MISSING"
    assert allocation["units"] == 0
    assert result["new_risk_allocated"] == 0


def test_valid_market_data_status_is_echoed_for_auditable_sizing():
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "DATA2", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100, "confidence": 0.8,
            "data_status": "VALID",
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "PAPER_SIZING_CANDIDATE"
    assert allocation["data_status"] == "VALID"


def test_timestamp_freshness_overrides_caller_valid_status():
    from datetime import datetime, timedelta, timezone
    stale_time = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    result = allocate_portfolio_risk({
        "account_equity": 10_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "STALE1", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 500, "data_status": "VALID",
            "observed_at": stale_time, "max_data_age_seconds": 60,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "NO_TRADE"
    assert allocation["reason"] == "MARKET_DATA_STALE_OR_MISSING"
    assert allocation["units"] == 0
    assert allocation["data_status"] == "STALE"


def test_future_market_data_timestamp_fails_closed():
    from datetime import datetime, timedelta, timezone
    future_time = (datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat()
    result = allocate_portfolio_risk({
        "account_equity": 10_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "FUTURE1", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 500, "observed_at": future_time,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "NO_TRADE"
    assert allocation["reason"] == "MARKET_DATA_FRESHNESS_UNVERIFIED"
    assert allocation["units"] == 0


@pytest.mark.parametrize("timestamp", ["2026-12-03T10:00:00", "not-a-date"])
def test_market_data_timestamp_requires_valid_timezone_aware_iso(timestamp):
    with pytest.raises(ValueError, match="timezone-aware ISO-8601"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "BADTIME", "entry_price": 100, "stop_price": 95,
                "expected_edge_bps": 100, "observed_at": timestamp,
            }],
        })


def test_market_data_age_limit_must_be_bounded():
    with pytest.raises(ValueError, match="max_data_age_seconds"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "BADAGE", "entry_price": 100, "stop_price": 95,
                "expected_edge_bps": 100, "max_data_age_seconds": 90000,
            }],
        })


def test_api_risk_budget_requires_observation_timestamp():
    from pydantic import ValidationError
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest

    with pytest.raises(ValidationError, match="observed_at"):
        PortfolioRiskBudgetRequest(
            account_equity=20_000, portfolio_risk_percent=1,
            candidates=[{
                "symbol": "ABC", "entry_price": 100, "stop_price": 95,
                "expected_edge_bps": 75,
            }],
        )


def test_api_risk_budget_requires_explicit_existing_open_risk():
    from datetime import datetime, timezone
    from pydantic import ValidationError
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest

    with pytest.raises(ValidationError, match="open_risk_amount"):
        PortfolioRiskBudgetRequest(
            account_equity=20_000,
            portfolio_risk_percent=1,
            candidates=[{
                "symbol": "ABC", "entry_price": 100, "stop_price": 95,
                "expected_edge_bps": 75,
                "observed_at": datetime.now(timezone.utc).isoformat(),
            }],
        )

def test_fractional_lot_step_respects_multiplier_risk_and_notional_caps():
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 5,
        "candidates": [{
            "symbol": "MICROFUT",
            "entry_price": 100,
            "stop_price": 95,
            "multiplier": 10,
            "quantity_step": 0.3,
            "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["units"] == pytest.approx(0.3)
    assert allocation["notional"] == pytest.approx(300)
    assert allocation["risk_amount"] == pytest.approx(15)
    assert allocation["risk_amount"] <= result["portfolio_risk_budget"]
    assert allocation["notional"] <= 10_000 * 0.05
    assert allocation["units"] / 0.3 == pytest.approx(round(allocation["units"] / 0.3))



def test_minimum_confidence_score_abstains_without_treating_score_as_probability():
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "minimum_confidence": 0.75,
        "candidates": [
            {"symbol": "LOW", "entry_price": 100, "stop_price": 95,
             "expected_edge_bps": 500, "confidence": 0.74},
            {"symbol": "PASS", "entry_price": 100, "stop_price": 95,
             "expected_edge_bps": 100, "confidence": 0.75},
        ],
    })
    by_symbol = {item["symbol"]: item for item in result["allocations"]}
    assert by_symbol["LOW"]["decision"] == "NO_TRADE"
    assert by_symbol["LOW"]["reason"] == "CONFIDENCE_BELOW_MINIMUM"
    assert by_symbol["LOW"]["units"] == 0
    assert by_symbol["PASS"]["decision"] == "PAPER_SIZING_CANDIDATE"
    assert result["minimum_confidence"] == 0.75
    assert any("not calibrated as a probability" in item for item in result["assumptions"])


@pytest.mark.parametrize("minimum", [-0.01, 1.01, float("nan")])
def test_minimum_confidence_must_be_finite_and_bounded(minimum):
    with pytest.raises(ValueError, match="minimum_confidence"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "minimum_confidence": minimum,
            "candidates": [{"symbol": "X", "entry_price": 100, "stop_price": 95,
                            "expected_edge_bps": 100, "confidence": 1}],
        })


def test_api_exposes_minimum_confidence_score_floor():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=20_000, portfolio_risk_percent=1, open_risk_amount=0,
        minimum_confidence=0.8,
        candidates=[{
            "symbol": "LOW", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 500, "confidence": 0.79,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    response = portfolio_risk_budget(request)
    assert response["allocations"][0]["decision"] == "NO_TRADE"
    assert response["allocations"][0]["reason"] == "CONFIDENCE_BELOW_MINIMUM"
    assert response["allocations"][0]["units"] == 0


def test_minimum_net_edge_floor_abstains_and_is_strict():
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "minimum_net_edge_bps": 20,
        "candidates": [
            {"symbol": "BELOW", "entry_price": 100, "stop_price": 95,
             "expected_edge_bps": 30, "estimated_cost_bps": 11},
            {"symbol": "EQUAL", "entry_price": 100, "stop_price": 95,
             "expected_edge_bps": 30, "estimated_cost_bps": 10},
            {"symbol": "ABOVE", "entry_price": 100, "stop_price": 95,
             "expected_edge_bps": 31, "estimated_cost_bps": 10},
        ],
    })
    by_symbol = {item["symbol"]: item for item in result["allocations"]}
    assert by_symbol["BELOW"]["reason"] == "NET_EDGE_BELOW_MINIMUM"
    assert by_symbol["BELOW"]["units"] == 0
    assert by_symbol["EQUAL"]["reason"] == "NET_EDGE_BELOW_MINIMUM"
    assert by_symbol["EQUAL"]["units"] == 0
    assert by_symbol["ABOVE"]["decision"] == "PAPER_SIZING_CANDIDATE"
    assert result["minimum_net_edge_bps"] == 20


@pytest.mark.parametrize("minimum", [-0.01, 100000.01, float("nan")])
def test_minimum_net_edge_floor_must_be_finite_and_bounded(minimum):
    with pytest.raises(ValueError, match="minimum_net_edge_bps"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0, "minimum_net_edge_bps": minimum,
            "candidates": [{"symbol": "X", "entry_price": 100,
                            "stop_price": 95, "expected_edge_bps": 100}],
        })


def test_unrecognized_market_data_status_is_normalized_to_unavailable_and_abstains():
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "UNKNOWNFEED", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 500, "confidence": 1,
            "data_status": "provider_says_probably_fresh",
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["data_status"] == "UNAVAILABLE"
    assert allocation["decision"] == "NO_TRADE"
    assert allocation["reason"] == "MARKET_DATA_STALE_OR_MISSING"
    assert allocation["units"] == 0
    assert result["new_risk_allocated"] == 0


def test_aggregate_new_notional_cap_is_shared_across_candidates():
    from datetime import datetime, timezone
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 5,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "max_new_notional_percent": 25,
        "candidates": [
            {"symbol": "AAA", "entry_price": 100, "stop_price": 99,
             "expected_edge_bps": 200,
             "observed_at": datetime.now(timezone.utc).isoformat()},
            {"symbol": "BBB", "entry_price": 100, "stop_price": 99,
             "expected_edge_bps": 100,
             "observed_at": datetime.now(timezone.utc).isoformat()},
        ],
    })
    allocations = result["allocations"]
    assert sum(item["notional"] for item in allocations) <= 25_000
    assert allocations[0]["symbol"] == "AAA"
    assert allocations[0]["notional"] == pytest.approx(25_000)
    assert allocations[1]["decision"] == "NO_TRADE"
    assert allocations[1]["reason"] == "AGGREGATE_NEW_NOTIONAL_CAP_EXHAUSTED"
    assert result["remaining_new_notional_budget"] == pytest.approx(0)


@pytest.mark.parametrize("cap", [0, -1, 100.1, float("inf")])
def test_invalid_aggregate_new_notional_cap_is_rejected(cap):
    with pytest.raises(ValueError, match="finite|aggregate new-notional"):
        allocate_portfolio_risk({
            "account_equity": 10_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "max_new_notional_percent": cap,
            "candidates": [{
                "symbol": "CAP", "entry_price": 100, "stop_price": 95,
                "expected_edge_bps": 100,
            }],
        })


def test_api_exposes_aggregate_new_notional_cap():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000,
        portfolio_risk_percent=5,
        open_risk_amount=0,
        max_new_notional_percent=25,
        max_position_percent=100,
        candidates=[
            {"symbol": "AAA", "entry_price": 100, "stop_price": 99,
             "expected_edge_bps": 200,
             "observed_at": datetime.now(timezone.utc).isoformat()},
            {"symbol": "BBB", "entry_price": 100, "stop_price": 99,
             "expected_edge_bps": 100,
             "observed_at": datetime.now(timezone.utc).isoformat()},
        ],
    )
    result = portfolio_risk_budget(request)
    assert result["max_new_notional_percent"] == 25
    assert sum(item["notional"] for item in result["allocations"]) <= 25_000



def test_partial_aggregate_notional_allowance_below_one_lot_abstains_explicitly():
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "max_new_notional_percent": 1.5,
        "candidates": [{
            "symbol": "LOT-CAP", "entry_price": 100, "stop_price": 95,
            "quantity_step": 2, "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "NO_TRADE"
    assert allocation["reason"] == "AGGREGATE_NEW_NOTIONAL_CAP_EXHAUSTED"
    assert allocation["units"] == 0
    assert result["remaining_new_notional_budget"] == pytest.approx(150)


def test_candidate_specific_notional_cap_is_stricter_than_portfolio_default():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 2,
        "open_risk_amount": 0,
        "max_position_percent": 20,
        "candidates": [{
            "symbol": "SMALLCAP", "entry_price": 100, "stop_price": 90,
            "max_position_percent": 1,
            "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["effective_max_position_percent"] == 1
    assert allocation["notional"] <= 1_000


def test_candidate_notional_cap_cannot_override_portfolio_wide_cap():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 2,
        "open_risk_amount": 0,
        "max_position_percent": 2,
        "candidates": [{
            "symbol": "WIDECAP", "entry_price": 100, "stop_price": 90,
            "max_position_percent": 50,
            "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["effective_max_position_percent"] == 2
    assert allocation["notional"] <= 2_000


@pytest.mark.parametrize("cap", [0, -1, 100.01, float("nan"), float("inf")])
def test_invalid_candidate_notional_cap_is_rejected(cap):
    with pytest.raises(ValueError, match="(?i)candidate max_position_percent"):
        allocate_portfolio_risk({
            "account_equity": 10_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "BADCAP", "entry_price": 100, "stop_price": 95,
                "max_position_percent": cap,
                "expected_edge_bps": 100,
            }],
        })


def test_api_exposes_candidate_specific_notional_cap():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=20_000,
        portfolio_risk_percent=2,
        open_risk_amount=0,
        max_position_percent=20,
        candidates=[{
            "symbol": "API-CAP", "entry_price": 100, "stop_price": 90,
            "max_position_percent": 1,
            "expected_edge_bps": 100,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    result = portfolio_risk_budget(request)
    assert result["allocations"][0]["effective_max_position_percent"] == 1
    assert result["allocations"][0]["notional"] <= 200


def test_explicit_none_candidate_notional_cap_uses_portfolio_ceiling():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 2,
        "open_risk_amount": 0,
        "max_position_percent": 3,
        "candidates": [{
            "symbol": "NONE-CAP", "entry_price": 100, "stop_price": 90,
            "max_position_percent": None,
            "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["effective_max_position_percent"] == 3
    assert allocation["notional"] <= 3_000


@pytest.mark.parametrize("price_field,price", [("entry_price", 100.05), ("stop_price", 95.05)])
def test_optional_tick_size_rejects_off_tick_prices(price_field, price):
    candidate = {
        "symbol": "TICK1", "entry_price": 100, "stop_price": 95,
        "tick_size": 0.1, "expected_edge_bps": 100,
    }
    candidate[price_field] = price
    with pytest.raises(ValueError, match=f"{price_field} must align to tick_size"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0, "candidates": [candidate],
        })


def test_optional_tick_size_is_echoed_and_does_not_change_risk_sizing():
    result = allocate_portfolio_risk({
        "account_equity": 10_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "TICK2", "entry_price": 100.05, "stop_price": 95.05,
            "tick_size": 0.05, "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["tick_size"] == pytest.approx(0.05)
    assert allocation["decision"] == "PAPER_SIZING_CANDIDATE"


def test_invalid_tick_size_is_rejected():
    with pytest.raises(ValueError, match="tick_size"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "BADTICK", "entry_price": 100, "stop_price": 95,
                "tick_size": 0, "expected_edge_bps": 100,
            }],
        })


def test_spread_guard_abstains_when_observed_spread_exceeds_limit():
    result = allocate_portfolio_risk({
        "account_equity": 10_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "WIDE", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 500, "observed_spread_bps": 18,
            "max_spread_bps": 10,
        }],
    })
    item = result["allocations"][0]
    assert item["decision"] == "NO_TRADE"
    assert item["reason"] == "SPREAD_EXCEEDS_LIMIT"
    assert item["units"] == 0
    assert item["observed_spread_bps"] == 18


@pytest.mark.parametrize("candidate", [
    {"observed_spread_bps": 5},
    {"max_spread_bps": 10},
    {"observed_spread_bps": -1, "max_spread_bps": 10},
    {"observed_spread_bps": 5, "max_spread_bps": 0},
])
def test_spread_guard_requires_a_valid_complete_pair(candidate):
    with pytest.raises(ValueError, match="spread"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "BADSPREAD", "entry_price": 100, "stop_price": 95,
                "expected_edge_bps": 100, **candidate,
            }],
        })


def test_candidate_risk_percent_caps_each_allocation_without_loosening_shared_budget():
    result = allocate_portfolio_risk({
        "account_equity": 100_000, "portfolio_risk_percent": 1, "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [
            {"symbol": "RISK-A", "entry_price": 100, "stop_price": 90, "expected_edge_bps": 200, "max_risk_percent": 0.2},
            {"symbol": "RISK-B", "entry_price": 100, "stop_price": 90, "expected_edge_bps": 100, "max_risk_percent": 0.2},
        ],
    })
    first, second = result["allocations"]
    assert first["effective_max_risk_percent"] == 0.2
    assert first["risk_amount"] <= 200 and second["risk_amount"] <= 200
    assert result["new_risk_allocated"] <= 400
    assert result["remaining_risk_budget"] >= 600

def test_candidate_risk_cap_smaller_than_one_quantity_step_abstains():
    result = allocate_portfolio_risk({
        "account_equity": 100_000, "portfolio_risk_percent": 1, "open_risk_amount": 0,
        "candidates": [{"symbol": "RISK-LOT", "entry_price": 100, "stop_price": 90, "quantity_step": 1, "expected_edge_bps": 100, "max_risk_percent": 0.005}],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "NO_TRADE" and allocation["units"] == 0
    assert allocation["risk_amount"] == 0

@pytest.mark.parametrize("value", [0, 10.01, float("nan")])
def test_candidate_risk_percent_rejects_invalid_values(value):
    with pytest.raises(ValueError, match="max_risk_percent"):
        allocate_portfolio_risk({
            "account_equity": 100_000, "portfolio_risk_percent": 1, "open_risk_amount": 0,
            "candidates": [{"symbol": "BAD-RISK", "entry_price": 100, "stop_price": 90, "expected_edge_bps": 100, "max_risk_percent": value}],
        })

def test_api_accepts_and_validates_candidate_risk_cap():
    from pydantic import ValidationError
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest
    request = PortfolioRiskBudgetRequest(
        account_equity=100_000, portfolio_risk_percent=1, open_risk_amount=0,
        candidates=[{"symbol": "API-RISK", "entry_price": 100, "stop_price": 90, "expected_edge_bps": 100, "max_risk_percent": 0.25, "observed_at": "2026-12-05T00:00:00+00:00"}],
    )
    assert request.candidates[0].max_risk_percent == 0.25
    with pytest.raises(ValidationError):
        PortfolioRiskBudgetRequest(
            account_equity=100_000, portfolio_risk_percent=1, open_risk_amount=0,
            candidates=[{"symbol": "API-BAD", "entry_price": 100, "stop_price": 90, "expected_edge_bps": 100, "max_risk_percent": 11, "observed_at": "2026-12-05T00:00:00+00:00"}],
        )

def test_api_expected_edge_is_a_finite_validated_model_field():
    from pydantic import ValidationError
    from app.trading_intelligence_api import RiskBudgetCandidate

    candidate = RiskBudgetCandidate(
        symbol="EDGE", entry_price=100, stop_price=95,
        expected_edge_bps=125, observed_at="2026-12-05T00:00:00+00:00",
    )
    assert candidate.expected_edge_bps == 125
    assert candidate.model_dump()["expected_edge_bps"] == 125

    with pytest.raises(ValidationError):
        RiskBudgetCandidate(
            symbol="EDGE", entry_price=100, stop_price=95,
            expected_edge_bps=float("inf"),
            observed_at="2026-12-05T00:00:00+00:00",
        )

def test_all_abstain_batch_has_explicit_no_trade_summary():
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "STALE", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 500, "data_status": "STALE",
        }],
    })
    # Keep the legacy status stable for existing clients while exposing the
    # actual candidate decision separately.
    assert result["status"] == "ALLOCATED"
    assert result["decision_summary"] == "NO_TRADE"
    assert result["tradeable_candidate_count"] == 0
    assert result["allocations"][0]["decision"] == "NO_TRADE"


def test_mixed_batch_reports_ready_when_at_least_one_candidate_is_sized():
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [
            {"symbol": "STALE", "entry_price": 100, "stop_price": 95,
             "expected_edge_bps": 500, "data_status": "STALE"},
            {"symbol": "READY", "entry_price": 100, "stop_price": 95,
             "expected_edge_bps": 100, "data_status": "VALID"},
        ],
    })
    assert result["decision_summary"] == "READY"
    assert result["tradeable_candidate_count"] == 1

def test_candidate_risk_and_notional_caps_both_apply_and_report_the_binding_limits():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 50,
        "max_new_notional_percent": 80,
        "candidates": [{
            "symbol": "DUAL-CAP",
            "entry_price": 100,
            "stop_price": 90,
            "expected_edge_bps": 200,
            "max_position_percent": 1,
            "max_risk_percent": 0.05,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["effective_max_position_percent"] == 1
    assert allocation["effective_max_risk_percent"] == 0.05
    assert allocation["notional"] <= 1_000
    assert allocation["risk_amount"] <= 50
    assert result["new_risk_allocated"] <= 50
    assert result["remaining_new_notional_budget"] >= 0



def test_shared_initial_margin_budget_caps_derivative_candidate_batch():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 5,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "available_margin_amount": 1_200,
        "candidates": [
            {"symbol": "FUT-A", "entry_price": 100, "stop_price": 90,
             "initial_margin_per_unit": 600, "expected_edge_bps": 120,
             "quantity_step": 1},
            {"symbol": "FUT-B", "entry_price": 100, "stop_price": 90,
             "initial_margin_per_unit": 600, "expected_edge_bps": 80,
             "quantity_step": 1},
        ],
    })

    first, second = result["allocations"]
    assert first["symbol"] == "FUT-A"
    assert first["units"] == 2
    assert first["estimated_initial_margin"] == 1_200
    assert second["decision"] == "NO_TRADE"
    assert second["reason"] == "AVAILABLE_MARGIN_EXHAUSTED"
    assert second["units"] == 0
    assert result["remaining_margin_budget"] == 0


def test_margin_requirement_without_shared_margin_budget_fails_closed():
    with pytest.raises(ValueError, match="available_margin_amount is required"):
        allocate_portfolio_risk({
            "account_equity": 100_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "FUT", "entry_price": 100, "stop_price": 90,
                "initial_margin_per_unit": 500, "expected_edge_bps": 100,
            }],
        })


def test_margin_budget_rejects_negative_and_non_finite_values():
    for value in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="available_margin_amount"):
            allocate_portfolio_risk({
                "account_equity": 100_000,
                "portfolio_risk_percent": 1,
                "open_risk_amount": 0,
                "available_margin_amount": value,
                "candidates": [{
                    "symbol": "FUT", "entry_price": 100, "stop_price": 90,
                    "initial_margin_per_unit": 500, "expected_edge_bps": 100,
                }],
            })


def test_margin_required_without_unit_estimate_fails_closed():
    with pytest.raises(ValueError, match="initial_margin_per_unit is required"):
        allocate_portfolio_risk({
            "account_equity": 100_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "available_margin_amount": 10_000,
            "candidates": [{
                "symbol": "MARGIN-MISSING",
                "entry_price": 100,
                "stop_price": 90,
                "margin_required": True,
                "expected_edge_bps": 100,
            }],
        })


def test_margin_required_without_shared_budget_fails_closed():
    with pytest.raises(ValueError, match="available_margin_amount is required"):
        allocate_portfolio_risk({
            "account_equity": 100_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{
                "symbol": "MARGIN-NO-BUDGET",
                "entry_price": 100,
                "stop_price": 90,
                "margin_required": True,
                "initial_margin_per_unit": 500,
                "expected_edge_bps": 100,
            }],
        })


def test_margin_required_api_field_is_strict_and_echoed():
    from pydantic import ValidationError
    from app.trading_intelligence_api import RiskBudgetCandidate

    candidate = RiskBudgetCandidate(
        symbol="MARGIN-API",
        entry_price=100,
        stop_price=90,
        margin_required=True,
        initial_margin_per_unit=500,
        expected_edge_bps=100,
        observed_at="2026-12-06T00:00:00+00:00",
    )
    assert candidate.margin_required is True
    with pytest.raises(ValidationError):
        RiskBudgetCandidate(
            symbol="MARGIN-API-BAD",
            entry_price=100,
            stop_price=90,
            margin_required="yes",
            expected_edge_bps=100,
            observed_at="2026-12-06T00:00:00+00:00",
        )



def test_margin_budget_rounds_contracts_down_and_preserves_cash_candidate_semantics():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 2,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "available_margin_amount": 1_050,
        "candidates": [
            {
                "symbol": "FUT-MARGIN", "entry_price": 100, "stop_price": 90,
                "expected_edge_bps": 200, "initial_margin_per_unit": 400,
                "margin_required": True, "quantity_step": 0.5,
            },
            {
                "symbol": "CASH-EQUITY", "entry_price": 50, "stop_price": 45,
                "expected_edge_bps": 100, "margin_required": False,
                "quantity_step": 1,
            },
        ],
    })

    by_symbol = {row["symbol"]: row for row in result["allocations"]}
    margin = by_symbol["FUT-MARGIN"]
    cash = by_symbol["CASH-EQUITY"]

    assert margin["decision"] == "PAPER_SIZING_CANDIDATE"
    assert margin["units"] == pytest.approx(2.5)
    assert margin["estimated_initial_margin"] == pytest.approx(1_000)
    assert result["remaining_margin_budget"] == pytest.approx(50)
    assert margin["units"] / 0.5 == pytest.approx(round(margin["units"] / 0.5))

    # A cash instrument explicitly marked as not margin-required is sized
    # against risk/notional budgets, not charged against the margin pool.
    assert cash["decision"] == "PAPER_SIZING_CANDIDATE"
    assert cash["estimated_initial_margin"] is None
    assert result["remaining_margin_budget"] >= 0


def test_margin_budget_zero_fails_closed_for_margin_required_candidate():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "available_margin_amount": 0,
        "candidates": [{
            "symbol": "NO-MARGIN", "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 500, "initial_margin_per_unit": 100,
            "margin_required": True, "quantity_step": 1,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "NO_TRADE"
    assert allocation["reason"] == "AVAILABLE_MARGIN_EXHAUSTED"
    assert allocation["units"] == 0
    assert result["remaining_margin_budget"] == 0


def test_total_gross_exposure_cap_shares_headroom_after_existing_exposure():
    result = allocate_portfolio_risk({
        "account_equity": 100_000, "portfolio_risk_percent": 5,
        "open_risk_amount": 0, "max_position_percent": 100,
        "max_new_notional_percent": 100, "max_total_exposure_percent": 60,
        "existing_exposure_amount": 50_000,
        "candidates": [
            {"symbol": "GROSS-A", "entry_price": 100, "stop_price": 90, "expected_edge_bps": 200},
            {"symbol": "GROSS-B", "entry_price": 100, "stop_price": 90, "expected_edge_bps": 100},
        ],
    })
    assert result["total_exposure_cap"] == 60_000
    assert result["existing_exposure_amount"] == 50_000
    assert sum(row["notional"] for row in result["allocations"]) <= 10_000
    assert result["remaining_gross_exposure_budget"] >= 0


def test_total_gross_exposure_cap_exhaustion_abstains():
    result = allocate_portfolio_risk({
        "account_equity": 10_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0, "max_total_exposure_percent": 50,
        "existing_exposure_amount": 5_000,
        "candidates": [{"symbol": "GROSS-FULL", "entry_price": 100, "stop_price": 95, "expected_edge_bps": 500}],
    })
    row = result["allocations"][0]
    assert row["decision"] == "NO_TRADE"
    assert row["reason"] == "AGGREGATE_GROSS_EXPOSURE_CAP_EXHAUSTED"
    assert row["units"] == 0


def test_total_gross_exposure_cap_requires_existing_snapshot():
    with pytest.raises(ValueError, match="existing_exposure_amount is required"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0, "max_total_exposure_percent": 50,
            "candidates": [{"symbol": "UNKNOWN", "entry_price": 100, "stop_price": 95, "expected_edge_bps": 100}],
        })


def test_api_derives_existing_gross_exposure_from_open_position_snapshot():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget
    request = PortfolioRiskBudgetRequest(
        account_equity=100_000, portfolio_risk_percent=5,
        max_total_exposure_percent=60,
        open_positions=[{"symbol": "HELD", "quantity": 100, "average_cost": 100, "stop_price": 95, "multiplier": 2}],
        candidates=[{"symbol": "NEW", "entry_price": 100, "stop_price": 90, "expected_edge_bps": 200, "observed_at": datetime.now(timezone.utc).isoformat()}],
    )
    result = portfolio_risk_budget(request)
    assert result["existing_exposure_amount"] == 20_000
    assert result["total_exposure_cap"] == 60_000


def test_api_requires_existing_snapshot_for_total_exposure_cap():
    from pydantic import ValidationError
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest
    with pytest.raises(ValidationError, match="existing_exposure_amount or open_positions"):
        PortfolioRiskBudgetRequest(
            account_equity=100_000, portfolio_risk_percent=1,
            max_total_exposure_percent=50, open_risk_amount=0,
            candidates=[{"symbol": "NEW", "entry_price": 100, "stop_price": 90, "expected_edge_bps": 100, "observed_at": "2026-12-06T00:00:00+00:00"}],
        )



def test_group_exposure_cap_is_shared_across_candidates_in_rank_order():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 2,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "max_group_exposure_percent": 10,
        "existing_group_exposure_amounts": {"BANKS": 8_000},
        "candidates": [
            {"symbol": "BANK_B", "exposure_group": "banks", "entry_price": 100,
             "stop_price": 90, "expected_edge_bps": 80, "quantity_step": 1},
            {"symbol": "BANK_A", "exposure_group": "BANKS", "entry_price": 100,
             "stop_price": 90, "expected_edge_bps": 120, "quantity_step": 1},
        ],
    })
    first, second = result["allocations"]
    assert first["symbol"] == "BANK_A"
    assert first["notional"] == pytest.approx(2_000)
    assert first["decision"] == "PAPER_SIZING_CANDIDATE"
    assert second["decision"] == "NO_TRADE"
    assert second["reason"] == "GROUP_EXPOSURE_CAP_EXHAUSTED"
    assert result["remaining_group_exposure_budgets"]["BANKS"] == pytest.approx(0)


def test_group_exposure_cap_requires_group_for_every_candidate():
    with pytest.raises(ValueError, match="exposure_group"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0, "max_group_exposure_percent": 20,
            "existing_group_exposure_amounts": {"TECH": 0},
            "candidates": [{"symbol": "A", "entry_price": 10, "stop_price": 9,
                            "expected_edge_bps": 100}],
        })


def test_group_exposure_cap_rejects_missing_existing_snapshot_and_invalid_amounts():
    base = {
        "account_equity": 10_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0, "max_group_exposure_percent": 20,
        "candidates": [{"symbol": "A", "exposure_group": "TECH",
                        "entry_price": 10, "stop_price": 9, "expected_edge_bps": 100}],
    }
    with pytest.raises(ValueError, match="existing_group_exposure_amounts"):
        allocate_portfolio_risk(base)
    with pytest.raises(ValueError, match="non-negative"):
        allocate_portfolio_risk({**base, "existing_group_exposure_amounts": {"TECH": -1}})



def test_api_exposes_group_exposure_cap_and_echoes_group_budget():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000,
        portfolio_risk_percent=2,
        open_risk_amount=0,
        max_group_exposure_percent=10,
        existing_group_exposure_amounts={"BANKS": 8_000},
        candidates=[{
            "symbol": "BANK_A", "exposure_group": "banks",
            "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 100, "confidence": 0.8,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    result = portfolio_risk_budget(request)
    assert result["allocations"][0]["exposure_group"] == "BANKS"
    assert result["remaining_group_exposure_budgets"]["BANKS"] == pytest.approx(0)

def test_allocator_response_exposes_complete_budget_snapshot_and_paper_only_boundary():
    result = allocate_portfolio_risk({
        "account_equity": 25_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 50,
        "max_total_exposure_percent": 80,
        "existing_exposure_amount": 2_000,
        "max_group_exposure_percent": 20,
        "existing_group_exposure_amounts": {"TECH": 1_000},
        "minimum_confidence": 0.6,
        "minimum_net_edge_bps": 5,
        "candidates": [{
            "symbol": "TECH-A", "exposure_group": "tech",
            "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 50, "estimated_cost_bps": 10,
            "confidence": 0.8,
        }],
    })

    required = {
        "decision_summary", "tradeable_candidate_count", "live_execution",
        "portfolio_risk_budget", "existing_open_risk", "new_risk_allocated",
        "remaining_risk_budget", "max_new_notional_percent",
        "remaining_new_notional_budget", "max_total_exposure_percent",
        "total_exposure_cap", "existing_exposure_amount",
        "remaining_gross_exposure_budget", "max_group_exposure_percent",
        "existing_group_exposure_amounts", "remaining_group_exposure_budgets",
        "max_position_percent", "minimum_confidence", "minimum_net_edge_bps",
        "max_drawdown_percent", "current_drawdown_percent", "assumptions",
        "allocations",
    }
    assert required <= result.keys()
    assert result["live_execution"] is False
    assert result["decision_summary"] in {"READY", "NO_TRADE", "HALTED"}
    assert result["tradeable_candidate_count"] == sum(
        row["decision"] == "PAPER_SIZING_CANDIDATE"
        for row in result["allocations"]
    )
    assert result["remaining_gross_exposure_budget"] >= 0
    assert result["remaining_group_exposure_budgets"]["TECH"] >= 0

def test_gross_and_group_exposure_caps_intersect_without_double_spending():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 10,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "max_new_notional_percent": 100,
        "max_total_exposure_percent": 50,
        "existing_exposure_amount": 45_000,
        "max_group_exposure_percent": 20,
        "existing_group_exposure_amounts": {"TECH": 18_000},
        "candidates": [
            {"symbol": "TECH-A", "exposure_group": "tech",
             "entry_price": 100, "stop_price": 90, "expected_edge_bps": 200},
            {"symbol": "TECH-B", "exposure_group": "TECH",
             "entry_price": 100, "stop_price": 90, "expected_edge_bps": 100},
        ],
    })

    first, second = result["allocations"]
    # The group budget (₹2,000) is tighter than gross headroom (₹5,000).
    assert first["notional"] == pytest.approx(2_000)
    assert first["decision"] == "PAPER_SIZING_CANDIDATE"
    assert second["decision"] == "NO_TRADE"
    assert second["reason"] == "GROUP_EXPOSURE_CAP_EXHAUSTED"
    assert result["remaining_group_exposure_budgets"]["TECH"] == pytest.approx(0)
    assert result["remaining_gross_exposure_budget"] == pytest.approx(3_000)
    assert sum(row["notional"] for row in result["allocations"]) <= 2_000



def test_api_rejects_open_risk_amount_that_disagrees_with_open_positions():
    from datetime import datetime, timezone
    from fastapi import HTTPException
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000,
        portfolio_risk_percent=2,
        open_risk_amount=1,
        open_positions=[
            {"symbol": "HELD", "quantity": 10, "average_cost": 100,
             "stop_price": 95, "multiplier": 1},
        ],
        candidates=[{
            "symbol": "NEXT", "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 200,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    with pytest.raises(HTTPException, match="open_risk_amount does not match"):
        portfolio_risk_budget(request)


def test_api_accepts_open_risk_amount_matching_open_positions_snapshot():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000,
        portfolio_risk_percent=2,
        open_risk_amount=50,
        open_positions=[
            {"symbol": "HELD", "quantity": 10, "average_cost": 100,
             "stop_price": 95, "multiplier": 1},
        ],
        candidates=[{
            "symbol": "NEXT", "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 200,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    result = portfolio_risk_budget(request)
    assert result["existing_open_risk"] == pytest.approx(50)


def test_api_derives_group_exposure_from_classified_open_positions():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000,
        portfolio_risk_percent=2,
        max_group_exposure_percent=10,
        open_positions=[
            {"symbol": "BANK-OLD", "quantity": 1, "average_cost": 100,
             "stop_price": 99, "multiplier": 1, "exposure_group": "banks"},
        ],
        candidates=[{
            "symbol": "BANK-NEW", "exposure_group": "BANKS",
            "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 200,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    result = portfolio_risk_budget(request)
    assert result["existing_group_exposure_amounts"] == {"BANKS": 100}
    # Existing ₹100 consumes part of the ₹10,000 group ceiling; the
    # ₹9,900 headroom is fully consumed by the sized candidate.
    assert result["remaining_group_exposure_budgets"]["BANKS"] == pytest.approx(0)
    assert result["allocations"][0]["units"] == pytest.approx(99)
    assert result["allocations"][0]["notional"] == pytest.approx(9_900), result


def test_api_rejects_unclassified_open_positions_for_group_exposure_cap():
    from datetime import datetime, timezone
    from fastapi import HTTPException
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000,
        portfolio_risk_percent=2,
        max_group_exposure_percent=10,
        open_positions=[
            {"symbol": "UNKNOWN", "quantity": 10, "average_cost": 100,
             "stop_price": 95, "multiplier": 1},
        ],
        candidates=[{
            "symbol": "BANK-NEW", "exposure_group": "BANKS",
            "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 200,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    with pytest.raises(HTTPException, match="Exposure group"):
        portfolio_risk_budget(request)


def test_api_rejects_caller_group_snapshot_that_disagrees_with_open_positions():
    from datetime import datetime, timezone
    from fastapi import HTTPException
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000,
        portfolio_risk_percent=2,
        max_group_exposure_percent=10,
        existing_group_exposure_amounts={"BANKS": 1},
        open_positions=[
            {"symbol": "BANK-OLD", "quantity": 80, "average_cost": 100,
             "stop_price": 95, "multiplier": 1, "exposure_group": "BANKS"},
        ],
        candidates=[{
            "symbol": "BANK-NEW", "exposure_group": "BANKS",
            "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 200,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    with pytest.raises(HTTPException, match="does not match"):
        portfolio_risk_budget(request)


def test_strict_margin_metadata_mode_rejects_unpriced_candidates():
    payload = {
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "available_margin_amount": 10_000,
        "require_margin_metadata": True,
        "candidates": [{
            "symbol": "FUT-UNKNOWN",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    }
    with pytest.raises(ValueError, match="initial_margin_per_unit is required for every candidate"):
        allocate_portfolio_risk(payload)


def test_strict_margin_metadata_mode_sizes_only_with_explicit_budget_and_estimate():
    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "available_margin_amount": 250,
        "require_margin_metadata": True,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "FUT-KNOWN",
            "entry_price": 100,
            "stop_price": 95,
            "initial_margin_per_unit": 100,
            "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["units"] == 2
    assert allocation["estimated_initial_margin"] == 200
    assert result["remaining_margin_budget"] == 50


def test_strict_margin_metadata_mode_requires_shared_margin_budget():
    with pytest.raises(ValueError, match="available_margin_amount is required"):
        allocate_portfolio_risk({
            "account_equity": 100_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "require_margin_metadata": True,
            "candidates": [{
                "symbol": "FUT-NOBUDGET",
                "entry_price": 100,
                "stop_price": 95,
                "initial_margin_per_unit": 100,
                "expected_edge_bps": 100,
            }],
        })



def test_strict_freshness_metadata_mode_rejects_candidates_without_observed_at():
    with pytest.raises(ValueError, match="observed_at is required for every candidate"):
        allocate_portfolio_risk({
            "account_equity": 100_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "require_freshness_metadata": True,
            "candidates": [{
                "symbol": "NO-TIMESTAMP",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
            }],
        })


def test_strict_freshness_metadata_mode_accepts_recent_timestamp_and_echoes_policy():
    from datetime import datetime, timezone

    result = allocate_portfolio_risk({
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "require_freshness_metadata": True,
        "candidates": [{
            "symbol": "FRESH",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    })

    assert result["require_freshness_metadata"] is True
    assert result["allocations"][0]["data_status"] == "VALID"
    assert result["allocations"][0]["units"] > 0


def test_strict_freshness_metadata_is_boolean():
    with pytest.raises(ValueError, match="require_freshness_metadata must be a boolean"):
        allocate_portfolio_risk({
            "account_equity": 100_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "require_freshness_metadata": "yes",
            "candidates": [{
                "symbol": "BAD-POLICY",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
            }],
        })


@pytest.mark.parametrize("value", ["false", "true", "yes", 0, 1, None])
def test_api_risk_budget_kill_switch_requires_an_actual_boolean(value):
    from datetime import datetime, timezone
    from pydantic import ValidationError
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest

    with pytest.raises(ValidationError, match="kill_switch_active"):
        PortfolioRiskBudgetRequest(
            account_equity=20_000,
            portfolio_risk_percent=1,
            open_risk_amount=0,
            kill_switch_active=value,
            candidates=[{
                "symbol": "STRICT-KILL",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
                "observed_at": datetime.now(timezone.utc).isoformat(),
            }],
        )


def test_api_risk_budget_accepts_explicit_boolean_kill_switch():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest

    request = PortfolioRiskBudgetRequest(
        account_equity=20_000,
        portfolio_risk_percent=1,
        open_risk_amount=0,
        kill_switch_active=True,
        candidates=[{
            "symbol": "STRICT-KILL-ON",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    assert request.kill_switch_active is True


@pytest.mark.parametrize("value", ["false", "true", "yes", 0, 1, None])
def test_domain_allocator_rejects_non_boolean_kill_switch_values(value):
    with pytest.raises(ValueError, match="kill_switch_active must be a boolean"):
        allocate_portfolio_risk({
            "account_equity": 100_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "kill_switch_active": value,
            "candidates": [{
                "symbol": "STRICT-KILL",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
            }],
        })


def test_domain_allocator_accepts_explicit_boolean_kill_switch_values():
    for value in (True, False):
        result = allocate_portfolio_risk({
            "account_equity": 100_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "kill_switch_active": value,
            "candidates": [{
                "symbol": "STRICT-KILL",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
            }],
        })
        assert result["status"] == ("HALTED" if value else "ALLOCATED")
        assert result["allocations"][0]["decision"] == ("NO_TRADE" if value else "PAPER_SIZING_CANDIDATE")

@pytest.mark.parametrize(
    "field,value",
    [
        ("account_equity", True),
        ("portfolio_risk_percent", False),
        ("open_risk_amount", True),
    ],
)
def test_boolean_portfolio_amounts_are_not_coerced_to_numbers(field, value):
    payload = {
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "BOOL-AMOUNT",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    }
    payload[field] = value
    with pytest.raises(ValueError, match="not boolean"):
        allocate_portfolio_risk(payload)


@pytest.mark.parametrize(
    "field,value",
    [
        ("entry_price", True),
        ("stop_price", False),
        ("multiplier", True),
        ("quantity_step", False),
        ("expected_edge_bps", True),
        ("estimated_cost_bps", False),
        ("confidence", True),
    ],
)
def test_boolean_candidate_numbers_are_not_coerced_to_numbers(field, value):
    candidate = {
        "symbol": "BOOL-CANDIDATE",
        "entry_price": 100,
        "stop_price": 95,
        "expected_edge_bps": 100,
    }
    candidate[field] = value
    with pytest.raises(ValueError, match="not boolean"):
        allocate_portfolio_risk({
            "account_equity": 10_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [candidate],
        })


def test_api_derives_group_exposure_from_open_positions_before_sizing():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000,
        portfolio_risk_percent=1,
        max_position_percent=100,
        max_group_exposure_percent=1,
        open_positions=[{
            "symbol": "HELD", "quantity": 9, "average_cost": 100,
            "stop_price": 95, "multiplier": 1, "exposure_group": " tech ",
        }],
        candidates=[{
            "symbol": "NEW", "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 100, "confidence": 1,
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "exposure_group": "TECH",
        }],
    )

    result = portfolio_risk_budget(request)
    allocation = result["allocations"][0]
    assert float(result["open_stop_risk"]["total_stop_risk"]) == pytest.approx(45)
    assert allocation["exposure_group"] == "TECH"
    assert allocation["units"] == 1
    assert allocation["notional"] == 100


def test_api_rejects_duplicate_normalized_group_snapshot_keys():
    from datetime import datetime, timezone
    from fastapi import HTTPException
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=100_000,
        portfolio_risk_percent=1,
        max_group_exposure_percent=1,
        open_positions=[{
            "symbol": "HELD", "quantity": 10, "average_cost": 100,
            "stop_price": 95, "multiplier": 1, "exposure_group": "TECH",
        }],
        existing_group_exposure_amounts={"TECH": 1_000, " tech ": 1_000},
        candidates=[{
            "symbol": "NEW", "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 100,
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "exposure_group": "TECH",
        }],
    )

    with pytest.raises(HTTPException, match="duplicate or blank group keys"):
        portfolio_risk_budget(request)



@pytest.mark.parametrize("group", [True, False, 1, 12.5, [], {}])
def test_domain_allocator_rejects_non_text_candidate_exposure_group(group):
    with pytest.raises(ValueError, match="exposure_group must be text"):
        allocate_portfolio_risk({
            "account_equity": 10_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "max_group_exposure_percent": 25,
            "existing_group_exposure_amounts": {"TECH": 0},
            "candidates": [{
                "symbol": "BAD-GROUP",
                "exposure_group": group,
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
            }],
        })


@pytest.mark.parametrize("key", [True, 1, 12.5, None])
def test_domain_allocator_rejects_non_text_existing_group_keys(key):
    with pytest.raises(ValueError, match="Existing group exposure keys must be text"):
        allocate_portfolio_risk({
            "account_equity": 10_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "max_group_exposure_percent": 25,
            "existing_group_exposure_amounts": {key: 0},
            "candidates": [{
                "symbol": "GOOD-GROUP",
                "exposure_group": "TECH",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
            }],
        })


def test_domain_allocator_normalizes_text_exposure_groups_without_coercion():
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_group_exposure_percent": 25,
        "existing_group_exposure_amounts": {" tech ": 500},
        "candidates": [{
            "symbol": "GOOD-GROUP",
            "exposure_group": " Tech ",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    })
    assert result["allocations"][0]["exposure_group"] == "TECH"
    assert result["existing_group_exposure_amounts"] == {"TECH": 500.0}



@pytest.mark.parametrize("value", [True, False, 1, 12.5, [], {}])
def test_api_rejects_coerced_candidate_exposure_group(value):
    from datetime import datetime, timezone
    from pydantic import ValidationError
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest

    with pytest.raises(ValidationError, match="exposure_group"):
        PortfolioRiskBudgetRequest(
            account_equity=10_000,
            portfolio_risk_percent=1,
            open_risk_amount=0,
            candidates=[{
                "symbol": "STRICT-GROUP",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
                "observed_at": datetime.now(timezone.utc).isoformat(),
                "exposure_group": value,
            }],
        )


@pytest.mark.parametrize("value", [True, False, 1, 12.5, [], {}])
def test_api_rejects_coerced_open_position_exposure_group(value):
    from pydantic import ValidationError
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest

    with pytest.raises(ValidationError, match="exposure_group"):
        PortfolioRiskBudgetRequest(
            account_equity=10_000,
            portfolio_risk_percent=1,
            open_positions=[{
                "symbol": "HELD",
                "quantity": 1,
                "average_cost": 100,
                "stop_price": 95,
                "exposure_group": value,
            }],
            candidates=[{
                "symbol": "NEW",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
            }],
        )


@pytest.mark.parametrize("key", [True, 1, 12.5, None])
def test_api_rejects_non_text_existing_group_snapshot_keys_before_coercion(key):
    from pydantic import ValidationError
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest

    with pytest.raises(ValidationError, match="keys must be text strings"):
        PortfolioRiskBudgetRequest(
            account_equity=10_000,
            portfolio_risk_percent=1,
            open_risk_amount=0,
            max_group_exposure_percent=25,
            existing_group_exposure_amounts={key: 0},
            candidates=[{
                "symbol": "NEW",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
            }],
        )

def test_group_exposure_cap_is_shared_across_long_and_short_candidates():
    # A hedge is not a reason to net away gross concentration. Both legs
    # consume the same conservative group-notional allowance.
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 2,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "max_group_exposure_percent": 10,
        "existing_group_exposure_amounts": {"BANKING": 0},
        "candidates": [
            {
                "symbol": "BANK-LONG",
                "side": "LONG",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 200,
                "exposure_group": " banking ",
            },
            {
                "symbol": "BANK-SHORT",
                "side": "SHORT",
                "entry_price": 100,
                "stop_price": 105,
                "expected_edge_bps": 100,
                "exposure_group": "BANKING",
            },
        ],
    })

    allocations = {item["symbol"]: item for item in result["allocations"]}
    assert allocations["BANK-LONG"]["units"] == 10
    assert allocations["BANK-LONG"]["notional"] == 1_000
    assert allocations["BANK-SHORT"]["decision"] == "NO_TRADE"
    assert allocations["BANK-SHORT"]["reason"] == "GROUP_EXPOSURE_CAP_EXHAUSTED"
    assert allocations["BANK-SHORT"]["units"] == 0
    assert result["remaining_group_exposure_budgets"]["BANKING"] == 0


def test_api_routes_19_character_naive_timestamp_to_timezone_validator():
    from fastapi import HTTPException
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    # This is syntactically ISO-like and exactly 19 characters. Schema parsing
    # must not mask the domain validator's explicit timezone-aware requirement.
    request = PortfolioRiskBudgetRequest(
        account_equity=10_000,
        portfolio_risk_percent=1,
        open_risk_amount=0,
        candidates=[{
            "symbol": "NAIVE",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
            "observed_at": "2026-12-12T00:00:00",
        }],
    )
    with pytest.raises(HTTPException) as error:
        portfolio_risk_budget(request)
    assert error.value.status_code == 422
    assert "timezone-aware ISO-8601" in error.value.detail


@pytest.mark.parametrize("field", [
    "entry_price", "stop_price", "multiplier", "quantity_step",
    "max_position_percent", "max_risk_percent", "initial_margin_per_unit",
    "expected_edge_bps", "estimated_cost_bps", "stop_execution_cost_bps",
    "confidence", "max_data_age_seconds", "observed_spread_bps", "max_spread_bps",
])
def test_api_risk_candidate_rejects_boolean_numeric_values(field):
    from pydantic import ValidationError
    from app.trading_intelligence_api import RiskBudgetCandidate

    payload = {
        "symbol": "BOOL-GUARD",
        "entry_price": 100,
        "stop_price": 95,
        "expected_edge_bps": 100,
        "observed_at": "2026-12-12T00:00:00+00:00",
        field: True,
    }
    with pytest.raises(ValidationError, match="numeric, not boolean"):
        RiskBudgetCandidate(**payload)


@pytest.mark.parametrize("field", [
    "account_equity", "portfolio_risk_percent", "open_risk_amount",
    "max_position_percent", "max_new_notional_percent",
    "available_margin_amount", "max_total_exposure_percent",
    "existing_exposure_amount", "max_group_exposure_percent",
    "current_drawdown_percent", "max_drawdown_percent",
    "minimum_confidence", "minimum_net_edge_bps",
])
def test_api_portfolio_risk_request_rejects_boolean_numeric_values(field):
    from pydantic import ValidationError
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest

    payload = {
        "account_equity": 20_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "BOOL-GUARD",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    }
    payload[field] = True
    with pytest.raises(ValidationError, match="numeric, not boolean"):
        PortfolioRiskBudgetRequest(**payload)



def test_seeded_portfolio_batches_never_breach_shared_risk_exposure_group_or_margin_caps():
    """Exercise allocator invariants over varied multi-candidate portfolios."""
    import random
    from datetime import datetime, timezone

    observed_at = datetime.now(timezone.utc).isoformat()
    for seed in range(12):
        rng = random.Random(seed)
        groups = {"TECH": 1_000.0, "FINANCE": 2_000.0, "ENERGY": 3_000.0}
        candidates = []
        for index in range(9):
            entry = round(rng.uniform(40, 500), 2)
            distance = round(rng.uniform(0.5, 12), 2)
            multiplier = rng.choice([1, 2, 5])
            group = rng.choice(tuple(groups))
            candidates.append({
                "symbol": f"S{seed}-{index}",
                "entry_price": entry,
                "stop_price": round(entry - distance, 2),
                "multiplier": multiplier,
                "quantity_step": rng.choice([0.1, 0.5, 1.0]),
                "expected_edge_bps": rng.uniform(20, 300),
                "estimated_cost_bps": rng.uniform(0, 10),
                "confidence": rng.uniform(0.5, 1),
                "exposure_group": group,
                "initial_margin_per_unit": rng.uniform(100, 900),
                "margin_required": True,
                "observed_at": observed_at,
            })

        result = allocate_portfolio_risk({
            "account_equity": 100_000,
            "portfolio_risk_percent": 1.5,
            "open_risk_amount": 200,
            "max_position_percent": 12,
            "max_new_notional_percent": 50,
            "available_margin_amount": 50_000,
            "require_margin_metadata": True,
            "require_freshness_metadata": True,
            "max_total_exposure_percent": 60,
            "existing_exposure_amount": 10_000,
            "max_group_exposure_percent": 15,
            "existing_group_exposure_amounts": groups,
            "candidates": candidates,
        })

        allocations = result["allocations"]
        assert sum(item["risk_amount"] for item in allocations) <= 1_300 + 1e-7
        assert sum(item["notional"] for item in allocations) <= 50_000 + 1e-7
        assert 10_000 + sum(item["notional"] for item in allocations) <= 60_000 + 1e-7
        assert sum(item["estimated_initial_margin"] or 0 for item in allocations) <= 50_000 + 1e-7
        for group, existing in groups.items():
            allocated = sum(item["notional"] for item in allocations if item["exposure_group"] == group)
            assert existing + allocated <= 15_000 + 1e-7
        for item in allocations:
            assert item["units"] >= 0
            assert item["risk_amount"] >= 0
            assert item["notional"] >= 0
            assert item["decision"] in {"NO_TRADE", "PAPER_SIZING_CANDIDATE"}



def test_exposure_group_whitespace_and_case_normalization_matches_existing_groups():
    payload = {
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "max_group_exposure_percent": 50,
        "existing_group_exposure_amounts": {"  technology   services ": 4_999},
        "candidates": [{
            "symbol": "GROUP-NORMALIZE",
            "entry_price": 100,
            "stop_price": 99,
            "expected_edge_bps": 100,
            "exposure_group": " Technology Services ",
        }],
    }
    result = allocate_portfolio_risk(payload)
    allocation = result["allocations"][0]
    assert allocation["exposure_group"] == "TECHNOLOGY SERVICES"
    assert allocation["notional"] <= 1


def test_exposure_group_keys_colliding_after_whitespace_normalization_are_rejected():
    with pytest.raises(ValueError, match="duplicate group keys after normalization"):
        allocate_portfolio_risk({
            "account_equity": 10_000,
            "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "max_group_exposure_percent": 50,
            "existing_group_exposure_amounts": {
                "Technology Services": 0,
                " technology   services ": 0,
            },
            "candidates": [{
                "symbol": "GROUP-DUPLICATE",
                "entry_price": 100,
                "stop_price": 99,
                "expected_edge_bps": 100,
                "exposure_group": "Technology Services",
            }],
        })


def test_allocation_response_preserves_sub_cent_notional_and_stop_risk_precision():
    # The allocator may be used for instruments whose quote currency and
    # contract units are far below one major currency unit. API rounding must
    # not turn a non-zero sized candidate into an apparent zero-risk trade.
    result = allocate_portfolio_risk({
        "account_equity": 1e-12,
        "portfolio_risk_percent": 0.05,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "max_new_notional_percent": 100,
        "candidates": [{
            "symbol": "TINY",
            "entry_price": 1e-15,
            "stop_price": 5e-16,
            "quantity_step": 1,
            "expected_edge_bps": 100,
            "confidence": 1,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "PAPER_SIZING_CANDIDATE"
    assert allocation["units"] == 1
    assert allocation["notional"] == pytest.approx(1e-15)
    assert allocation["risk_per_unit"] == pytest.approx(5e-16)
    assert allocation["risk_amount"] == pytest.approx(5e-16)
    assert allocation["notional"] > 0
    assert allocation["risk_amount"] > 0


@pytest.mark.parametrize("payload,field", [
    (
        {
            "account_equity": 1e308, "portfolio_risk_percent": 10,
            "open_risk_amount": 0,
            "candidates": [{"symbol": "X", "entry_price": 100, "stop_price": 90,
                            "expected_edge_bps": 100}],
        },
        "derived portfolio risk budget",
    ),
    (
        {
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0,
            "candidates": [{"symbol": "X", "entry_price": 1e308, "stop_price": 5e307,
                            "multiplier": 10, "expected_edge_bps": 100}],
        },
        "derived entry notional per unit",
    ),
])
def test_finite_inputs_that_overflow_derived_portfolio_or_unit_amounts_fail_closed(payload, field):
    with pytest.raises(ValueError, match=field):
        allocate_portfolio_risk(payload)


def test_tiny_stop_distance_is_bounded_by_notional_cap_before_quantity_is_returned():
    # The unconstrained stop-risk quantity is too large for binary64, but the
    # independently finite notional ceiling is tighter. The allocator must
    # apply that ceiling and return a finite paper-sizing candidate rather than
    # rejecting a safe capped result or emitting infinity.
    import math

    result = allocate_portfolio_risk({
        "account_equity": 10_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0, "max_position_percent": 100,
        "candidates": [{
            "symbol": "TINY-RISK", "entry_price": 1e-300,
            "stop_price": 9.99999999999999e-301,
            "expected_edge_bps": 100,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "PAPER_SIZING_CANDIDATE"
    assert math.isfinite(allocation["units"])
    assert math.isfinite(allocation["notional"])
    assert allocation["notional"] <= 10_000
    assert math.isfinite(allocation["risk_amount"])


def test_allocation_response_preserves_candidate_stop_price():
    result = allocate_portfolio_risk({
        "account_equity": 10_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "STOP-ECHO",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
            "confidence": 1,
        }],
    })
    allocation = result["allocations"][0]
    assert allocation["decision"] == "PAPER_SIZING_CANDIDATE"
    assert allocation["entry_price"] == 100
    assert allocation["stop_price"] == 95



def test_api_allocation_response_preserves_entry_and_stop_prices():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget

    request = PortfolioRiskBudgetRequest(
        account_equity=25_000,
        portfolio_risk_percent=1,
        open_risk_amount=0,
        max_position_percent=100,
        candidates=[{
            "symbol": "API-STOP-ECHO",
            "entry_price": 123.45,
            "stop_price": 117.25,
            "expected_edge_bps": 125,
            "confidence": 1,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }],
    )

    response = portfolio_risk_budget(request)
    allocation = response["allocations"][0]
    assert response["live_execution"] is False
    assert allocation["decision"] == "PAPER_SIZING_CANDIDATE"
    assert allocation["entry_price"] == pytest.approx(123.45)
    assert allocation["stop_price"] == pytest.approx(117.25)



def test_tick_alignment_uses_decimal_price_precision_at_large_notional():
    payload = {
        "account_equity": 1_000_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "HIGHVALUE",
            "entry_price": 1_000_000_000_000,
            "stop_price": 999_999_999_999.5,
            "tick_size": 1,
            "expected_edge_bps": 100,
        }],
    }
    # A tolerance proportional to the number of ticks previously grew to
    # thousands of ticks at this price and incorrectly accepted this stop.
    with pytest.raises(ValueError, match="stop_price must align to tick_size"):
        allocate_portfolio_risk(payload)


def test_decimal_tick_alignment_accepts_exact_decimal_increment():
    result = allocate_portfolio_risk({
        "account_equity": 1_000_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "DECIMALTICK",
            "entry_price": 0.3,
            "stop_price": 0.2,
            "tick_size": 0.1,
            "expected_edge_bps": 100,
        }],
    })
    assert result["allocations"][0]["decision"] == "PAPER_SIZING_CANDIDATE"


def test_tick_alignment_handles_extreme_decimal_quotients_without_context_errors():
    # The exact quotient has hundreds of digits. Decimal's context-limited
    # remainder can raise InvalidOperation here; validation must still return
    # a deterministic aligned/unaligned decision.
    aligned = allocate_portfolio_risk({
        "account_equity": 1_000_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "EXTREME-ALIGNED",
            "entry_price": 9e300,
            "stop_price": 6e300,
            "tick_size": 3e-300,
            "expected_edge_bps": 100,
        }],
    })
    # Tick validation succeeded: the candidate then fails at the shared
    # notional ceiling because its notional dwarfs the account. This proves
    # the extreme decimal ratio did not raise or get rejected as off-grid.
    assert aligned["allocations"][0]["reason"] == "AGGREGATE_NEW_NOTIONAL_CAP_EXHAUSTED"
    assert aligned["allocations"][0]["units"] == 0

    unaligned = {
        "account_equity": 1_000_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "candidates": [{
            "symbol": "EXTREME-UNALIGNED",
            "entry_price": 1e300,
            "stop_price": 9e299,
            "tick_size": 3e-300,
            "expected_edge_bps": 100,
        }],
    }
    with pytest.raises(ValueError, match="entry_price must align to tick_size"):
        allocate_portfolio_risk(unaligned)


def test_minimum_reward_risk_ratio_abstains_after_costs_and_reports_ratio():
    base = {
        "account_equity": 100_000, "portfolio_risk_percent": 1,
        "open_risk_amount": 0, "minimum_reward_risk_ratio": 0.5,
        "candidates": [{"symbol": "RRLOW", "entry_price": 100, "stop_price": 95,
                        "expected_edge_bps": 100, "estimated_cost_bps": 80,
                        "confidence": 0.9}],
    }
    blocked = allocate_portfolio_risk(base)["allocations"][0]
    assert blocked["decision"] == "NO_TRADE"
    assert blocked["reason"] == "REWARD_RISK_BELOW_MINIMUM"
    assert blocked["risk_distance_bps"] == pytest.approx(500)
    assert blocked["reward_risk_ratio"] == pytest.approx(0.04)
    passing = allocate_portfolio_risk({**base, "minimum_reward_risk_ratio": 0.03})["allocations"][0]
    assert passing["decision"] == "PAPER_SIZING_CANDIDATE"
    assert passing["reward_risk_ratio"] == pytest.approx(0.04)


@pytest.mark.parametrize("minimum", [-0.01, 1000.01, float("nan"), float("inf")])
def test_minimum_reward_risk_ratio_must_be_finite_and_bounded(minimum):
    with pytest.raises(ValueError, match="minimum_reward_risk_ratio"):
        allocate_portfolio_risk({
            "account_equity": 10_000, "portfolio_risk_percent": 1,
            "open_risk_amount": 0, "minimum_reward_risk_ratio": minimum,
            "candidates": [{"symbol": "RRBAD", "entry_price": 100,
                            "stop_price": 95, "expected_edge_bps": 100}],
        })


def test_risk_budget_api_exposes_minimum_reward_risk_ratio():
    from datetime import datetime, timezone
    from app.trading_intelligence_api import PortfolioRiskBudgetRequest, portfolio_risk_budget
    request = PortfolioRiskBudgetRequest(
        account_equity=10_000, portfolio_risk_percent=1, open_risk_amount=0,
        minimum_reward_risk_ratio=0.5,
        candidates=[{"symbol": "RRAPI", "entry_price": 100, "stop_price": 95,
                     "expected_edge_bps": 100, "estimated_cost_bps": 80,
                     "observed_at": datetime.now(timezone.utc).isoformat()}],
    )
    response = portfolio_risk_budget(request)
    assert response["minimum_reward_risk_ratio"] == 0.5
    assert response["allocations"][0]["decision"] == "NO_TRADE"
    assert response["allocations"][0]["reason"] == "REWARD_RISK_BELOW_MINIMUM"
