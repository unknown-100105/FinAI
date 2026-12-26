"""Tests for the keyless paper-trading order-notional guard."""
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app import main
from paper_trading.ledger import LedgerError, PaperTradingLedger
from paper_trading.risk_limits import (
    DEFAULT_MAX_ORDER_NOTIONAL,
    DEFAULT_MAX_POSITION_NOTIONAL,
    format_limit,
    resolve_max_order_notional,
    resolve_max_position_notional,
)

client = TestClient(main.app)



def test_limit_parser_default_zero_disable_and_rounding():
    assert resolve_max_order_notional(None) == DEFAULT_MAX_ORDER_NOTIONAL
    assert resolve_max_order_notional("  ") == DEFAULT_MAX_ORDER_NOTIONAL
    assert resolve_max_order_notional("0") is None
    assert resolve_max_order_notional("1500.125") == Decimal("1500.13")
    assert resolve_max_order_notional("1500.124") == Decimal("1500.12")
    assert resolve_max_position_notional(None) == DEFAULT_MAX_POSITION_NOTIONAL
    assert resolve_max_position_notional("0") is None
    assert resolve_max_position_notional("1250.125") == Decimal("1250.13")


@pytest.mark.parametrize("raw", ["-1", "NaN", "Infinity", "1e13", "not-a-number", "0.001"])
def test_limit_parser_rejects_invalid_or_sub_paise_values(raw):
    with pytest.raises(ValueError):
        resolve_max_order_notional(raw)
    with pytest.raises(ValueError):
        resolve_max_position_notional(raw)


def test_ledger_enforces_gross_limit_at_boundary_without_mutation(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "guard.sqlite3", 1000, Decimal("500"))
    exact = ledger.place_order("ABC", "BUY", 5, 100)
    assert exact["gross_value"] == "500.00"
    before = ledger.portfolio()
    before_orders = ledger.orders(200)

    with pytest.raises(LedgerError, match="per-order limit"):
        ledger.place_order("ABC", "BUY", 6, 100)

    assert ledger.portfolio() == before
    assert ledger.orders(200) == before_orders


def test_ledger_rejects_positive_limit_rounding_to_zero(tmp_path):
    with pytest.raises(LedgerError, match="at least 0.01"):
        PaperTradingLedger(tmp_path / "sub-cent-limit.sqlite3", 1000, Decimal("0.001"))


def test_position_limit_rejects_buy_that_crosses_cap_but_allows_sell(tmp_path):
    ledger = PaperTradingLedger(
        tmp_path / "position-cap.sqlite3", 10000,
        max_order_notional=Decimal("1000"),
        max_position_notional=Decimal("500"),
    )
    ledger.place_order("ABC", "BUY", 5, 100)
    before = ledger.portfolio()
    before_orders = ledger.orders(200)
    with pytest.raises(LedgerError, match="per-symbol limit"):
        ledger.place_order("ABC", "BUY", 1, 100)
    assert ledger.portfolio() == before
    assert ledger.orders(200) == before_orders
    sell = ledger.place_order("ABC", "SELL", 1, 100)
    assert sell["status"] == "FILLED_SIMULATED"
    assert ledger.portfolio()["positions"][0]["quantity"] == "4.00000000"


def test_position_limit_can_be_disabled(tmp_path):
    ledger = PaperTradingLedger(
        tmp_path / "unlimited-position.sqlite3", 10000,
        max_order_notional=Decimal("10000"),
        max_position_notional=None,
    )
    ledger.place_order("ABC", "BUY", 20, 100)
    assert ledger.control_status()["position_limit_enabled"] is False


def test_none_limit_explicitly_disables_guard(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "unlimited.sqlite3", 10000, max_order_notional=None)
    order = ledger.place_order("ABC", "BUY", 20, 100)
    assert order["gross_value"] == "2000.00"
    status = ledger.control_status()
    assert status["max_order_notional"] is None
    assert status["limit_enabled"] is False


def test_idempotent_replay_survives_limit_tightening(tmp_path):
    path = tmp_path / "idempotent-limit.sqlite3"
    permissive = PaperTradingLedger(path, 10000, Decimal("1000"))
    first = permissive.place_order("ABC", "BUY", 5, 100, client_order_id="risk-limit-replay")
    tightened = PaperTradingLedger(path, 10000, Decimal("100"))
    replay = tightened.place_order("ABC", "BUY", 5, 100, client_order_id="risk-limit-replay")
    assert replay["idempotency_replayed"] is True
    assert replay["order_id"] == first["order_id"]
    assert len(tightened.orders(200)) == 1


