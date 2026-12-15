import pytest

from trading_intelligence.calibration import evaluate_probability_calibration


def test_perfect_forecasts_have_zero_brier_and_ece():
    outcomes = [0, 1] * 10
    probabilities = [float(value) for value in outcomes]
    result = evaluate_probability_calibration(probabilities, outcomes)
    assert result["brier_score"] == 0
    assert result["log_loss"] == 0  # exact correct 0/1 forecasts have zero loss
    assert result["expected_calibration_error"] == 0
    assert result["sample_count"] == 20


def test_constant_base_rate_forecast_has_zero_brier_skill():
    outcomes = [0, 1] * 10
    result = evaluate_probability_calibration([0.5] * 20, outcomes)
    assert result["brier_score"] == pytest.approx(0.25)
    assert result["brier_skill_score_vs_base_rate"] == pytest.approx(0.0)


def test_one_sided_outcomes_report_undefined_skill_not_nan():
    result = evaluate_probability_calibration([0.2] * 20, [0] * 20)
    assert result["brier_skill_score_vs_base_rate"] is None


def test_probability_one_is_included_in_last_bin():
    result = evaluate_probability_calibration([1.0] * 20, [1] * 20, bins=5)
    assert result["reliability_bins"][0]["bin"] == 4


@pytest.mark.parametrize("probabilities", [
    [0.5] * 19, [0.5] * 20 + [float("nan")],
    [True] + [0.5] * 19, [-0.1] + [0.5] * 19,
])
def test_invalid_probability_inputs_are_rejected(probabilities):
    outcomes = [0, 1] * (len(probabilities) // 2)
    with pytest.raises(ValueError):
        evaluate_probability_calibration(probabilities, outcomes)


@pytest.mark.parametrize("outcomes", [
    [0, 1] * 9, [0, 1] * 9 + [2, 0], [False] + [0, 1] * 9 + [1], [0.0, 1] * 10,
])
def test_invalid_or_misaligned_outcomes_are_rejected(outcomes):
    with pytest.raises(ValueError):
        evaluate_probability_calibration([0.5] * 20, outcomes)


def test_empty_bins_are_omitted_and_ece_is_sample_weighted():
    result = evaluate_probability_calibration([0.1] * 20, [0] * 20, bins=10)
    assert len(result["reliability_bins"]) == 1
    assert result["reliability_bins"][0]["bin"] == 1
    assert result["expected_calibration_error"] == pytest.approx(0.1)
