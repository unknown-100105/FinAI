from datetime import datetime, timedelta, timezone
from app.trading_intelligence_api import CorrelationGuardRequest, portfolio_correlation_guard


def test_correlation_guard_api_returns_no_trade_for_concentrated_pair():
    result = portfolio_correlation_guard(CorrelationGuardRequest(
        symbols=["NIFTY", "BANKNIFTY"],
        correlations=[[1, .96], [.96, 1]],
        max_absolute_correlation=.9,
        observed_at=datetime.now(timezone.utc).isoformat(),
    ))
    assert result["status"] == "NO_TRADE"
    assert result["reason"] == "CORRELATED_EXPOSURE_LIMIT"
    assert result["blocked_pairs"][0]["absolute_correlation"] == .96


def test_correlation_guard_api_accepts_uncorrelated_pair():
    result = portfolio_correlation_guard(CorrelationGuardRequest(
        symbols=["GOLD", "USDINR"],
        correlations=[[1, -.15], [-.15, 1]],
        observed_at=datetime.now(timezone.utc).isoformat(),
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


def test_correlation_guard_api_rejects_pairwise_valid_but_non_psd_matrix():
    import pytest
    from fastapi import HTTPException

    payload = CorrelationGuardRequest(
        symbols=["A", "B", "C"],
        correlations=[
            [1, .9, .9],
            [.9, 1, -.9],
            [.9, -.9, 1],
        ],
        observed_at=datetime.now(timezone.utc).isoformat(),
    )
    with pytest.raises(HTTPException) as error:
        portfolio_correlation_guard(payload)
    assert error.value.status_code == 422
    assert "positive semidefinite" in error.value.detail


def test_correlation_guard_api_accepts_singular_positive_semidefinite_matrix():
    result = portfolio_correlation_guard(CorrelationGuardRequest(
        symbols=["A", "B", "C"],
        correlations=[[1, 1, 1], [1, 1, 1], [1, 1, 1]],
        max_absolute_correlation=1,
        observed_at=datetime.now(timezone.utc).isoformat(),
    ))
    assert result["status"] == "SCREENED"
    assert len(result["pairs"]) == 3


def test_correlation_guard_api_uses_absolute_correlation_and_strict_limit():
    result = portfolio_correlation_guard(CorrelationGuardRequest(
        symbols=["A", "B"],
        correlations=[[1, -.9], [-.9, 1]],
        max_absolute_correlation=.9,
        observed_at=datetime.now(timezone.utc).isoformat(),
    ))
    assert result["status"] == "SCREENED"
    assert result["pairs"][0]["decision"] == "WITHIN_LIMIT"


def test_correlation_guard_api_rejects_duplicate_symbols_after_normalization():
    import pytest
    from fastapi import HTTPException

    payload = CorrelationGuardRequest(
        symbols=["nifty", " NIFTY "],
        correlations=[[1, 0], [0, 1]],
    )
    with pytest.raises(HTTPException) as error:
        portfolio_correlation_guard(payload)
    assert error.value.status_code == 422
    assert "unique" in error.value.detail


def test_correlation_guard_abstains_when_observation_timestamp_is_missing():
    result = portfolio_correlation_guard(CorrelationGuardRequest(
        symbols=["A", "B"], correlations=[[1, .2], [.2, 1]],
    ))
    assert result["status"] == "NO_TRADE"
    assert result["reason"] == "CORRELATION_ESTIMATES_STALE_OR_UNVERIFIED"
    assert result["freshness_status"] == "UNVERIFIED"
    assert result["orders_created"] == 0
    assert result["live_execution"] is False
    assert all(pair["decision"] == "NO_TRADE" for pair in result["pairs"])
    assert all(pair["gate_reason"] == result["reason"] for pair in result["pairs"])


def test_correlation_guard_abstains_on_stale_or_future_estimates():
    stale = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    future = (datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat()
    for timestamp, expected in ((stale, "STALE"), (future, "FUTURE")):
        result = portfolio_correlation_guard(CorrelationGuardRequest(
            symbols=["A", "B"], correlations=[[1, .2], [.2, 1]],
            observed_at=timestamp, max_data_age_seconds=60,
        ))
        assert result["status"] == "NO_TRADE"
        assert result["reason"] == "CORRELATION_ESTIMATES_STALE_OR_UNVERIFIED"
        assert result["freshness_status"] == expected
        assert all(pair["decision"] == "NO_TRADE" for pair in result["pairs"])


def test_correlation_guard_rejects_naive_timestamp_and_boolean_age():
    import pytest
    from fastapi import HTTPException
    from pydantic import ValidationError
    with pytest.raises(HTTPException, match="timezone-aware"):
        portfolio_correlation_guard(CorrelationGuardRequest(
            symbols=["A", "B"], correlations=[[1, .2], [.2, 1]],
            observed_at="2026-12-12T00:00:00",
        ))
    with pytest.raises(ValidationError, match="not boolean"):
        CorrelationGuardRequest(
            symbols=["A", "B"], correlations=[[1, .2], [.2, 1]],
            max_data_age_seconds=True,
        )
