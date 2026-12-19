from decimal import Decimal

from paper_trading.ledger import PaperTradingLedger


def test_sector_and_issuer_grouping_is_case_insensitive(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "classification-groups.sqlite3", starting_cash=10_000)
    ledger.place_order("AAA", "BUY", 10, 100, sector="Technology", issuer="Example Holdings")
    ledger.place_order("BBB", "BUY", 10, 100, sector=" technology ", issuer="EXAMPLE HOLDINGS")

    status = ledger.concentration_status()

    assert list(status["current_sector_exposure_percent"]) == ["TECHNOLOGY"]
    assert list(status["current_issuer_exposure_percent"]) == ["EXAMPLE HOLDINGS"]
    # Both positions must contribute to the same sector and issuer buckets.
    expected = Decimal("2000.00") / Decimal(ledger.portfolio()["equity"]) * Decimal("100")
    assert Decimal(status["current_sector_exposure_percent"]["TECHNOLOGY"]) == expected.quantize(Decimal("0.01"))
    assert Decimal(status["current_issuer_exposure_percent"]["EXAMPLE HOLDINGS"]) == expected.quantize(Decimal("0.01"))


def test_classification_normalization_collapses_unicode_case_and_whitespace(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "classification-normalization.sqlite3")
    normalize = ledger._normalize_classification_label

    assert normalize("  technology   hardware ", "Sector") == "TECHNOLOGY HARDWARE"
    assert normalize("Straße   AG", "Issuer") == "STRASSE AG"


def test_classification_normalization_uses_nfc_for_equivalent_unicode(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "classification-nfc.sqlite3")
    normalize = ledger._normalize_classification_label

    composed = normalize("Café Markets", "Issuer")
    decomposed = normalize("Cafe\u0301 Markets", "Issuer")

    assert composed == decomposed == "CAFÉ MARKETS"


import pytest
from paper_trading.ledger import LedgerError


@pytest.mark.parametrize("unsafe", ["Tech\tHardware", "Issuer\nGroup", "A\u202eB", "A\u0085B", "A\u2028B"])
def test_classification_group_rejects_invisible_or_line_control_characters(tmp_path, unsafe):
    ledger = PaperTradingLedger(tmp_path / "classification-unsafe.sqlite3")
    with pytest.raises(LedgerError, match="control, format, surrogate, or line-separator"):
        ledger._normalize_classification_label(unsafe, "Sector")
