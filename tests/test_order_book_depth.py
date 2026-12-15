import pytest
from trading_intelligence.order_book import evaluate_two_venue_depth, walk_book


def test_buy_walk_consumes_multiple_ask_levels_and_computes_vwap():
    result = walk_book([[100, 2], [101, 3]], 4, side="buy")
    assert result["complete"] is True
    assert result["levels_consumed"] == 2
    assert result["average_price"] == pytest.approx(100.5)
    assert result["fills"] == [{"price": 100.0, "quantity": 2.0}, {"price": 101.0, "quantity": 2.0}]


def test_sell_walk_uses_best_bid_first():
    result = walk_book([[102, 1], [101, 4]], 3, side="sell")
    assert result["average_price"] == pytest.approx(101 + 1 / 3)


def test_insufficient_depth_does_not_extrapolate():
    result = walk_book([[100, 0.5]], 1, side="buy")
    assert result["complete"] is False
    assert result["filled_quantity"] == pytest.approx(0.5)
    assert result["unfilled_quantity"] == pytest.approx(0.5)
    assert result["reason"] == "ORDER_BOOK_DEPTH_INSUFFICIENT"

def test_tiny_but_real_depth_residual_is_not_promoted_to_complete_fill():
    # A tolerance-based completion check used to erase this residual.
    # Even sub-picounit residuals are still unfilled quantity, not a fill.
    result = walk_book([[100, 1 - 5e-13]], 1, side="buy")
    assert result["complete"] is False
    assert result["filled_quantity"] < result["requested_quantity"]
    assert result["unfilled_quantity"] > 0
    assert result["reason"] == "ORDER_BOOK_DEPTH_INSUFFICIENT"



def test_two_venue_depth_walk_uses_vwap_not_top_of_book():
    result = evaluate_two_venue_depth([[100, 1], [102, 1]], [[103, 1], [101, 1]], 2)
    assert result["buy"]["average_price"] == pytest.approx(101)
    assert result["sell"]["average_price"] == pytest.approx(102)
    assert result["gross_edge_bps"] == pytest.approx((102 / 101 - 1) * 10_000)
    assert result["net_edge_bps"] == pytest.approx(result["gross_edge_bps"])
    assert result["decision"] == "DEPTH_COMPLETE"


def test_two_venue_depth_requires_both_legs_to_complete():
    result = evaluate_two_venue_depth([[100, 2]], [[101, 0.5]], 1)
    assert result["decision"] == "NO_TRADE"
    assert result["gross_edge_bps"] is None
    assert result["net_edge_bps"] is None
    assert result["matched_quantity"] == pytest.approx(0.5)


def test_two_venue_depth_abstains_when_costs_consume_edge():
    result = evaluate_two_venue_depth(
        [[100, 1]], [[100.5, 1]], 1,
        buy_fee_bps=20, sell_fee_bps=20, slippage_bps=20,
    )
    assert result["gross_edge_bps"] == pytest.approx(50)
    # Buy fee is charged on 100.00 and sell fee on 100.50.
    assert result["estimated_cost_bps"] == pytest.approx(60.1)
    assert result["net_edge_bps"] == pytest.approx(-10.1)
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "NET_EDGE_BELOW_MINIMUM"


def test_two_venue_depth_requires_edge_above_configured_floor():
    result = evaluate_two_venue_depth(
        [[100, 1]], [[100.5, 1]], 1, minimum_net_edge_bps=50,
    )
    assert result["net_edge_bps"] == pytest.approx(50)
    assert result["decision"] == "NO_TRADE"


@pytest.mark.parametrize("field,value", [
    ("buy_fee_bps", -1), ("sell_fee_bps", float("nan")),
    ("slippage_bps", float("inf")), ("minimum_net_edge_bps", True),
    ("buy_fee_bps", 10001), ("minimum_net_edge_bps", "invalid"),
])
def test_invalid_cost_assumptions_fail_closed(field, value):
    with pytest.raises(ValueError):
        evaluate_two_venue_depth([[100, 1]], [[101, 1]], 1, **{field: value})


