import pytest

from trading_intelligence.correlation_risk import assess_portfolio_volatility


def test_perfectly_correlated_positions_add_volatility_and_block_candidate():
    positions = [
        {"symbol": "AAA", "weight": 0.5, "annualized_volatility": 0.2},
    ]
    candidate = {"symbol": "BBB", "weight": 0.5, "annualized_volatility": 0.2}
    result = assess_portfolio_volatility(
        positions, {"AAA": {"AAA": 1, "BBB": 1}, "BBB": {"AAA": 1, "BBB": 1}},
        max_annualized_volatility=0.15, candidate=candidate,
    )
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "CORRELATED_PORTFOLIO_VOLATILITY_LIMIT"
    assert result["annualized_portfolio_volatility"] == pytest.approx(0.2)


def test_uncorrelated_positions_use_covariance_not_gross_sum():
    positions = [
        {"symbol": "AAA", "weight": 0.5, "annualized_volatility": 0.2},
        {"symbol": "BBB", "weight": 0.5, "annualized_volatility": 0.2},
    ]
    result = assess_portfolio_volatility(
        positions, {"AAA": {"AAA": 1, "BBB": 0}, "BBB": {"AAA": 0, "BBB": 1}},
        max_annualized_volatility=0.15,
    )
    assert result["annualized_portfolio_volatility"] == pytest.approx(0.1414213562)
    assert result["decision"] == "WITHIN_VOLATILITY_LIMIT"


def test_negative_correlation_reduces_volatility_but_does_not_net_weights():
    positions = [
        {"symbol": "LONG", "weight": 0.5, "annualized_volatility": 0.2},
        {"symbol": "HEDGE", "weight": -0.5, "annualized_volatility": 0.2},
    ]
    result = assess_portfolio_volatility(
        positions, {"LONG": {"LONG": 1, "HEDGE": 0.5}, "HEDGE": {"LONG": 0.5, "HEDGE": 1}},
        max_annualized_volatility=0.1,
    )
    assert result["annualized_portfolio_volatility"] == pytest.approx(0.1)


@pytest.mark.parametrize("matrix", [
    {"AAA": {"AAA": 1}, "BBB": {"AAA": 0, "BBB": 1}},
    {"AAA": {"AAA": 1, "BBB": 0.2}, "BBB": {"AAA": 0.1, "BBB": 1}},
])
def test_incomplete_asymmetric_or_non_psd_matrix_fails_closed(matrix):
    positions = [
        {"symbol": "AAA", "weight": 0.5, "annualized_volatility": 0.2},
        {"symbol": "BBB", "weight": 0.5, "annualized_volatility": 0.2},
    ]
    with pytest.raises(ValueError):
        assess_portfolio_volatility(positions, matrix, max_annualized_volatility=0.3)


def test_invalid_numbers_and_duplicate_symbols_are_rejected():
    with pytest.raises(ValueError):
        assess_portfolio_volatility(
            [{"symbol": "AAA", "weight": True, "annualized_volatility": 0.2}],
            {"AAA": {"AAA": 1}}, max_annualized_volatility=0.3,
        )
    with pytest.raises(ValueError):
        assess_portfolio_volatility(
            [
                {"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2},
                {"symbol": "aaa", "weight": 0.2, "annualized_volatility": 0.2},
            ],
            {"AAA": {"AAA": 1}}, max_annualized_volatility=0.3,
        )

def test_non_positive_semidefinite_three_asset_matrix_is_rejected():
    positions = [
        {"symbol": symbol, "weight": 0.2, "annualized_volatility": 0.2}
        for symbol in ("AAA", "BBB", "CCC")
    ]
    matrix = {
        "AAA": {"AAA": 1, "BBB": 0.9, "CCC": 0.9},
        "BBB": {"AAA": 0.9, "BBB": 1, "CCC": -0.9},
        "CCC": {"AAA": 0.9, "BBB": -0.9, "CCC": 1},
    }
    with pytest.raises(ValueError, match="positive semidefinite"):
        assess_portfolio_volatility(positions, matrix, max_annualized_volatility=0.3)
