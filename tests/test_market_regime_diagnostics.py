from datetime import datetime, timedelta, timezone

from trading_intelligence.market_regime import classify_market_regime


NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


def test_missing_timestamp_abstains():
    result = classify_market_regime([100 + i for i in range(40)], observed_at=None, now=NOW)
    assert result.decision == "NO_TRADE"
    assert result.reason == "TRUSTED_TIMESTAMP_REQUIRED"
    assert result.regime == "UNCLASSIFIED"


def test_stale_and_future_observations_abstain():
    closes = [100 + i * 0.1 for i in range(40)]
    stale = classify_market_regime(closes, observed_at=NOW - timedelta(minutes=10), now=NOW)
    future = classify_market_regime(closes, observed_at=NOW + timedelta(minutes=2), now=NOW)
    assert stale.reason == "STALE_OR_FUTURE_DATA"
    assert future.reason == "STALE_OR_FUTURE_DATA"
    assert stale.decision == future.decision == "NO_TRADE"


def test_invalid_and_insufficient_bars_abstain():
    short = classify_market_regime([100, 101], observed_at=NOW, now=NOW)
    invalid = classify_market_regime([100, 101, float("nan")] * 12,
                                     observed_at=NOW, now=NOW)
    assert short.reason == "INSUFFICIENT_OR_INVALID_BARS"
    assert invalid.reason == "INSUFFICIENT_OR_INVALID_BARS"


def test_sustained_directional_move_is_trend_label_not_trade_signal():
    closes = [100 + i for i in range(40)]
    result = classify_market_regime(closes, observed_at=NOW, now=NOW)
    assert result.regime == "TRENDING_UP"
    assert result.decision == "SCREEN_ONLY"
    assert result.trend_strength is not None and result.trend_strength > 0


def test_flat_low_volatility_series_is_mean_reverting_label():
    closes = [100 + (0.02 if i % 2 else 0) for i in range(40)]
    result = classify_market_regime(closes, observed_at=NOW, now=NOW)
    assert result.regime == "MEAN_REVERTING"
    assert result.decision == "SCREEN_ONLY"


def test_high_volatility_takes_precedence_over_trend():
    closes = [100.0]
    for i in range(1, 40):
        closes.append(closes[-1] * (1.12 if i % 2 else 0.88))
    result = classify_market_regime(closes, observed_at=NOW, now=NOW,
                                    volatility_threshold=0.35)
    assert result.regime == "HIGH_VOLATILITY"
    assert result.decision == "SCREEN_ONLY"


def test_naive_timestamp_and_clock_are_rejected():
    closes = [100 + i * 0.1 for i in range(40)]
    naive = classify_market_regime(closes, observed_at=datetime(2026, 12, 14), now=NOW)
    bad_clock = classify_market_regime(closes, observed_at=NOW, now=datetime(2026, 12, 14))
    assert naive.reason == "TRUSTED_TIMESTAMP_REQUIRED"
    assert bad_clock.reason == "AWARE_CLOCK_REQUIRED"


def test_extreme_finite_prices_with_overflowing_derived_trend_abstain():
    closes = [1e-308] + [1e308] * 39
    result = classify_market_regime(closes, observed_at=NOW, now=NOW)
    assert result.regime == "UNCLASSIFIED"
    assert result.decision == "NO_TRADE"
    assert result.reason == "NON_FINITE_DERIVED_METRIC"
    assert result.trend_strength is None
    assert result.annualized_volatility is None