@pytest.mark.parametrize("levels,side", [
    ([[101, 1], [100, 1]], "buy"), ([[100, 1], [101, 1]], "sell"),
    ([[100, 1], [100, 2]], "buy"), ([[0, 1]], "buy"),
    ([[100, -1]], "buy"), ([[100, float("inf")]], "buy"),
])
def test_invalid_or_unsorted_levels_fail_closed(levels, side):
    with pytest.raises(ValueError):
        walk_book(levels, 1, side=side)


@pytest.mark.parametrize("quantity", [0, -1, float("nan"), float("inf"), True, "bad"])
def test_invalid_quantity_rejected(quantity):
    with pytest.raises(ValueError):
        walk_book([[100, 1]], quantity, side="buy")


def test_two_venue_depth_charges_each_fee_on_its_own_leg_notional():
    result = evaluate_two_venue_depth(
        [[100, 2]], [[110, 2]], 1,
        buy_fee_bps=100, sell_fee_bps=200, slippage_bps=0,
    )
    # Buy outlay = 100 * 1.01; sell proceeds = 110 * 0.98.
    expected_net = ((110 * 0.98 - 100 * 1.01) / 100) * 10_000
    assert result["net_edge_bps"] == pytest.approx(expected_net)
    assert result["estimated_cost_bps"] == pytest.approx(
        result["gross_edge_bps"] - expected_net
    )

@pytest.mark.parametrize(
    "buy_price,sell_price,buy_fee,sell_fee,slippage",
    [
        (80, 80.8, 0, 0, 0),
        (100, 103, 5, 17, 2.5),
        (125, 121, 12.5, 3, 4),
        (0.025, 0.026, 1, 35, 0.5),
    ],
)
def test_fee_and_slippage_cashflow_identity_for_asymmetric_legs(
    buy_price, sell_price, buy_fee, sell_fee, slippage
):
    result = evaluate_two_venue_depth(
        [[buy_price, 10]], [[sell_price, 10]], 2,
        buy_fee_bps=buy_fee,
        sell_fee_bps=sell_fee,
        slippage_bps=slippage,
    )
    buy_cash_per_unit = buy_price * (1 + buy_fee / 10_000)
    sell_cash_per_unit = sell_price * (1 - sell_fee / 10_000)
    expected_net = (
        (sell_cash_per_unit - buy_cash_per_unit) / buy_price * 10_000
        - slippage
    )
    assert result["net_edge_bps"] == pytest.approx(expected_net)
    assert result["estimated_cost_bps"] == pytest.approx(
        buy_fee + sell_fee * (sell_price / buy_price) + slippage
    )
    assert result["gross_edge_bps"] - result["net_edge_bps"] == pytest.approx(
        result["estimated_cost_bps"]
    )


def test_required_quote_timestamps_fail_closed_when_missing():
    result = evaluate_two_venue_depth(
        [[100, 1]], [[101, 1]], 1, require_quote_timestamps=True,
    )
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "QUOTE_TIMESTAMP_EVIDENCE_MISSING"
    assert result["quote_freshness"]["valid"] is False


def test_quote_freshness_accepts_recent_synchronized_timezone_aware_quotes():
    result = evaluate_two_venue_depth(
        [[100, 1]], [[101, 1]], 1,
        require_quote_timestamps=True,
        buy_observed_at="2026-12-13T08:00:00Z",
        sell_observed_at="2026-12-13T08:00:00.400Z",
        now="2026-12-13T08:00:01Z",
    )
    assert result["decision"] == "DEPTH_COMPLETE"
    assert result["quote_freshness"]["valid"] is True
    assert result["quote_freshness"]["skew_seconds"] == pytest.approx(0.4)


def test_quote_freshness_rejects_stale_leg_even_when_other_leg_is_fresh():
    result = evaluate_two_venue_depth(
        [[100, 1]], [[101, 1]], 1,
        require_quote_timestamps=True,
        buy_observed_at="2026-12-13T07:59:54Z",
        sell_observed_at="2026-12-13T08:00:00Z",
        now="2026-12-13T08:00:00Z",
        max_quote_age_seconds=5,
    )
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "QUOTE_DATA_STALE"


