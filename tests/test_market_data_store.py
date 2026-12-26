from datetime import datetime, timedelta, timezone

import pytest

from trading_intelligence.market_data_store import HistoricalOhlcvStore, MarketDataStoreError


def sample_bars(count=60):
    now = datetime.now(timezone.utc)
    rows = []
    previous = 100.0
    for index in range(count):
        close = 100.0 + index * 0.2
        opening = previous
        rows.append({
            "open": opening,
            "high": max(opening, close) + 0.5,
            "low": min(opening, close) - 0.5,
            "close": close,
            "volume": 1000 + index,
            "timestamp": (now - timedelta(days=count - index)).isoformat(),
        })
        previous = close
    return rows


def create_store(tmp_path):
    return HistoricalOhlcvStore(tmp_path / "market_data.sqlite3")


def test_import_is_persistent_and_checksum_verified(tmp_path):
    store = create_store(tmp_path)
    bars = sample_bars()
    result = store.import_dataset(
        symbol="nifty", asset_class="INDEX", timeframe="1d",
        source_name="nifty-history.csv", bars=bars,
    )
    assert result["status"] == "STORED"
    dataset_id = result["dataset"]["dataset_id"]
    assert result["dataset"]["symbol"] == "NIFTY"
    assert result["dataset"]["source_type"] == "USER_PROVIDED"
    assert result["dataset"]["live_data"] is False

    reloaded = HistoricalOhlcvStore(tmp_path / "market_data.sqlite3").get_dataset(dataset_id)
    assert reloaded["status"] == "FOUND"
    assert reloaded["checksum_verified"] is True
    assert len(reloaded["bars"]) == 60
    assert reloaded["bars"][0]["timestamp"] == bars[0]["timestamp"]


def test_identical_import_is_idempotent(tmp_path):
    store = create_store(tmp_path)
    bars = sample_bars()
    first = store.import_dataset(
        symbol="NIFTY", asset_class="INDEX", timeframe="1d",
        source_name="first.csv", bars=bars,
    )
    second = store.import_dataset(
        symbol="NIFTY", asset_class="INDEX", timeframe="1d",
        source_name="renamed.csv", bars=bars,
    )
    assert first["dataset"]["dataset_id"] == second["dataset"]["dataset_id"]
    assert second["status"] == "ALREADY_EXISTS"
    assert second["duplicate"] is True
    assert len(store.list_datasets()) == 1
    assert store.get_dataset(first["dataset"]["dataset_id"])["dataset"]["source_name"] == "first.csv"


@pytest.mark.parametrize("mutate, message", [
    (lambda bars: bars[0].pop("timestamp"), "timestamp"),
    (lambda bars: bars[1].update(timestamp=bars[0]["timestamp"]), "unique and strictly chronological"),
    (lambda bars: bars[1].update(open=float("nan")), "finite"),
    (lambda bars: bars[1].update(high=1), "OHLC range"),
    (lambda bars: bars[1].update(volume=-1), "volume"),
    (lambda bars: bars[1].update(close=True), "boolean"),
])
def test_invalid_bars_are_rejected(tmp_path, mutate, message):
    bars = sample_bars()
    mutate(bars)
    with pytest.raises(MarketDataStoreError, match=message):
        create_store(tmp_path).import_dataset(
            symbol="NIFTY", asset_class="INDEX", timeframe="1d",
            source_name="bad.csv", bars=bars,
        )


def test_future_timestamps_are_preserved_for_downstream_freshness_gates(tmp_path):
    bars = sample_bars()
    bars[-1]["timestamp"] = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    result = create_store(tmp_path).import_dataset(
        symbol="NIFTY", asset_class="INDEX", timeframe="1d",
        source_name="future.csv", bars=bars,
    )
    assert result["dataset"]["last_timestamp"] == bars[-1]["timestamp"]


def test_list_filters_by_symbol_and_respects_limit(tmp_path):
    store = create_store(tmp_path)
    for symbol in ("NIFTY", "BANKNIFTY", "SENSEX"):
        store.import_dataset(
            symbol=symbol, asset_class="INDEX", timeframe="1d",
            source_name=f"{symbol}.csv", bars=sample_bars(),
        )
    assert len(store.list_datasets(limit=2)) == 2
    assert [item["symbol"] for item in store.list_datasets(symbol="nifty")] == ["NIFTY"]


def test_missing_dataset_is_reported(tmp_path):
    with pytest.raises(MarketDataStoreError, match="not found"):
        create_store(tmp_path).get_dataset("a" * 64)


def test_content_identity_changes_when_market_series_changes(tmp_path):
    store = create_store(tmp_path)
    bars = sample_bars()
    first = store.import_dataset(
        symbol="NIFTY", asset_class="INDEX", timeframe="1d",
        source_name="first.csv", bars=bars,
    )
    changed = sample_bars()
    changed[-1]["volume"] += 1
    second = store.import_dataset(
        symbol="NIFTY", asset_class="INDEX", timeframe="1d",
        source_name="changed.csv", bars=changed,
    )
    assert first["dataset"]["dataset_id"] != second["dataset"]["dataset_id"]

def test_reload_detects_direct_database_tampering(tmp_path):
    store = create_store(tmp_path)
    saved = store.import_dataset(
        symbol="NIFTY", asset_class="INDEX", timeframe="1d",
        source_name="tamper-check.csv", bars=sample_bars(),
    )
    dataset_id = saved["dataset"]["dataset_id"]

    import sqlite3
    with sqlite3.connect(store.db_path) as connection:
        connection.execute(
            "UPDATE market_data_bars SET volume = volume + 1 WHERE dataset_id = ? AND bar_index = 0",
            (dataset_id,),
        )

    result = store.get_dataset(dataset_id)
    assert result["status"] == "INTEGRITY_CHECK_FAILED"
    assert result["checksum_verified"] is False
    # Corrupted values must never be handed to strategy/backtest callers.
    assert result["bars"] == []
