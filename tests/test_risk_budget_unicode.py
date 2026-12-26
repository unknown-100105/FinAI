"""Unicode safety and canonicalization for portfolio exposure grouping."""
import pytest

from trading_intelligence.risk_budget import normalize_exposure_group


def test_canonical_unicode_forms_share_one_exposure_key():
    assert normalize_exposure_group("Café") == normalize_exposure_group("Cafe\u0301")


def test_group_keys_are_case_and_whitespace_insensitive():
    assert normalize_exposure_group("  Large   Cap ") == "LARGE CAP"
    assert normalize_exposure_group("large cap") == "LARGE CAP"


@pytest.mark.parametrize(
    "value",
    [
        "sector\nissuer",
        "sector\tissuer",
        "issuer\u0085name",
        "issuer\u2028name",
        "issuer\u2029name",
        "issuer\u202ename",  # left-to-right override
        "issuer\u2066name",  # left-to-right isolate
        "issuer\u200bname",  # zero-width space
        "issuer\ud800name",  # unpaired surrogate
    ],
)
def test_unsafe_unicode_controls_and_formatting_are_rejected(value):
    with pytest.raises(ValueError, match="unsafe control or formatting"):
        normalize_exposure_group(value)


@pytest.mark.parametrize("value", [None, 1, True, [], {}])
def test_non_text_group_keys_are_rejected(value):
    with pytest.raises(ValueError, match="must be text"):
        normalize_exposure_group(value)


@pytest.mark.parametrize("value", ["", " " * 257, "x" * 257, "x" * 65])
def test_empty_or_oversized_group_keys_are_rejected(value):
    with pytest.raises(ValueError):
        normalize_exposure_group(value)