def test_quote_freshness_rejects_excessive_cross_venue_timestamp_skew():
    result = evaluate_two_venue_depth(
        [[100, 1]], [[101, 1]], 1,
        buy_observed_at="2026-12-13T08:00:00Z",
        sell_observed_at="2026-12-13T08:00:02Z",
        now="2026-12-13T08:00:02Z",
        max_quote_skew_seconds=1,
    )
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "QUOTE_TIMESTAMP_SKEW_EXCEEDED"


def test_quote_freshness_rejects_materially_future_dated_observation():
    result = evaluate_two_venue_depth(
        [[100, 1]], [[101, 1]], 1,
        require_quote_timestamps=True,
        buy_observed_at="2026-12-13T08:00:31Z",
        sell_observed_at="2026-12-13T08:00:00Z",
        now="2026-12-13T08:00:00Z",
    )
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "QUOTE_TIMESTAMP_IN_FUTURE"


@pytest.mark.parametrize("timestamp", [
    "2026-12-13T08:00:00", "not-a-timestamp",
])
def test_quote_freshness_rejects_naive_or_malformed_timestamps(timestamp):
    with pytest.raises(ValueError):
        evaluate_two_venue_depth(
            [[100, 1]], [[101, 1]], 1,
            buy_observed_at=timestamp,
            sell_observed_at="2026-12-13T08:00:00Z",
            now="2026-12-13T08:00:00Z",
        )


@pytest.mark.parametrize("value", [1, "true", None])
def test_quote_timestamp_policy_requires_strict_boolean(value):
    with pytest.raises(ValueError):
        evaluate_two_venue_depth(
            [[100, 1]], [[101, 1]], 1,
            require_quote_timestamps=value,
        )


@pytest.mark.parametrize(
    "levels,quantity",
    [
        ([[1e308, 2.0]], 2.0),  # price × size overflows
        ([[1e308 - 1e292, 1.0], [1e308, 1.0]], 2.0),  # accumulation overflows
    ],
)
def test_order_book_rejects_finite_inputs_whose_notional_overflows(levels, quantity):
    with pytest.raises(ValueError, match="notional exceeds finite numeric range"):
        walk_book(levels, quantity, side="buy")


def test_two_venue_depth_includes_ancillary_funding_borrow_and_tax_reserve():
    result = evaluate_two_venue_depth(
        [[100, 2]], [[101, 2]], 1,
        other_cost_bps=75,
    )
    assert result["gross_edge_bps"] == pytest.approx(100)
    assert result["estimated_cost_bps"] == pytest.approx(75)
    assert result["net_edge_bps"] == pytest.approx(25)
    assert result["estimated_other_cost_quote"] == pytest.approx(0.75)
    assert result["estimated_net_pnl_quote"] == pytest.approx(0.25)
    assert result["cost_assumptions"]["other_cost_bps_on_buy_notional"] == 75


def test_two_venue_depth_abstains_when_ancillary_costs_erase_edge():
    result = evaluate_two_venue_depth(
        [[100, 1]], [[100.5, 1]], 1,
        other_cost_bps=51,
    )
    assert result["gross_edge_bps"] == pytest.approx(50)
    assert result["net_edge_bps"] == pytest.approx(-1)
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "NET_EDGE_BELOW_MINIMUM"


def test_ancillary_costs_reject_boolean_and_out_of_range_values():
    for value in (True, -0.1, 10000.1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="other_cost_bps"):
            evaluate_two_venue_depth(
                [[100, 1]], [[101, 1]], 1, other_cost_bps=value,
            )


def test_partial_fill_quantity_is_not_lost_when_requested_size_is_huge():
    # Subtracting a tiny fill from a huge requested quantity can leave the
    # floating-point remainder unchanged. The fill must still be reported.
    result = walk_book([[100.0, 1.0]], 1e16, side="buy")
    assert result["complete"] is False
    assert result["filled_quantity"] == pytest.approx(1.0)
    assert result["unfilled_quantity"] == pytest.approx(1e16)
    assert result["average_price"] == pytest.approx(100.0)
    assert result["notional"] == pytest.approx(100.0)
    assert result["levels_consumed"] == 1
    assert result["reason"] == "ORDER_BOOK_DEPTH_INSUFFICIENT"
