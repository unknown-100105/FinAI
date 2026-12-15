"""Regression invariants for two-venue arbitrage accounting."""

from datetime import datetime, timedelta, timezone

import pytest

from trading_intelligence.order_book import evaluate_two_venue_depth


def _books():
    # Deliberately asymmetric leg notionals make fee-base mistakes visible.
    return (
        [{"price": 100.0, "size": 2.0}, {"price": 101.0, "size": 2.0}],
        [{"price": 103.0, "size": 1.0}, {"price": 102.0, "size": 3.0}],
    )


def test_asymmetric_leg_fees_and_slippage_reconcile_to_reported_net_edge():
    asks, bids = _books()
    result = evaluate_two_venue_depth(
        asks,
        bids,
        3.0,
        buy_fee_bps=12.5,
        sell_fee_bps=27.0,
        slippage_bps=8.0,
        minimum_net_edge_bps=0.0,
    )

    assert result["decision"] == "DEPTH_COMPLETE"
    implied_net_edge = (
        result["estimated_net_pnl_quote"] / result["buy_notional"] * 10_000
    )
    assert result["net_edge_bps"] == pytest.approx(implied_net_edge, abs=1e-7)
    assert result["estimated_buy_fee_quote"] == pytest.approx(
        result["buy_notional"] * 12.5 / 10_000
    )
    assert result["estimated_sell_fee_quote"] == pytest.approx(
        result["sell_notional"] * 27.0 / 10_000
    )


def test_partial_depth_never_emits_partial_cash_pnl_or_tradeable_edge():
    asks, bids = _books()
    result = evaluate_two_venue_depth(
        asks, bids, 5.0, buy_fee_bps=10, sell_fee_bps=20
    )

    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "ORDER_BOOK_DEPTH_INSUFFICIENT"
    assert result["net_edge_bps"] is None
    assert result["estimated_net_pnl_quote"] is None
    assert result["buy_notional"] is None
    assert result["sell_notional"] is None


def test_stale_quote_keeps_diagnostics_but_suppresses_pnl():
    asks, bids = _books()
    now = datetime.now(timezone.utc)
    result = evaluate_two_venue_depth(
        asks,
        bids,
        1.0,
        require_quote_timestamps=True,
        buy_observed_at=(now - timedelta(seconds=10)).isoformat(),
        sell_observed_at=(now - timedelta(seconds=10)).isoformat(),
        now=now,
        max_quote_age_seconds=5,
    )

    assert result["complete"] is True
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "QUOTE_DATA_STALE"
    assert result["gross_edge_bps"] is not None
    assert result["net_edge_bps"] is not None
    assert result["estimated_net_pnl_quote"] is None
    assert result["buy_notional"] is None


def test_order_book_depth_is_bounded_before_level_parsing():
    # Prevent an untrusted research request from forcing unbounded parsing.
    from trading_intelligence.order_book import MAX_ORDER_BOOK_LEVELS, walk_book

    with pytest.raises(ValueError, match="must not exceed"):
        walk_book([(100.0, 1.0)] * (MAX_ORDER_BOOK_LEVELS + 1), 1.0, side="buy")


def test_order_book_accepts_exactly_the_configured_level_limit():
    from trading_intelligence.order_book import MAX_ORDER_BOOK_LEVELS, walk_book

    levels = [(100.0 + index, 1.0) for index in range(MAX_ORDER_BOOK_LEVELS)]
    result = walk_book(levels, 1.0, side="buy")
    assert result["complete"] is True
    assert result["levels_consumed"] == 1


@pytest.mark.parametrize("invalid_side", [[], {}, None, 1])
def test_walk_book_rejects_non_string_side_with_value_error(invalid_side):
    from trading_intelligence.order_book import walk_book

    with pytest.raises(ValueError, match="side must be"):
        walk_book([(100.0, 1.0)], 1.0, side=invalid_side)


@pytest.mark.parametrize(
    "buy_price,sell_price",
    [(1e-308, 1e308), (1e308, 1e-308)],
)
def test_two_venue_depth_rejects_non_finite_edge_arithmetic(buy_price, sell_price):
    from trading_intelligence.order_book import evaluate_two_venue_depth

    with pytest.raises(ValueError, match="finite numeric range"):
        evaluate_two_venue_depth(
            [(buy_price, 1.0)],
            [(sell_price, 1.0)],
            1.0,
        )


