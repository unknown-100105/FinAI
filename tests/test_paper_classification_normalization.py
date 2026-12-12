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
