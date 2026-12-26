from datetime import datetime, timedelta, timezone

import pytest

from trading_intelligence.suitability_gate import SuitabilityInput, evaluate_suitability


NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


def candidate(**changes):
    values = dict(
        strategy_id="swing_breakout",
        observed_at=NOW - timedelta(seconds=30),
        evaluated_at=NOW,
        max_age_seconds=60,
        gross_edge_bps=80,
        fee_bps=5,
        slippage_bps=10,
        other_cost_bps=5,
        risk_required=50,
        risk_available=100,
        required_metadata=("currency", "contract_multiplier"),
        available_metadata=("currency", "contract_multiplier"),
    )
    values.update(changes)
    return SuitabilityInput(**values)


def test_candidate_passes_only_when_all_gates_pass():
    result = evaluate_suitability(candidate())
    assert result.recommendation == "TRADE_CANDIDATE"
    assert result.net_edge_bps == 60
    assert result.estimated_cost_bps == 20
    assert result.reasons == ()


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"observed_at": None}, "DATA_TIMESTAMP_MISSING"),
        ({"observed_at": NOW - timedelta(seconds=61)}, "DATA_STALE"),
        ({"observed_at": NOW + timedelta(seconds=1)}, "DATA_TIMESTAMP_IN_FUTURE"),
        ({"available_metadata": ("currency",)}, "REQUIRED_METADATA_MISSING:contract_multiplier"),
        ({"risk_required": 101}, "RISK_BUDGET_EXCEEDED"),
        ({"event_context_required": True}, "REQUIRED_EVENT_CONTEXT_UNAVAILABLE"),
        ({"gross_edge_bps": 20}, "COSTS_OVERWHELM_GROSS_EDGE"),
        ({"minimum_net_edge_bps": 60}, "NET_EDGE_BELOW_MINIMUM"),
    ],
)
def test_any_failed_gate_abstains(changes, reason):
    result = evaluate_suitability(candidate(**changes))
    assert result.recommendation == "NO_TRADE"
    assert reason in result.reasons


def test_naive_timestamps_are_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        evaluate_suitability(candidate(observed_at=datetime(2026, 12, 14, 11, 59)))


@pytest.mark.parametrize("field", ["fee_bps", "risk_required", "max_age_seconds"])
def test_invalid_numeric_inputs_are_rejected(field):
    with pytest.raises(ValueError, match="finite non-negative number"):
        evaluate_suitability(candidate(**{field: -1}))


@pytest.mark.parametrize("field", ["risk_available", "max_age_seconds"])
def test_boolean_is_not_accepted_as_nonnegative_numeric_input(field):
    with pytest.raises(ValueError, match="finite non-negative number"):
        evaluate_suitability(candidate(**{field: True}))


def test_boolean_is_not_accepted_as_signed_edge_estimate():
    with pytest.raises(ValueError, match="gross_edge_bps must be a finite number"):
        evaluate_suitability(candidate(gross_edge_bps=True))


def test_negative_expected_edge_is_valid_input_and_explicitly_abstains():
    result = evaluate_suitability(candidate(gross_edge_bps=-10))
    assert result.recommendation == "NO_TRADE"
    assert result.gross_edge_bps == -10
    assert result.net_edge_bps == -30
    assert "COSTS_OVERWHELM_GROSS_EDGE" in result.reasons
    assert "NET_EDGE_BELOW_MINIMUM" in result.reasons


def test_evaluated_at_must_be_timezone_aware_even_when_observation_is_missing():
    with pytest.raises(ValueError, match="evaluated_at.*timezone-aware"):
        evaluate_suitability(candidate(observed_at=None, evaluated_at=datetime(2026, 12, 14, 12, 0)))


@pytest.mark.parametrize("field", ["required_metadata", "available_metadata"])
def test_metadata_must_be_tuple_of_non_empty_strings(field):
    with pytest.raises(ValueError, match="tuple of non-empty strings"):
        evaluate_suitability(candidate(**{field: ("currency", 7)}))


def test_strategy_id_must_be_a_string():
    with pytest.raises(ValueError, match="strategy_id"):
        evaluate_suitability(candidate(strategy_id=None))


def test_active_kill_switch_forces_no_trade_even_when_edge_is_positive():
    result = evaluate_suitability(candidate(kill_switch_active=True))
    assert result.recommendation == "NO_TRADE"
    assert "KILL_SWITCH_ACTIVE" in result.reasons
    assert result.net_edge_bps == 60