def test_two_venue_depth_rejects_non_finite_quote_pnl_arithmetic():
    from trading_intelligence.order_book import evaluate_two_venue_depth

    with pytest.raises(ValueError, match="finite numeric range"):
        evaluate_two_venue_depth(
            [(1e308, 1.0)],
            [(1e308, 1.0)],
            1.0,
            buy_fee_bps=10_000,
        )


def test_walk_book_preserves_valid_sub_picounit_prices_and_notionals():
    from trading_intelligence.order_book import walk_book

    result = walk_book([(1e-308, 1.0)], 1.0, side="buy")
    assert result["complete"] is True
    assert result["average_price"] == 1e-308
    assert result["notional"] == 1e-308

def test_component_cost_reserves_reconcile_to_cash_pnl_and_net_edge():
    result = evaluate_two_venue_depth(
        [[100.0, 4.0]],
        [[101.0, 4.0]],
        2.0,
        buy_fee_bps=10.0,
        sell_fee_bps=20.0,
        slippage_bps=5.0,
        other_cost_bps=2.0,
        funding_cost_bps=3.0,
        borrow_cost_bps=4.0,
        tax_cost_bps=5.0,
        transfer_cost_bps=6.0,
    )

    reserve_fields = (
        "estimated_other_cost_quote",
        "estimated_funding_cost_quote",
        "estimated_borrow_cost_quote",
        "estimated_tax_cost_quote",
        "estimated_transfer_cost_quote",
    )
    assert result["decision"] == "DEPTH_COMPLETE"
    assert sum(result[name] for name in reserve_fields) == pytest.approx(
        result["buy_notional"] * 20.0 / 10_000
    )
    cash_pnl = (
        result["gross_pnl_quote"]
        - result["estimated_buy_fee_quote"]
        - result["estimated_sell_fee_quote"]
        - result["estimated_slippage_quote"]
        - sum(result[name] for name in reserve_fields)
    )
    assert result["estimated_net_pnl_quote"] == pytest.approx(cash_pnl)
    assert result["net_edge_bps"] == pytest.approx(
        cash_pnl / result["buy_notional"] * 10_000
    )


def test_combined_ancillary_reserves_are_bounded_after_aggregation():
    # Every component is individually within range, but the combined reserve
    # exceeds 10000 bps and must be rejected before a result is emitted.
    with pytest.raises(ValueError, match="combined ancillary costs"):
        evaluate_two_venue_depth(
            [[100.0, 1.0]],
            [[101.0, 1.0]],
            1.0,
            other_cost_bps=2500,
            funding_cost_bps=2500,
            borrow_cost_bps=2500,
            tax_cost_bps=2500,
            transfer_cost_bps=1,
        )


@pytest.mark.parametrize(
    "field",
    [
        "funding_cost_bps",
        "borrow_cost_bps",
        "tax_cost_bps",
        "transfer_cost_bps",
    ],
)
def test_each_component_reserve_rejects_boolean_coercion(field):
    with pytest.raises(ValueError, match=field):
        evaluate_two_venue_depth(
            [[100.0, 1.0]],
            [[101.0, 1.0]],
            1.0,
            **{field: True},
        )



def test_small_quote_currency_pnl_retains_precision_instead_of_rounding_to_zero():
    result = evaluate_two_venue_depth(
        [[1e-15, 1.0]],
        [[1.01e-15, 1.0]],
        1.0,
    )

    assert result["decision"] == "DEPTH_COMPLETE"
    assert result["buy_notional"] == pytest.approx(1e-15)
    assert result["sell_notional"] == pytest.approx(1.01e-15)
    assert result["gross_pnl_quote"] == pytest.approx(1e-17)
    assert result["estimated_net_pnl_quote"] == pytest.approx(1e-17)
    assert result["net_edge_bps"] == pytest.approx(
        result["estimated_net_pnl_quote"] / result["buy_notional"] * 10_000
    )


def test_reported_net_edge_preserves_precision_used_by_strict_decision_gate():
    # The raw spread is positive but smaller than the old 8-decimal-bps
    # presentation rounding. A DEPTH_COMPLETE decision must not report zero.
    result = evaluate_two_venue_depth(
        [[1.0, 1.0]],
        [[1.0 + 1e-13, 1.0]],
        1.0,
        minimum_net_edge_bps=0.0,
    )

    assert result["decision"] == "DEPTH_COMPLETE"
    assert result["net_edge_bps"] > 0.0
    assert result["gross_edge_bps"] == result["net_edge_bps"]
    assert result["estimated_cost_bps"] == 0.0
