import math
import pytest
from trading_intelligence.realized_volatility import estimate_realized_volatility


def test_realized_volatility_is_zero_for_constant_prices():
    result = estimate_realized_volatility([100, 100, 100, 100])
    assert result["return_observations"] == 3
    assert result["period_volatility"] == 0
    assert result["annualized_realized_volatility"] == 0
    assert result["forecast"] is False
    assert result["estimator"] == "sample"
    assert result["decay_half_life_periods"] is None


def test_realized_volatility_uses_sample_log_return_standard_deviation():
    prices = [100, 101, 99, 102, 100]
    result = estimate_realized_volatility(prices, periods_per_year=252)
    returns = [math.log(prices[i]) - math.log(prices[i - 1]) for i in range(1, len(prices))]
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


def test_ewma_uses_recursive_squared_log_returns_and_marks_forecast():
    prices = [100, 102, 101, 104, 103]
    returns = [math.log(prices[i]) - math.log(prices[i - 1]) for i in range(1, len(prices))]
    decay = 0.94
    variance = returns[0] ** 2
    for observed in returns[1:]:
        variance = decay * variance + (1 - decay) * observed**2
    result = estimate_realized_volatility(prices, estimator="ewma", decay_factor=decay)
    assert result["method"] == "EWMA_ONE_STEP_CONDITIONAL_VOLATILITY_FORECAST"
    assert result["forecast"] is True
    assert result["decay_factor"] == decay
    assert result["decay_half_life_periods"] == pytest.approx(math.log(0.5) / math.log(decay))
    assert result["period_volatility"] == pytest.approx(math.sqrt(variance))
    assert result["annualized_realized_volatility"] == pytest.approx(math.sqrt(variance * 252))


def test_ewma_is_scale_invariant_and_constant_prices_have_zero_forecast():
    a = estimate_realized_volatility([100, 102, 99, 103], estimator="ewma")
    b = estimate_realized_volatility([1000, 1020, 990, 1030], estimator="ewma")
    flat = estimate_realized_volatility([100, 100, 100], estimator="ewma")
    assert a["annualized_realized_volatility"] == pytest.approx(b["annualized_realized_volatility"])
    assert flat["annualized_realized_volatility"] == 0
    assert flat["forecast"] is True


@pytest.mark.parametrize("estimator", ["GARCH", "sample ", "", None, True])
def test_realized_volatility_rejects_unknown_estimators(estimator):
    with pytest.raises(ValueError):
        estimate_realized_volatility([100, 101, 99], estimator=estimator)


@pytest.mark.parametrize("decay", [True, 0.49, 1, float("nan"), float("inf"), "bad"])
def test_realized_volatility_rejects_invalid_ewma_decay(decay):
    with pytest.raises(ValueError):
        estimate_realized_volatility([100, 101, 99], estimator="ewma", decay_factor=decay)


def test_extreme_finite_price_ratio_does_not_overflow_log_return():
    prices = [1e-308, 1e308, 1e-308]
    for estimator in ("sample", "ewma"):
        result = estimate_realized_volatility(prices, estimator=estimator)
        assert math.isfinite(result["period_volatility"])
        assert math.isfinite(result["annualized_realized_volatility"])
