from datetime import datetime, timedelta, timezone

import pytest

from trading_intelligence.order_book import evaluate_two_venue_depth


NOW = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)
BUY_ASKS = [[100.0, 10.0]]
SELL_BIDS = [[101.0, 10.0]]


def evaluate(buy_at, sell_at, **kwargs):
    return evaluate_two_venue_depth(
        BUY_ASKS,
        SELL_BIDS,
        1,
        require_quote_timestamps=True,
        buy_observed_at=buy_at,
        sell_observed_at=sell_at,
        now=NOW,
        **kwargs,
    )


def test_fresh_synchronized_quotes_can_pass_freshness_gate():
    result = evaluate(NOW - timedelta(seconds=2), NOW - timedelta(seconds=2))
    assert result["decision"] == "DEPTH_COMPLETE"
    assert result["quote_freshness"]["valid"] is True
    assert result["quote_freshness"]["skew_seconds"] == 0


@pytest.mark.parametrize(
    ("buy_at", "sell_at", "reason"),
    [
        (None, NOW, "QUOTE_TIMESTAMP_EVIDENCE_MISSING"),
        (NOW - timedelta(seconds=6), NOW - timedelta(seconds=2), "QUOTE_DATA_STALE"),
        (NOW - timedelta(seconds=1), NOW - timedelta(seconds=3), "QUOTE_TIMESTAMP_SKEW_EXCEEDED"),
        (NOW + timedelta(seconds=1), NOW + timedelta(seconds=1), "QUOTE_TIMESTAMP_IN_FUTURE"),
    ],
)
def test_unreliable_quote_timing_fails_closed_even_with_positive_gross_edge(
    buy_at, sell_at, reason
):
    result = evaluate(buy_at, sell_at)
    assert result["gross_edge_bps"] > 0
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == reason
    assert result["quote_freshness"]["valid"] is False


@pytest.mark.parametrize("timestamp", ["2026-12-13T09:00:00", "not-a-timestamp"])
def test_naive_or_malformed_quote_timestamps_are_rejected(timestamp):
    with pytest.raises(ValueError):
        evaluate(timestamp, NOW.isoformat())


def test_timestamp_limits_reject_boolean_and_non_finite_values():
    with pytest.raises(ValueError):
        evaluate(NOW, NOW, max_quote_age_seconds=True)
    with pytest.raises(ValueError):
        evaluate(NOW, NOW, max_quote_skew_seconds=float("nan"))


def test_freshness_disabled_preserves_legacy_offline_fixture_behavior():
    result = evaluate_two_venue_depth(BUY_ASKS, SELL_BIDS, 1)
    assert result["decision"] == "DEPTH_COMPLETE"
    assert result["quote_freshness"]["source"] == "NOT_REQUIRED"



def test_any_future_quote_timestamp_is_rejected_without_clock_skew_grace():
    result = evaluate(NOW + timedelta(microseconds=1), NOW)
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "QUOTE_TIMESTAMP_IN_FUTURE"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("max_quote_age_seconds", -0.01),
        ("max_quote_skew_seconds", -0.01),
    ],
)
def test_negative_freshness_limits_are_rejected(field, value):
    with pytest.raises(ValueError):
        evaluate(NOW, NOW, **{field: value})


def test_partial_timestamp_evidence_fails_closed_even_when_timestamps_are_optional():
    result = evaluate_two_venue_depth(
        BUY_ASKS,
        SELL_BIDS,
        1,
        buy_observed_at=NOW,
    )
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "QUOTE_TIMESTAMP_EVIDENCE_MISSING"
    assert result["quote_freshness"]["valid"] is False


def test_zero_age_and_zero_skew_limits_accept_exactly_matching_observation_times():
    result = evaluate(
        NOW,
        NOW,
        max_quote_age_seconds=0,
        max_quote_skew_seconds=0,
    )
    assert result["decision"] == "DEPTH_COMPLETE"
    assert result["quote_freshness"]["buy_age_seconds"] == 0
    assert result["quote_freshness"]["skew_seconds"] == 0


@pytest.mark.parametrize(
    ("buy_at", "sell_at"),
    [
        (NOW + timedelta(microseconds=1), NOW),
        (NOW - timedelta(seconds=6), NOW - timedelta(seconds=2)),
        (NOW - timedelta(seconds=1), NOW - timedelta(seconds=3)),
    ],
)
def test_invalid_quote_timing_suppresses_all_quote_currency_pnl(buy_at, sell_at):
    result = evaluate(buy_at, sell_at)

    assert result["decision"] == "NO_TRADE"
    assert result["complete"] is True
    assert result["gross_edge_bps"] > 0
    for field in (
        "buy_notional",
        "sell_notional",
        "gross_pnl_quote",
        "estimated_buy_fee_quote",
        "estimated_sell_fee_quote",
        "estimated_slippage_quote",
        "estimated_net_pnl_quote",
    ):
        assert result[field] is None
