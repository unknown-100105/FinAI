"""Strict instrument-symbol validation for deterministic risk allocation."""
import pytest

from trading_intelligence.risk_budget import normalize_trade_symbol


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  nifty 50  ", "NIFTY 50"),
        ("brk.b", "BRK.B"),
        ("BTC/USDT", "BTC/USDT"),
        ("Cafe\u0301", "CAFÉ"),
    ],
)
def test_symbol_is_trimmed_uppercased_and_nfc_normalized(raw, expected):
    assert normalize_trade_symbol(raw) == expected


@pytest.mark.parametrize("raw", [None, True, 123, [], {}, b"BTC"])
def test_symbol_rejects_non_text_instead_of_coercing(raw):
    with pytest.raises(ValueError, match="must be text"):
        normalize_trade_symbol(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "",
        " " * 25,
        "X" * 25,
        "BTC\nUSDT",
        "BTC\u200bUSDT",
        "BTC\u202eUSDT",
        "BTC\ud800USDT",
    ],
)
def test_symbol_rejects_empty_oversized_or_invisible_formatting(raw):
    with pytest.raises(ValueError):
        normalize_trade_symbol(raw)
