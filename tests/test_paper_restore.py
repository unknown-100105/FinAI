import copy
import sqlite3

import pytest
from paper_trading.backup import BackupValidationError, validate_backup
from paper_trading.ledger import PaperTradingLedger, IdempotencyConflictError


def _backup(path):
    source = PaperTradingLedger(path, starting_cash=5000)
    source.place_order("ABC", "BUY", 5, 100, fee_rate="0.001")
    source.place_order("ABC", "SELL", 1, 125, fee_rate="0.002")
    return source.export_snapshot()




def test_v2_restore_preserves_idempotency_and_legacy_v1_remains_supported(tmp_path):
    source = PaperTradingLedger(tmp_path / "idempotent-source.db", starting_cash=1000)
    first = source.place_order("ABC", "BUY", 2, 10, client_order_id="restore-key-01")
    snapshot = source.export_snapshot()
    assert snapshot["schema_version"] == 3
    target = PaperTradingLedger(tmp_path / "idempotent-target.db", starting_cash=2000)
    target.restore_snapshot(snapshot)
    before = target.portfolio()
    replay = target.place_order("ABC", "BUY", 2, 10, client_order_id="restore-key-01")
    assert replay["idempotency_replayed"] is True
    assert replay["order_id"] == first["order_id"]
    assert replay["cash_balance"] == first["cash_balance"]
    assert target.portfolio() == before
    with pytest.raises(IdempotencyConflictError):
        target.place_order("ABC", "BUY", 3, 10, client_order_id="restore-key-01")

    legacy = copy.deepcopy(snapshot)
    legacy["schema_version"] = 1
    for item in legacy["order_history"]:
        for field in ("client_order_id", "request_hash", "fee_rate", "cash_balance_after"):
            item.pop(field, None)
    legacy_target = PaperTradingLedger(tmp_path / "legacy-v1-target.db", starting_cash=500)
    assert legacy_target.restore_snapshot(legacy)["status"] == "RESTORED"
    assert legacy_target.orders()[0]["client_order_id"] is None


def test_v2_backup_rejects_idempotency_metadata_tampering(tmp_path):
    source = PaperTradingLedger(tmp_path / "tamper-source.db", starting_cash=1000)
    source.place_order("ABC", "BUY", 2, 10, client_order_id="tamper-key-1")
    source.place_order("ABC", "BUY", 1, 10, client_order_id="tamper-key-2")
    snapshot = source.export_snapshot()

    bad_hash = copy.deepcopy(snapshot)
    bad_hash["order_history"][0]["request_hash"] = "0" * 64
    with pytest.raises(BackupValidationError, match="request hash"):
        validate_backup(bad_hash)

    bad_cash = copy.deepcopy(snapshot)
    bad_cash["order_history"][0]["cash_balance_after"] = "999.00"
    with pytest.raises(BackupValidationError, match="cash after order does not reconcile"):
        validate_backup(bad_cash)

    duplicate_key = copy.deepcopy(snapshot)
    duplicate_key["order_history"][1]["client_order_id"] = duplicate_key["order_history"][0]["client_order_id"]
    with pytest.raises(BackupValidationError, match="invalid or duplicated"):
        validate_backup(duplicate_key)


