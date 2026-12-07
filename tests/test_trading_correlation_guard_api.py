from app.trading_intelligence_api import CorrelationGuardRequest, portfolio_correlation_guard


def test_correlation_guard_api_returns_no_trade_for_concentrated_pair():
    result = portfolio_correlation_guard(CorrelationGuardRequest(
        symbols=["NIFTY", "BANKNIFTY"],
        correlations=[[1, .96], [.96, 1]],
        max_absolute_correlation=.9,
    ))
    assert result["status"] == "NO_TRADE"
    assert result["reason"] == "CORRELATED_EXPOSURE_LIMIT"
    assert result["blocked_pairs"][0]["absolute_correlation"] == .96


def test_correlation_guard_api_accepts_uncorrelated_pair():
    result = portfolio_correlation_guard(CorrelationGuardRequest(
        symbols=["GOLD", "USDINR"],
        correlations=[[1, -.15], [-.15, 1]],
    ))
    assert result["status"] == "SCREENED"


def test_correlation_guard_api_rejects_dimension_mismatch():
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        CorrelationGuardRequest(
            symbols=["A", "B"], correlations=[[1, 0]],
        )


def test_correlation_guard_api_rejects_boolean_matrix_entries_before_float_coercion():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="not boolean"):
        CorrelationGuardRequest(
            symbols=["A", "B"],
            correlations=[[1, True], [True, 1]],
        )


def test_correlation_guard_api_rejects_boolean_threshold_before_float_coercion():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="not boolean"):
        CorrelationGuardRequest(
            symbols=["A", "B"],
            correlations=[[1, 0], [0, 1]],
            max_absolute_correlation=True,
        )
