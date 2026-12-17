import pytest

from paper_trading.ledger import LedgerError, PaperTradingLedger


@pytest.mark.parametrize("value", [True, False, 123, 1.5, [], {}, None])
def test_symbol_normalizer_rejects_non_text_without_coercion(value):
    with pytest.raises(LedgerError, match="must be text"):
        PaperTradingLedger._normalize_symbol(value)


@pytest.mark.parametrize("value", ["ABC\u200b", "ABC\u202e", "ABC\nXYZ", ""])
def test_symbol_normalizer_rejects_invisible_or_invalid_identifiers(value):
    with pytest.raises(LedgerError):
        PaperTradingLedger._normalize_symbol(value)


def test_symbol_normalizer_canonicalizes_valid_text():
    assert PaperTradingLedger._normalize_symbol("  nse_reliance  ") == "NSE_RELIANCE"


@pytest.mark.parametrize(
    "method,args",
    [
        ("place_order", (True, "BUY", 1, 100)),
        ("set_position_stop", (123, 90)),
        ("set_position_multiplier", ([], 1)),
        ("set_instrument_metadata", (False,)),
    ],
)
def test_public_ledger_entry_points_reject_coerced_symbols(tmp_path, method, args):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite")
    with pytest.raises(LedgerError, match="must be text"):
        getattr(ledger, method)(*args)
