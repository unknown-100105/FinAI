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
    assert snapshot["schema_version"] == 2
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
