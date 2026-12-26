"""Regression for quantity-step precision versus serialized allocator units."""
import pytest

from trading_intelligence.risk_budget import allocate_portfolio_risk


def _payload(quantity_step):
    return {
        "account_equity": 10000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 20,
        "candidates": [{
            "symbol": "LOT",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
            "confidence": 0.8,
            "quantity_step": quantity_step,
        }],
    }


def test_allocator_rejects_quantity_step_finer_than_serialized_units():
    with pytest.raises(ValueError, match="precision must not exceed 8 decimal places"):
        allocate_portfolio_risk(_payload(0.000000001))


def test_allocator_accepts_eight_decimal_quantity_step():
    result = allocate_portfolio_risk(_payload(0.00000001))
    allocation = result["allocations"][0]
    assert allocation["decision"] == "PAPER_SIZING_CANDIDATE"
    scaled = allocation["units"] / 0.00000001
    assert scaled == pytest.approx(round(scaled), abs=1e-5)


@pytest.mark.parametrize(
    "entry,stop,tick_size",
    [
        (100.01, 95.00, 0.05),
        (100.00, 94.99, 0.05),
        (100.03, 95.01, 0.05),
    ],
)
def test_allocator_rejects_entry_or_stop_off_venue_tick(entry, stop, tick_size):
    payload = _payload(1)
    payload["candidates"][0].update({
        "entry_price": entry,
        "stop_price": stop,
        "tick_size": tick_size,
    })
    with pytest.raises(ValueError, match="must align to tick_size"):
        allocate_portfolio_risk(payload)


def test_allocator_accepts_prices_aligned_to_venue_tick():
    payload = _payload(1)
    payload["candidates"][0].update({
        "entry_price": 100.05,
        "stop_price": 95.00,
        "tick_size": 0.05,
    })
    result = allocate_portfolio_risk(payload)
    assert result["allocations"][0]["decision"] == "PAPER_SIZING_CANDIDATE"
    assert result["allocations"][0]["tick_size"] == 0.05


def test_group_exposure_cap_is_shared_across_ranked_candidates():
    payload = {
        "account_equity": 100_000,
        "portfolio_risk_percent": 2,
        "open_risk_amount": 0,
        "max_position_percent": 100,
        "max_group_exposure_percent": 5,
        "existing_group_exposure_amounts": {"technology": 0},
        "candidates": [
            {
                "symbol": "TECH-A", "entry_price": 100, "stop_price": 90,
                "expected_edge_bps": 200, "exposure_group": "Technology",
            },
            {
                "symbol": "TECH-B", "entry_price": 100, "stop_price": 90,
                "expected_edge_bps": 100, "exposure_group": " technology ",
            },
        ],
    }
    result = allocate_portfolio_risk(payload)
    first, second = result["allocations"]
    assert first["symbol"] == "TECH-A"
    assert first["notional"] == pytest.approx(5_000)
    assert second["decision"] == "NO_TRADE"
    assert second["reason"] == "GROUP_EXPOSURE_CAP_EXHAUSTED"
    assert result["remaining_group_exposure_budgets"]["TECHNOLOGY"] == pytest.approx(0)
