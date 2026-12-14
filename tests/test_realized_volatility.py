import math

import pytest

from trading_intelligence.realized_volatility import estimate_realized_volatility


def test_realized_volatility_is_zero_for_constant_prices():
    result = estimate_realized_volatility([100, 100, 100, 100])
    assert result["return_observations"] == 3
    assert result["period_volatility"] == 0
    assert result["annualized_realized_volatility"] == 0
    assert result["forecast"] is False


def test_realized_volatility_uses_sample_log_return_standard_deviation():
    prices = [100, 101, 99, 102, 100]
    result = estimate_realized_volatility(prices, periods_per_year=252)
    returns = [math.log(prices[i] / prices[i - 1]) for i in range(1, len(prices))]
    expected = math.sqrt(sum((x - sum(returns) / len(returns)) ** 2 for x in returns) / (len(returns) - 1))
    assert result["period_volatility"] == pytest.approx(expected)
    assert result["annualized_realized_volatility"] == pytest.approx(expected * math.sqrt(252))


@pytest.mark.parametrize("prices", [[100, 101], [], [100, 0, 101], [100, -1, 101], [100, float("nan"), 101], [100, float("inf"), 101], [100, True, 101]])
def test_realized_volatility_rejects_insufficient_or_invalid_prices(prices):
    with pytest.raises(ValueError):
        estimate_realized_volatility(prices)


@pytest.mark.parametrize("periods", [True, 0, -1, float("nan"), float("inf"), 1_000_001, "bad"])
def test_realized_volatility_rejects_invalid_annualization(periods):
    with pytest.raises(ValueError):
        estimate_realized_volatility([100, 101, 99], periods_per_year=periods)


def test_realized_volatility_is_scale_invariant():
    a = estimate_realized_volatility([100, 102, 99, 103])
    b = estimate_realized_volatility([1000, 1020, 990, 1030])
    assert a["annualized_realized_volatility"] == pytest.approx(b["annualized_realized_volatility"])