def test_api_enforces_configured_cap_and_reports_control_status(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(
        tmp_path / "api-limit.sqlite3", 1000,
        max_order_notional=Decimal("500"),
        max_position_notional=Decimal("500"),
    )
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    rejected = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "BUY", "quantity": 6, "price": 100,
    })
    assert rejected.status_code == 400
    assert "per-order limit" in rejected.text.lower()
    status = client.get("/api/v1/paper-trading/control").json()
    assert status["max_order_notional"] == "500.00"
    assert status["max_order_notional_currency"] == "INR"
    assert status["limit_enabled"] is True
    assert status["max_position_notional"] == "500.00"
    assert status["max_position_notional_currency"] == "INR"
    assert status["position_limit_enabled"] is True
    accepted = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "BUY", "quantity": 5, "price": 100,
    })
    assert accepted.status_code == 200
    assert len(ledger.orders(200)) == 1


def test_singleton_reads_environment_limit_and_database_path(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_PAPER_DB", str(tmp_path / "env-paper.sqlite3"))
    monkeypatch.setenv("FINAI_PAPER_MAX_ORDER_NOTIONAL", "2500.5")
    monkeypatch.setenv("FINAI_PAPER_MAX_POSITION_NOTIONAL", "8000")
    monkeypatch.setattr(main, "_paper_ledger", None)
    ledger = main.get_paper_ledger()
    assert ledger.max_order_notional == Decimal("2500.50")
    assert ledger.max_position_notional == Decimal("8000.00")
    assert ledger.control_status()["limit_enabled"] is True
    assert ledger.control_status()["position_limit_enabled"] is True


def test_system_capabilities_report_limit_configuration(monkeypatch):
    monkeypatch.delenv("FINAI_PAPER_MAX_ORDER_NOTIONAL", raising=False)
    monkeypatch.delenv("FINAI_PAPER_MAX_POSITION_NOTIONAL", raising=False)
    defaults = main.capabilities()["paper_trading_limits"]
    assert defaults["max_order_notional"] == "100000.00"
    assert defaults["enforced"] is True
    assert defaults["max_position_notional"] == "250000.00"
    assert defaults["position_limit_enforced"] is True
    monkeypatch.setenv("FINAI_PAPER_MAX_ORDER_NOTIONAL", "0")
    monkeypatch.setenv("FINAI_PAPER_MAX_POSITION_NOTIONAL", "0")
    disabled = main.capabilities()["paper_trading_limits"]
    assert disabled["max_order_notional"] is None
    assert disabled["enforced"] is False
    assert disabled["max_position_notional"] is None
    assert disabled["position_limit_enforced"] is False



def test_persistent_sector_cap_blocks_combined_group_exposure(tmp_path):
    ledger = PaperTradingLedger(
        tmp_path / "sector-cap.sqlite3", 20000,
        max_order_notional=Decimal("20000"), max_position_notional=Decimal("20000"),
    )
    ledger.configure_concentration_limits(60, 100)
    ledger.place_order("ABC", "BUY", 8, 1000, sector="Technology", issuer="ABC Ltd")
    before = ledger.portfolio()
    with pytest.raises(LedgerError, match="sector exposure"):
        ledger.place_order("XYZ", "BUY", 5, 1000, sector="Technology", issuer="XYZ Ltd")
    assert ledger.portfolio() == before
    assert len(ledger.orders(200)) == 1


def test_persistent_issuer_cap_blocks_combined_legal_entity_exposure(tmp_path):
    ledger = PaperTradingLedger(
        tmp_path / "issuer-cap.sqlite3", 20000,
        max_order_notional=Decimal("20000"), max_position_notional=Decimal("20000"),
    )
    ledger.configure_concentration_limits(100, 45)
    ledger.place_order("ABC", "BUY", 8, 1000, sector="Technology", issuer="Parent Ltd")
    with pytest.raises(LedgerError, match="issuer exposure"):
        ledger.place_order("XYZ", "BUY", 2, 1000, sector="Finance", issuer="Parent Ltd")
    assert len(ledger.orders(200)) == 1


def test_active_caps_fail_closed_until_all_open_positions_are_classified(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "classification-required.sqlite3", 10000)
    ledger.place_order("OLD", "BUY", 1, 100)
    ledger.configure_concentration_limits(50, 50)
    with pytest.raises(LedgerError, match="unclassified"):
        ledger.place_order("NEW", "BUY", 1, 100, sector="Technology", issuer="New Ltd")
    ledger.set_instrument_metadata("OLD", sector="Technology", issuer="Old Ltd")
    accepted = ledger.place_order("NEW", "BUY", 1, 100, sector="Finance", issuer="New Ltd")
    assert accepted["status"] == "FILLED_SIMULATED"
    assert ledger.concentration_status()["unclassified_sector_positions"] == 0


def test_sell_remains_available_when_open_position_is_unclassified(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "risk-reducing-sell.sqlite3", 10000)
    ledger.place_order("OLD", "BUY", 2, 100)
    ledger.configure_concentration_limits(50, 50)
    with pytest.raises(LedgerError, match="unclassified"):
        ledger.place_order("NEW", "BUY", 1, 100, sector="Technology", issuer="New Ltd")
    sold = ledger.place_order("OLD", "SELL", 1, 100)
    assert sold["status"] == "FILLED_SIMULATED"
    assert ledger.portfolio()["positions"][0]["quantity"] == "1.00000000"


def test_concentration_limits_and_metadata_persist_across_restart(tmp_path):
    path = tmp_path / "concentration-persistence.sqlite3"
    ledger = PaperTradingLedger(path, 10000)
    ledger.configure_concentration_limits(45, 25)
    ledger.place_order("ABC", "BUY", 2, 100, sector="Technology", issuer="ABC Ltd")
    reopened = PaperTradingLedger(path)
    status = reopened.control_status()["concentration_limits"]
    assert status["max_sector_exposure_percent"] == "45.00"
    assert status["max_issuer_exposure_percent"] == "25.00"
    assert reopened.portfolio()["positions"][0]["sector"] == "TECHNOLOGY"
    assert reopened.portfolio()["positions"][0]["issuer"] == "ABC LTD"


def test_concentration_api_handlers_configure_limits_and_classification(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "concentration-api.sqlite3", 10000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    configured = main.paper_concentration_limits_configure(
        main.PaperConcentrationLimitsRequest(max_sector_exposure_percent=40, max_issuer_exposure_percent=20)
    )
    assert configured["concentration_limits"]["max_sector_exposure_percent"] == "40.00"
    order = main.paper_place_order(
        main.PaperOrderRequest(
            symbol="ABC", side="BUY", quantity=1, price=100,
            sector="Technology", issuer="ABC Ltd",
        )
    )
    assert order["status"] == "FILLED_SIMULATED"
    classified = main.paper_instrument_metadata_set(
        main.PaperInstrumentMetadataRequest(symbol="ABC", sector="Technology", issuer="ABC Ltd")
    )
    assert classified["status"] == "UPDATED"
    assert classified["sector"] == "TECHNOLOGY"
    assert classified["issuer"] == "ABC LTD"
    assert "/api/v1/paper-trading/risk/concentration-limits" in {route.path for route in main.app.routes}
    assert "/api/v1/paper-trading/instruments/metadata" in {route.path for route in main.app.routes}


@pytest.mark.parametrize("raw", [True, False, 1, 1.0, Decimal("10"), [], {}, object()])
def test_limit_parser_rejects_non_text_direct_inputs(raw):
    for resolver in (resolve_max_order_notional, resolve_max_position_notional):
        with pytest.raises(ValueError, match="text"):
            resolver(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "1e999999999",
        "1e-999999999",
        "9" * 65,
        "1" + "0" * 39 + ".123",
        "1000000000000.01",
    ],
)
def test_limit_parser_rejects_extreme_or_unrepresentable_configuration(raw):
    for resolver in (resolve_max_order_notional, resolve_max_position_notional):
        with pytest.raises(ValueError):
            resolver(raw)


def test_limit_parser_accepts_upper_bound_and_smallest_supported_cent():
    assert resolve_max_order_notional("1000000000000") == Decimal("1000000000000.00")
    assert resolve_max_position_notional("0.01") == Decimal("0.01")


def test_limit_formatter_uses_bounded_decimal_context():
    assert format_limit(Decimal("1000000000000")) == "1000000000000.00"
