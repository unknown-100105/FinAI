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


def test_two_venue_depth_walk_uses_vwap_not_top_of_book():
    result = evaluate_two_venue_depth([[100, 1], [102, 1]], [[103, 1], [101, 1]], 2)
    assert result["buy"]["average_price"] == pytest.approx(101)
    assert result["sell"]["average_price"] == pytest.approx(102)
    assert result["gross_edge_bps"] == pytest.approx((102 / 101 - 1) * 10_000)


def test_two_venue_depth_requires_both_legs_to_complete():
    result = evaluate_two_venue_depth([[100, 2]], [[101, 0.5]], 1)
    assert result["decision"] == "NO_TRADE"
    assert result["gross_edge_bps"] is None
    assert result["matched_quantity"] == pytest.approx(0.5)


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