def test_migrates_legacy_paper_orders_table_without_losing_history(tmp_path):
    path = tmp_path / "legacy-orders.db"
    with sqlite3.connect(path) as con:
        con.execute("CREATE TABLE paper_account(account_id INTEGER PRIMARY KEY CHECK(account_id=1), cash_balance TEXT NOT NULL, starting_cash TEXT NOT NULL)")
        con.execute("INSERT INTO paper_account VALUES(1,'989.99','1000.00')")
        con.execute("CREATE TABLE paper_positions(symbol TEXT PRIMARY KEY,quantity TEXT NOT NULL,average_cost TEXT NOT NULL,last_simulated_price TEXT NOT NULL)")
        con.execute("CREATE TABLE paper_orders(order_id INTEGER PRIMARY KEY AUTOINCREMENT,created_at TEXT NOT NULL,symbol TEXT NOT NULL,side TEXT NOT NULL CHECK(side IN ('BUY','SELL')),quantity TEXT NOT NULL,price TEXT NOT NULL,gross_value TEXT NOT NULL,fees TEXT NOT NULL,realized_pl TEXT NOT NULL)")
        con.execute("INSERT INTO paper_orders(created_at,symbol,side,quantity,price,gross_value,fees,realized_pl) VALUES(?,?,?,?,?,?,?,?)", ("2026-01-01T00:00:00+00:00","OLD","BUY","1.00000000","10.00","10.00","0.01","0.00"))
        con.execute("CREATE TABLE paper_trading_control(control_id INTEGER PRIMARY KEY CHECK(control_id=1),enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),reason TEXT,updated_at TEXT NOT NULL)")
        con.execute("INSERT INTO paper_trading_control VALUES(1,1,NULL,'2026-01-01T00:00:00+00:00')")

    ledger = PaperTradingLedger(path, starting_cash=1000)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    columns = {row["name"] for row in con.execute("PRAGMA table_info(paper_orders)")}
    con.close()
    assert {"client_order_id", "request_hash", "fee_rate", "cash_balance_after"} <= columns
    assert ledger.orders()[0]["symbol"] == "OLD"
    first = ledger.place_order("NEW", "BUY", 1, 5, client_order_id="migration-key-1")
    duplicate = ledger.place_order("NEW", "BUY", 1, 5, client_order_id="migration-key-1")
    assert duplicate["idempotency_replayed"] is True
    assert duplicate["order_id"] == first["order_id"]
    assert len(ledger.orders()) == 2
def test_restore_replaces_ledger_and_persists_starting_cash(tmp_path):
    snapshot = _backup(tmp_path / "source.db")
    target_path = tmp_path / "target.db"
    target = PaperTradingLedger(target_path, starting_cash=25000)
    target.place_order("OLD", "BUY", 1, 10)
    result = target.restore_snapshot(snapshot)
    assert result["status"] == "RESTORED"
    assert result["order_count"] == 2
    assert target.export_snapshot()["account"] == snapshot["account"]
    assert target.export_snapshot()["order_history"] == snapshot["order_history"]
    reopened = PaperTradingLedger(target_path)
    assert reopened.statistics()["starting_cash"] == "5000.00"
    assert reopened.reset()["cash_balance"] == "5000.00"


def test_restore_preserves_order_id_gaps_and_next_sequence(tmp_path):
    source = PaperTradingLedger(tmp_path / "gap-source.db", starting_cash=1000)
    source.place_order("ABC", "BUY", 1, 10)
    source.reset()
    source.place_order("ABC", "BUY", 1, 10)
    snapshot = source.export_snapshot()
    assert snapshot["order_history"][0]["order_id"] == 2
    target = PaperTradingLedger(tmp_path / "gap-target.db", starting_cash=1000)
    target.restore_snapshot(snapshot)
    assert target.place_order("ABC", "BUY", 1, 10)["order_id"] == 3


def test_invalid_backup_does_not_mutate_target(tmp_path):
    snapshot = _backup(tmp_path / "invalid-source.db")
    bad = copy.deepcopy(snapshot)
    bad["account"]["cash_balance"] = "5001.00"
    target = PaperTradingLedger(tmp_path / "target.db", starting_cash=10000)
    target.place_order("KEEP", "BUY", 1, 100)
    before = target.export_snapshot()
    with pytest.raises(BackupValidationError):
        target.restore_snapshot(bad)
    after = target.export_snapshot()
    assert after["account"] == before["account"]
    assert after["order_history"] == before["order_history"]


def test_backup_validator_rejects_oversized_history(tmp_path):
    snapshot = _backup(tmp_path / "large-source.db")
    snapshot["order_history"] = snapshot["order_history"] * 25001
    snapshot["order_count"] = len(snapshot["order_history"])
    with pytest.raises(BackupValidationError, match="limited to"):
        validate_backup(snapshot)