def test_drawdown_limit_forces_no_trade_at_strictly_exceeded_threshold():
    result = evaluate_suitability(candidate(current_drawdown_percent=12, max_drawdown_percent=10))
    assert result.recommendation == "NO_TRADE"
    assert "DRAWDOWN_LIMIT_REACHED" in result.reasons


@pytest.mark.parametrize("threshold", [0, 5, 10, 100])
def test_drawdown_at_limit_is_a_circuit_breaker(threshold):
    result = evaluate_suitability(candidate(
        current_drawdown_percent=threshold,
        max_drawdown_percent=threshold,
    ))
    assert result.recommendation == "NO_TRADE"
    assert "DRAWDOWN_LIMIT_REACHED" in result.reasons


def test_drawdown_just_below_limit_remains_eligible():
    result = evaluate_suitability(candidate(current_drawdown_percent=9.999, max_drawdown_percent=10))
    assert result.recommendation == "TRADE_CANDIDATE"


@pytest.mark.parametrize(
    ("current", "maximum"),
    [(100.01, 100), (0, 100.01), (float("inf"), 100), (10, float("nan"))],
)
def test_drawdown_inputs_outside_percentage_domain_are_rejected(current, maximum):
    with pytest.raises(ValueError):
        evaluate_suitability(candidate(
            current_drawdown_percent=current,
            max_drawdown_percent=maximum,
        ))


def test_kill_switch_requires_a_boolean_not_truthy_integer():
    with pytest.raises(ValueError, match="kill_switch_active must be a boolean"):
        evaluate_suitability(candidate(kill_switch_active=1))


@pytest.mark.parametrize("strategy_id", [
    "swing\nadmin",
    "trend\u202efollowing",
    "x" * 129,
])
def test_strategy_identifier_rejects_controls_formatting_and_excessive_length(strategy_id):
    with pytest.raises(ValueError, match="bounded text identifier"):
        evaluate_suitability(candidate(strategy_id=strategy_id))


def test_strategy_identifier_accepts_bounded_unicode_identifier():
    result = evaluate_suitability(candidate(strategy_id="trend_தமிழ்"))
    assert result.strategy_id == "trend_தமிழ்"
    assert result.recommendation == "TRADE_CANDIDATE"


@pytest.mark.parametrize(
    "changes",
    [
        {"fee_bps": 1e308, "slippage_bps": 1e308},
        {"gross_edge_bps": -1e308, "fee_bps": 1e308},
    ],
)
def test_finite_inputs_that_overflow_derived_edge_arithmetic_are_rejected(changes):
    with pytest.raises(ValueError, match="derived edge arithmetic must remain finite"):
        evaluate_suitability(candidate(**changes))


@pytest.mark.parametrize("field", ["max_age_seconds", "fee_bps", "slippage_bps", "risk_required", "risk_available"])
def test_unbounded_python_integers_are_rejected_as_numeric_inputs(field):
    # math.isfinite() raises OverflowError when asked to convert a huge int;
    # the public domain boundary must normalize that into its documented error.
    with pytest.raises(ValueError, match="finite non-negative number"):
        evaluate_suitability(candidate(**{field: 10 ** 1000}))


def test_unbounded_python_integer_gross_edge_is_rejected_cleanly():
    with pytest.raises(ValueError, match="gross_edge_bps must be a finite number"):
        evaluate_suitability(candidate(gross_edge_bps=10 ** 1000))


def test_confidence_floor_is_opt_in_and_missing_score_abstains():
    missing = evaluate_suitability(candidate(minimum_confidence=0.6))
    below = evaluate_suitability(candidate(confidence_score=0.59, minimum_confidence=0.6))
    passing = evaluate_suitability(candidate(confidence_score=0.6, minimum_confidence=0.6))
    assert missing.recommendation == "NO_TRADE"
    assert "CONFIDENCE_SCORE_MISSING" in missing.reasons
    assert below.recommendation == "NO_TRADE"
    assert "CONFIDENCE_BELOW_MINIMUM" in below.reasons
    assert passing.recommendation == "TRADE_CANDIDATE"


@pytest.mark.parametrize("changes", [
    {"confidence_score": -0.01}, {"confidence_score": 1.01},
    {"minimum_confidence": 1.01}, {"confidence_score": True},
])
def test_confidence_values_must_be_bounded_finite_non_boolean_scores(changes):
    with pytest.raises(ValueError):
        evaluate_suitability(candidate(**changes))
