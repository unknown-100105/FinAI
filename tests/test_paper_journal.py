from decimal import Decimal

import pytest

from paper_trading.journal import PaperJournalError, PaperTradeJournal
from paper_trading.ledger import PaperTradingLedger


def _trade(path):
    ledger = PaperTradingLedger(path, starting_cash=10000)
    buy = ledger.place_order("ABC", "BUY", 10, 100)
    partial = ledger.place_order("ABC", "SELL", 4, 120)
    return ledger, buy, partial


def test_journal_create_persists_order_snapshots_and_partial_close(tmp_path):
    path = tmp_path / "journal.sqlite3"
    ledger, buy, partial = _trade(path)
    journal = PaperTradeJournal(path)
    entry = journal.create_entry({
        "order_ids": [buy["order_id"], partial["order_id"]],
        "strategy_id": "trend_following",
        "setup": "EMA pullback",
        "thesis": "Higher timeframe trend remained positive.",
        "entry_reason": "Pullback held above the reference average.",
        "exit_reason": "Partial target",
        "emotional_state": "Calm",
        "lesson": "Scale out according to the plan.",
        "rating": 4,
        "tags": ["trend", "planned", "Trend"],
    })
    assert entry["symbol"] == "ABC"
    assert entry["status"] == "PARTIALLY_CLOSED"
    assert entry["order_ids"] == [buy["order_id"], partial["order_id"]]
    assert entry["sell_quantity"] == "4.00000000"
    assert entry["open_quantity"] == "6.00000000"
    assert entry["total_realized_pl"] == partial["realized_pl"]
    assert entry["tags"] == ["trend", "planned"]
    reopened = PaperTradeJournal(path)
    assert reopened.get_entry(entry["journal_id"])["thesis"] == "Higher timeframe trend remained positive."
    assert ledger.orders(200)


def test_journal_update_attaches_later_exit_and_updates_review(tmp_path):
    path = tmp_path / "journal-update.sqlite3"
    ledger, buy, partial = _trade(path)
    journal = PaperTradeJournal(path)
    entry = journal.create_entry({"order_ids": [buy["order_id"]], "strategy_id": "manual"})
    assert entry["status"] == "OPEN"
    second_exit = ledger.place_order("ABC", "SELL", 6, 110)
    updated = journal.update_entry(entry["journal_id"], {
        "order_ids": [partial["order_id"], second_exit["order_id"]],
        "exit_reason": "Target and trailing stop",
        "lesson": "Keep the initial risk fixed.",
        "rating": 3,
    })
    assert updated["status"] == "CLOSED"
    assert updated["sell_quantity"] == "10.00000000"
    assert updated["exit_reason"] == "Target and trailing stop"
    assert updated["rating"] == 3


def test_journal_rejects_unknown_mixed_symbol_sell_only_and_overclosed_orders(tmp_path):
    path = tmp_path / "journal-invalid.sqlite3"
    ledger = PaperTradingLedger(path, starting_cash=10000)
    buy = ledger.place_order("ABC", "BUY", 2, 100)
    other = ledger.place_order("XYZ", "BUY", 1, 100)
    sell = ledger.place_order("ABC", "SELL", 1, 110)
    with pytest.raises(PaperJournalError, match="Unknown paper order"):
        PaperTradeJournal(path).create_entry({"order_ids": [999], "strategy_id": "manual"})
    journal = PaperTradeJournal(path)
    with pytest.raises(PaperJournalError, match="one symbol"):
        journal.create_entry({"order_ids": [buy["order_id"], other["order_id"]], "strategy_id": "manual"})
    with pytest.raises(PaperJournalError, match="at least one BUY"):
        journal.create_entry({"order_ids": [sell["order_id"]], "strategy_id": "manual"})
    buy_extra = ledger.place_order("ABC", "BUY", 2, 100)
    over_sell = ledger.place_order("ABC", "SELL", 3, 110)
    with pytest.raises(PaperJournalError, match="follow enough linked BUY"):
        journal.create_entry({"order_ids": [buy["order_id"], over_sell["order_id"]], "strategy_id": "manual"})
    assert buy_extra["status"] == "FILLED_SIMULATED"