def test_migrates_legacy_account_schema(tmp_path):
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as con:
        con.execute("CREATE TABLE paper_account (account_id INTEGER PRIMARY KEY, cash_balance TEXT NOT NULL)")
        con.execute("INSERT INTO paper_account VALUES (1, '5000.00')")
    ledger = PaperTradingLedger(path, starting_cash=5000)
    assert ledger.statistics()["starting_cash"] == "5000.00"
    assert ledger.reset()["cash_balance"] == "5000.00"


def test_restore_rejects_positions_not_derived_from_order_history(tmp_path):
    snapshot = _backup(tmp_path / "mismatch-source.db")
    position = snapshot["account"]["positions"][0]
    position["quantity"] = "3.00000000"
    position["market_value"] = "375.00"
    position["cost_basis"] = "300.30"
    position["unrealized_pl"] = "74.70"
    snapshot["account"]["total_market_value"] = "375.00"
    snapshot["account"]["equity"] = "4999.25"
    snapshot["account"]["total_cost_basis"] = "300.30"
    snapshot["account"]["total_unrealized_pl"] = "74.70"
    with pytest.raises(BackupValidationError, match="Position"):
        validate_backup(snapshot)



def test_v3_backup_round_trip_preserves_instrument_metadata_and_caps(tmp_path):
    source = PaperTradingLedger(tmp_path / "metadata-source.db", starting_cash=10000)
    source.configure_concentration_limits(55, 30)
    source.place_order("ABC", "BUY", 2, 100, sector="Technology", issuer="ABC Holdings")
    snapshot = source.export_snapshot()
    assert snapshot["schema_version"] == 3
    assert snapshot["instrument_metadata"] == [
        {"symbol": "ABC", "sector": "TECHNOLOGY", "issuer": "ABC HOLDINGS"}
    ]
    target = PaperTradingLedger(tmp_path / "metadata-target.db", starting_cash=20000)
    target.restore_snapshot(snapshot)
    position = target.portfolio()["positions"][0]
    assert position["sector"] == "TECHNOLOGY"
    assert position["issuer"] == "ABC HOLDINGS")
    limits = target.control_status()["concentration_limits"]
    assert limits["max_sector_exposure_percent"] == "55.00"
    assert limits["max_issuer_exposure_percent"] == "30.00"


def test_v3_backup_rejects_blank_or_untraded_classification_metadata(tmp_path):
    source = PaperTradingLedger(tmp_path / "bad-metadata-source.db", starting_cash=10000)
    source.place_order("ABC", "BUY", 1, 100, sector="Technology")
    snapshot = source.export_snapshot()
    snapshot["instrument_metadata"][0]["sector"] = " "
    with pytest.raises(BackupValidationError, match="normalized printable text"):
        validate_backup(snapshot)
    snapshot = source.export_snapshot()
    snapshot["instrument_metadata"].append({"symbol": "ZZZ", "sector": "Technology", "issuer": None})
    with pytest.raises(BackupValidationError, match="absent from order history"):
        validate_backup(snapshot)


def test_legacy_v2_backup_remains_importable_without_concentration_metadata(tmp_path):
    source = PaperTradingLedger(tmp_path / "legacy-v2-source.db", starting_cash=10000)
    source.place_order("ABC", "BUY", 1, 100, client_order_id="legacy-v2-order")
    snapshot = source.export_snapshot()
    snapshot["schema_version"] = 2
    snapshot.pop("instrument_metadata")
    snapshot.pop("concentration_limits")
    target = PaperTradingLedger(tmp_path / "legacy-v2-target.db", starting_cash=20000)
    restored = target.restore_snapshot(snapshot)
    assert restored["status"] == "RESTORED"
    assert target.portfolio()["positions"][0]["symbol"] == "ABC"
    assert target.control_status()["concentration_limits"]["max_sector_exposure_percent"] == "100.00"
