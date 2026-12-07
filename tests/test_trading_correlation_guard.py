import pytest

from trading_intelligence.correlation_guard import screen_correlated_exposure


def test_correlation_guard_blocks_high_positive_and_negative_pairs():
    result = screen_correlated_exposure(
        ["AAA", "BBB", "CCC"],
        [[1, .95, -.89], [.95, 1, -.97], [-.89, -.97, 1]],
        max_absolute_correlation=.9,
    )
    assert result["status"] == "NO_TRADE"
    assert {(p["symbol_a"], p["symbol_b"]) for p in result["blocked_pairs"]} == {
        ("AAA", "BBB"), ("BBB", "CCC")
    }


def test_correlation_guard_allows_diversified_pair():
    result = screen_correlated_exposure(
        ["AAA", "BBB"], [[1, .25], [.25, 1]], max_absolute_correlation=.9
    )
    assert result["status"] == "SCREENED"
    assert result["blocked_pairs"] == []


@pytest.mark.parametrize("matrix", [
    [[1, .2], [.3, 1]],       # asymmetric
    [[.9, .2], [.2, 1]],      # invalid diagonal
    [[1, float("nan")], [float("nan"), 1]],
    [[1, 1.2], [1.2, 1]],
    [[1], [1]],               # non-square relative to symbols
])
def test_invalid_correlation_matrices_fail_closed(matrix):
    with pytest.raises(ValueError):
        screen_correlated_exposure(["AAA", "BBB"], matrix)


def test_duplicate_symbols_after_normalization_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        screen_correlated_exposure([" aaa ", "AAA"], [[1, 0], [0, 1]])


def test_boolean_and_invalid_threshold_are_rejected():
    with pytest.raises(ValueError):
        screen_correlated_exposure(["A", "B"], [[1, 0], [0, 1]], max_absolute_correlation=True)
    with pytest.raises(ValueError):
        screen_correlated_exposure(["A", "B"], [[1, 0], [0, 1]], max_absolute_correlation=1.1)


def test_pairwise_valid_but_indefinite_matrix_is_rejected():
    # Every coefficient is individually within [-1, 1] and the matrix is
    # symmetric with a unit diagonal, but the joint estimates are impossible.
    matrix = [
        [1.0, 0.9, 0.9],
        [0.9, 1.0, -0.9],
        [0.9, -0.9, 1.0],
    ]
    with pytest.raises(ValueError, match="positive semidefinite"):
        screen_correlated_exposure(
            ["AAA", "BBB", "CCC"], matrix, max_absolute_correlation=1.0
        )


def test_positive_semidefinite_singular_correlation_matrix_is_accepted():
    result = screen_correlated_exposure(
        ["AAA", "BBB", "CCC"],
        [[1.0, 1.0, 0.0], [1.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        max_absolute_correlation=1.0,
    )
    assert result["status"] == "SCREENED"



def test_correlation_guard_rejects_integer_overflow_as_validation_error():
    huge_integer = 10 ** 10000
    with pytest.raises(ValueError, match="numeric"):
        screen_correlated_exposure(
            ["AAA", "BBB"], [[1, 0], [0, 1]],
            max_absolute_correlation=huge_integer,
        )
    with pytest.raises(ValueError, match="numeric"):
        screen_correlated_exposure(
            ["AAA", "BBB"], [[1, huge_integer], [huge_integer, 1]],
        )
