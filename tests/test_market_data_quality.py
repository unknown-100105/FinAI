from datetime import datetime, timedelta, timezone

import pytest

from trading_intelligence.market_data_quality import assess_dataset_quality


NOW = datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc)


def metadata(**changes):
    value = {
        "timeframe": "1d",
        "checksum_verified": True,
        "gap_count": 0,
        "bar_count": 120,
        "last_timestamp": (NOW - timedelta(hours=2)).isoformat(),
        "source_type": "USER_PROVIDED",
    }
    value.update(changes)
    return value


def test_fresh_user_history_is_research_only_not_live():
    result = assess_dataset_quality(metadata(), now=NOW)
    assert result["status"] == "HISTORICAL_RESEARCH_ONLY"
    assert result["eligible_for_backtest"] is True
    assert result["eligible_for_live_signals"] is False
    assert result["live_data"] is False


def test_unverified_checksum_blocks_dataset_use():
    result = assess_dataset_quality(metadata(checksum_verified=False), now=NOW)
    assert result["status"] == "BLOCKED"
    assert result["eligible_for_backtest"] is False
    assert result["blockers"] == ["stored_checksum_not_verified"]


def test_future_timestamp_blocks_dataset_use():
    result = assess_dataset_quality(
        metadata(last_timestamp=(NOW + timedelta(hours=1)).isoformat()), now=NOW
    )
    assert result["status"] == "BLOCKED"
    assert "latest_bar_timestamp_is_in_the_future" in result["blockers"]


@pytest.mark.parametrize("future_delta", [timedelta(seconds=1), timedelta(minutes=4)])
def test_even_slightly_future_timestamp_blocks_historical_dataset(future_delta):
    result = assess_dataset_quality(
        metadata(last_timestamp=(NOW + future_delta).isoformat()), now=NOW
    )
    assert result["status"] == "BLOCKED"
    assert result["checks"]["future_timestamp"] is True
    assert result["eligible_for_backtest"] is False
    assert "latest_bar_timestamp_is_in_the_future" in result["blockers"]

def test_stale_daily_dataset_is_not_fresh_for_signal_generation():
    result = assess_dataset_quality(
        metadata(last_timestamp=(NOW - timedelta(days=10)).isoformat()), now=NOW
    )
    assert result["status"] == "STALE"
    assert result["checks"]["stale"] is True
    assert result["eligible_for_live_signals"] is False


def test_large_gaps_are_reported_without_claiming_live_data():
    result = assess_dataset_quality(metadata(gap_count=2), now=NOW)
    assert result["status"] == "DEGRADED"
    assert result["warnings"] == ["dataset_contains_large_timestamp_gaps"]
    assert result["eligible_for_live_signals"] is False


@pytest.mark.parametrize("bad", [
    {"timeframe": "unknown"},
    {"gap_count": True},
    {"bar_count": 1},
    {"last_timestamp": "2026-12-20T08:00:00"},
])
def test_invalid_quality_metadata_fails_closed(bad):
    with pytest.raises(ValueError):
        assess_dataset_quality(metadata(**bad), now=NOW)
