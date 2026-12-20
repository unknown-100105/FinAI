"""Conservative quality diagnostics for locally stored OHLCV datasets.

A passing checksum proves only storage integrity, not source authenticity. User-
provided history is never promoted to authenticated/live data by this module.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

from trading_intelligence.engine import TIMEFRAMES


def assess_dataset_quality(
    dataset: Mapping[str, Any],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return deterministic integrity, chronology, gap and freshness diagnostics."""
    if not isinstance(dataset, Mapping):
        raise ValueError("Dataset metadata must be an object.")

    timeframe = dataset.get("timeframe")
    if not isinstance(timeframe, str) or timeframe not in TIMEFRAMES:
        raise ValueError("Dataset timeframe is unsupported.")

    checksum_verified = dataset.get("checksum_verified") is True
    gap_count = dataset.get("gap_count")
    bar_count = dataset.get("bar_count")
    if type(gap_count) is not int or gap_count < 0:
        raise ValueError("Dataset gap_count must be a non-negative integer.")
    if type(bar_count) is not int or bar_count < 2:
        raise ValueError("Dataset bar_count must be an integer of at least two.")

    raw_latest = dataset.get("last_timestamp")
    if not isinstance(raw_latest, str) or not raw_latest.strip():
        raise ValueError("Dataset last_timestamp is missing.")
    try:
        latest = datetime.fromisoformat(raw_latest.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Dataset last_timestamp must be ISO-8601.") from None
    if latest.tzinfo is None or latest.utcoffset() is None:
        raise ValueError("Dataset last_timestamp must include a UTC offset.")

    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("Quality evaluation time must include a UTC offset.")
    current = current.astimezone(timezone.utc)
    latest = latest.astimezone(timezone.utc)
    age_seconds = (current - latest).total_seconds()
    # Any future-dated observation is unusable for historical evaluation. A
    # five-minute tolerance could otherwise admit look-ahead data as recent.
    future = age_seconds < 0
    interval_seconds = TIMEFRAMES[timeframe][0]
    stale_after_seconds = max(float(interval_seconds) * 4.0, 300.0)
    stale = age_seconds > stale_after_seconds

    blockers: list[str] = []
    warnings: list[str] = []
    if not checksum_verified:
        blockers.append("stored_checksum_not_verified")
    if future:
        blockers.append("latest_bar_timestamp_is_in_the_future")
    if gap_count:
        warnings.append("dataset_contains_large_timestamp_gaps")
    if stale:
        warnings.append("latest_bar_is_stale_for_its_timeframe")
    if dataset.get("source_type") != "USER_PROVIDED":
        warnings.append("source_provenance_is_not_user_provided")

    if blockers:
        status = "BLOCKED"
    elif stale:
        status = "STALE"
    elif warnings:
        status = "DEGRADED"
    else:
        status = "HISTORICAL_RESEARCH_ONLY"

    return {
        "status": status,
        "checks": {
            "checksum_verified": checksum_verified,
            "bar_count": bar_count,
            "gap_count": gap_count,
            "future_timestamp": future,
            "stale": stale,
            "age_seconds": round(max(age_seconds, 0.0), 3),
            "stale_after_seconds": round(stale_after_seconds, 3),
        },
        "blockers": blockers,
        "warnings": warnings,
        "eligible_for_backtest": checksum_verified and not future,
        "eligible_for_live_signals": False,
        "live_data": False,
        "provenance": "USER_PROVIDED_HISTORICAL",
        "disclaimer": (
            "This report checks local storage integrity and basic timestamp freshness only. "
            "It does not authenticate prices, corporate actions, point-in-time universes, "
            "venue metadata or source identity; it never establishes live-data eligibility."
        ),
    }