def test_journal_prevents_duplicate_link_and_rejects_invalid_metadata(tmp_path):
    path = tmp_path / "journal-duplicate.sqlite3"
    ledger, buy, _ = _trade(path)
    journal = PaperTradeJournal(path)
    journal.create_entry({"order_ids": [buy["order_id"]], "strategy_id": "manual"})
    with pytest.raises(PaperJournalError, match="already linked"):
        journal.create_entry({"order_ids": [buy["order_id"]], "strategy_id": "momentum"})
    with pytest.raises(PaperJournalError, match="Strategy id"):
        journal.create_entry({"order_ids": [ledger.orders(200)[0]["order_id"]], "strategy_id": "Bad Strategy"})


def test_attribution_groups_realized_pl_by_strategy_setup_and_tags(tmp_path):
    path = tmp_path / "journal-attribution.sqlite3"
    ledger = PaperTradingLedger(path, starting_cash=10000)
    buy1 = ledger.place_order("AAA", "BUY", 2, 100)
    sell1 = ledger.place_order("AAA", "SELL", 2, 120)
    buy2 = ledger.place_order("BBB", "BUY", 2, 100)
    sell2 = ledger.place_order("BBB", "SELL", 2, 90)
    journal = PaperTradeJournal(path)
    journal.create_entry({
        "order_ids": [buy1["order_id"], sell1["order_id"]],
        "strategy_id": "trend_following", "setup": "breakout", "exit_reason": "target", "tags": ["planned"],
    })
    journal.create_entry({
        "order_ids": [buy2["order_id"], sell2["order_id"]],
        "strategy_id": "mean_reversion", "setup": "reversal", "exit_reason": "stop", "tags": ["failed"],
    })
    result = journal.attribution()
    assert result["journaled_trade_count"] == 2
    assert result["unlinked_sell_order_count"] == 0
    assert result["journal_coverage_percent"] == "100.00"
    by_strategy = {row["label"]: row for row in result["by_strategy"]}
    assert by_strategy["trend_following"]["winning_trades"] == 1
    assert by_strategy["mean_reversion"]["losing_trades"] == 1
    assert by_strategy["trend_following"]["expectancy_per_closed_trade"] == by_strategy["trend_following"]["average_realized_pl"]
    assert by_strategy["trend_following"]["median_realized_pl"] == by_strategy["trend_following"]["average_realized_pl"]
    assert by_strategy["trend_following"]["best_trade_realized_pl"] == by_strategy["trend_following"]["worst_trade_realized_pl"]
    assert by_strategy["mean_reversion"]["best_trade_realized_pl"] == by_strategy["mean_reversion"]["worst_trade_realized_pl"]
    assert by_strategy["trend_following"]["average_winning_trade"] is not None
    assert by_strategy["trend_following"]["average_losing_trade"] is None
    assert by_strategy["trend_following"]["payoff_ratio"] is None
    assert by_strategy["trend_following"]["sample_warning"] == "SMALL_SAMPLE"
    assert by_strategy["mean_reversion"]["average_losing_trade"] is not None
    assert result["by_tag"][0]["trade_count"] == 1


def test_unlinked_sells_are_reported_and_reset_does_not_destroy_journal_snapshots(tmp_path):
    path = tmp_path / "journal-reset.sqlite3"
    ledger = PaperTradingLedger(path, starting_cash=10000)
    buy = ledger.place_order("ABC", "BUY", 2, 100)
    sell = ledger.place_order("ABC", "SELL", 2, 120)
    journal = PaperTradeJournal(path)
    journal.create_entry({"order_ids": [buy["order_id"], sell["order_id"]], "strategy_id": "manual"})
    ledger.place_order("XYZ", "BUY", 1, 100)
    unlinked_sell = ledger.place_order("XYZ", "SELL", 1, 90)
    result = journal.attribution()
    assert result["unlinked_sell_order_count"] == 1
    assert Decimal(result["unlinked_realized_pl"]) == Decimal(unlinked_sell["realized_pl"])
    ledger.reset()
    assert journal.list_entries()["entries"][0]["symbol"] == "ABC"
    assert journal.attribution()["journaled_trade_count"] == 1


def test_journal_export_contains_entries_and_immutable_linked_orders(tmp_path):
    path = tmp_path / "journal-export.sqlite3"
    ledger, buy, _ = _trade(path)
    journal = PaperTradeJournal(path)
    journal.create_entry({"order_ids": [buy["order_id"]], "strategy_id": "manual"})
    snapshot = journal.export_snapshot()
    assert snapshot["format"] == "finai.paper-trade-journal-backup"
    assert snapshot["entry_count"] == 1
    assert snapshot["linked_order_count"] == 1
    assert snapshot["linked_order_snapshots"][0]["order_id"] == buy["order_id"]
