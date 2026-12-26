import pytest

from portfolio.engine import PortfolioEngine


def portfolio():

    return [
        {
            "name": "Asset_A",
            "quantity": 10,
            "current_price": 5000,
            "cost_basis": 45000,
        },
        {
            "name": "Asset_B",
            "quantity": 20,
            "current_price": 2000,
            "cost_basis": 42000,
        },
        {
            "name": "Asset_C",
            "quantity": 50,
            "current_price": 500,
            "cost_basis": 25000,
        },
    ]


def test_valuation():

    result = PortfolioEngine.valuation(
        portfolio()
    )

    assert result["total_market_value"] == pytest.approx(
        115000,
        abs=0.01
    )

    assert result["total_cost_basis"] == pytest.approx(
        112000,
        abs=0.01
    )

    assert result["total_unrealized_pl"] == pytest.approx(
        3000,
        abs=0.01
    )


def test_position_weights():

    result = PortfolioEngine.valuation(
        portfolio()
    )

    weights = {
        item["name"]: item["weight_percent"]
        for item in result["positions"]
    }

    assert weights["Asset_A"] == pytest.approx(
        43.48,
        abs=0.01
    )

    assert weights["Asset_B"] == pytest.approx(
        34.78,
        abs=0.01
    )

    assert weights["Asset_C"] == pytest.approx(
        21.74,
        abs=0.01
    )


def test_concentration():

    valuation = PortfolioEngine.valuation(
        portfolio()
    )

    result = PortfolioEngine.concentration(
        valuation
    )

    assert result["largest_position_percent"] == pytest.approx(
        43.48,
        abs=0.01
    )

    assert result["high_concentration_flag"] is False


def test_high_concentration():

    assets = [
        {
            "name": "Asset_A",
            "quantity": 100,
            "current_price": 1000,
        },
        {
            "name": "Asset_B",
            "quantity": 10,
            "current_price": 100,
        },
    ]

    valuation = PortfolioEngine.valuation(
        assets
    )

    result = PortfolioEngine.concentration(
        valuation
    )

    assert result["high_concentration_flag"] is True
    assert result["largest_position_percent"] > 50


def test_volatility():

    returns = [
        0.01,
        -0.005,
        0.008,
        -0.012,
        0.006,
        0.004,
        -0.003,
        0.009,
        -0.007,
        0.005,
    ]

    result = PortfolioEngine.annualized_volatility(
        returns
    )

    assert result > 0


def test_sharpe():

    returns = [
        0.010,
        -0.005,
        0.008,
        -0.012,
        0.006,
        0.004,
        -0.003,
        0.009,
        -0.007,
        0.005,
    ]

    result = PortfolioEngine.sharpe_ratio(
        returns,
        risk_free_rate_annual=0.06,
    )

    assert isinstance(result, float)


def test_maximum_drawdown():

    returns = [
        0.10,
        -0.20,
        0.05,
        -0.10,
    ]

    result = PortfolioEngine.maximum_drawdown(
        returns
    )

    assert result > 0


def test_risk_report_without_history():

    result = PortfolioEngine.risk_report(
        assets=portfolio()
    )

    assert result["historical_risk"] is None
    assert "valuation" in result
    assert "concentration" in result


def test_risk_report_with_history():

    returns = [
        0.01,
        -0.005,
        0.008,
        -0.012,
        0.006,
        0.004,
    ]

    result = PortfolioEngine.risk_report(
        assets=portfolio(),
        periodic_returns=returns,
    )

    assert result["historical_risk"] is not None

    assert (
        result["historical_risk"]["observations"]
        == 6
    )


def test_historical_var_cvar_nearest_rank_and_tied_tail():
    returns = [0.10, 0.05, 0.02, 0.0, -0.01, -0.02, -0.03, -0.04, -0.05, -0.06]
    result = PortfolioEngine.historical_var_cvar(returns, 0.80)
    assert result["var_percent"] == pytest.approx(4.0)
    assert result["cvar_percent"] == pytest.approx(5.0)
    assert result["tail_observations"] == 3


def test_historical_var_cvar_includes_ties_at_tail_threshold():
    result = PortfolioEngine.historical_var_cvar([-0.05, -0.05, -0.04, 0.0, 0.10], 0.80)
    assert result["var_percent"] == pytest.approx(5.0)
    assert result["cvar_percent"] == pytest.approx(5.0)
    assert result["tail_observations"] == 2


def test_historical_var_cvar_rejects_invalid_confidence_and_nonfinite_returns():
    with pytest.raises(ValueError):
        PortfolioEngine.historical_var_cvar([0.01, 0.02], 1.0)
    with pytest.raises(ValueError):
        PortfolioEngine.historical_var_cvar([0.01, float("nan")], 0.95)


def test_risk_report_exposes_95_and_99_percent_loss_metrics():
    result = PortfolioEngine.risk_report(assets=portfolio(), periodic_returns=[0.01, -0.005, 0.008, -0.012, 0.006, 0.004])
    risk = result["historical_risk"]
    assert risk["historical_var_95_percent"] == pytest.approx(1.2)
    assert risk["historical_cvar_95_percent"] == pytest.approx(1.2)
    assert risk["historical_var_99_percent"] == pytest.approx(1.2)
    assert risk["historical_cvar_99_percent"] == pytest.approx(1.2)
    assert risk["sample_warning"]


def test_empty_portfolio():

    with pytest.raises(ValueError):
        PortfolioEngine.valuation([])


def test_negative_quantity():

    assets = [
        {
            "name": "BadAsset",
            "quantity": -1,
            "current_price": 100,
        }
    ]

    with pytest.raises(ValueError):
        PortfolioEngine.valuation(assets)


def test_insufficient_returns():

    with pytest.raises(ValueError):
        PortfolioEngine.annualized_volatility(
            [0.01]
        )


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf"), True])
def test_valuation_rejects_nonfinite_and_boolean_numeric_inputs(bad_value):
    assets = [{"name": "BadAsset", "quantity": 1, "current_price": bad_value}]
    with pytest.raises(ValueError):
        PortfolioEngine.valuation(assets)


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf"), True])
def test_valuation_rejects_invalid_cost_basis(bad_value):
    assets = [{"name": "BadAsset", "quantity": 1, "current_price": 100, "cost_basis": bad_value}]
    with pytest.raises(ValueError):
        PortfolioEngine.valuation(assets)


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf"), True])
def test_risk_metrics_reject_nonfinite_or_boolean_returns(bad_value):
    with pytest.raises(ValueError):
        PortfolioEngine.annualized_volatility([0.01, bad_value])


def test_sharpe_rejects_nonfinite_risk_free_rate():
    with pytest.raises(ValueError):
        PortfolioEngine.sharpe_ratio([0.01, -0.005], risk_free_rate_annual=float("nan"))


def test_maximum_drawdown_rejects_return_below_total_loss():
    with pytest.raises(ValueError):
        PortfolioEngine.maximum_drawdown([0.01, -1.01])
