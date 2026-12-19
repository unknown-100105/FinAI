"""Publication-freshness and explicit validity assessment.

Publication age and explicit validity are separate dimensions. Retrieval time is
never substituted for a publication date. This is a transparent research utility,
not a source-trust score or truth assessment.
"""
from __future__ import annotations

from datetime import date, datetime, time, timezone
import math

MAX_FRESHNESS_WINDOW_DAYS = 3650


def _parse_time(value: datetime | date | str | None, *, field: str, end_of_day: bool = False) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        parsed = value
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError(f"{field} must include an explicit timezone.")
        return parsed.astimezone(timezone.utc)
    if isinstance(value, date):
        boundary = time.max if end_of_day else time.min
        return datetime.combine(value, boundary, tzinfo=timezone.utc)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a valid ISO-8601 date or timestamp.")
    text = value.strip()
    if len(text) == 10:
        try:
            parsed_date = date.fromisoformat(text)
        except ValueError:
            raise ValueError(f"{field} must be a valid ISO-8601 date or timestamp.") from None
        boundary = time.max if end_of_day else time.min
        return datetime.combine(parsed_date, boundary, tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"{field} must be a valid ISO-8601 date or timestamp.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include an explicit timezone.")
    return parsed.astimezone(timezone.utc)


def _stamp(value: datetime) -> str:
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def assess_temporal_evidence(
    *,
    published_at: datetime | date | str | None = None,
    valid_from: datetime | date | str | None = None,
    valid_until: datetime | date | str | None = None,
    as_of: datetime | date | str | None = None,
    freshness_window_days: float = 180.0,
) -> dict:
    """Assess publication age and explicit validity without fetching the source.

    Freshness states: FRESH (<= half window), AGING (<= full window), STALE
    (> full window), FUTURE, UNKNOWN. Validity states: CURRENT,
    NOT_YET_VALID, EXPIRED, UNSPECIFIED. Date-only valid_until is inclusive
    through the end of that UTC day.
    """
    if (
        isinstance(freshness_window_days, bool)
        or not isinstance(freshness_window_days, (int, float))
        or not math.isfinite(freshness_window_days)
        or not 0 < freshness_window_days <= MAX_FRESHNESS_WINDOW_DAYS
    ):
        raise ValueError("freshness_window_days must be finite and in (0, 3650].")

    reference = _parse_time(as_of, field="as_of") if as_of is not None else datetime.now(timezone.utc)
    publication = _parse_time(published_at, field="published_at")
    start = _parse_time(valid_from, field="valid_from")
    end = _parse_time(valid_until, field="valid_until", end_of_day=True)
    if start is not None and end is not None and start > end:
        raise ValueError("valid_from must not be later than valid_until.")

    age_days = None
    freshness_score = None
    warnings: list[str] = []
    if publication is None:
        freshness_state = "UNKNOWN"
        warnings.append("Publication date is missing; freshness cannot be assessed.")
    else:
        raw_age = (reference - publication).total_seconds() / 86_400
        age_days = round(raw_age, 6)
        if raw_age < 0:
            freshness_state = "FUTURE"
            warnings.append("Publication timestamp is later than the assessment date.")
        else:
            freshness_score = round(max(0.0, 1.0 - raw_age / freshness_window_days), 6)
            if raw_age <= freshness_window_days * 0.5:
                freshness_state = "FRESH"
            elif raw_age <= freshness_window_days:
                freshness_state = "AGING"
            else:
                freshness_state = "STALE"
                warnings.append("Publication is older than the configured freshness window.")

    if start is not None and reference < start:
        validity_state = "NOT_YET_VALID"
        warnings.append("Evidence validity has not started.")
    elif end is not None and reference > end:
        validity_state = "EXPIRED"
        warnings.append("Evidence validity has expired.")
    elif start is not None or end is not None:
        validity_state = "CURRENT"
    else:
        validity_state = "UNSPECIFIED"
        warnings.append("No explicit validity interval was supplied.")

    return {
        "as_of": _stamp(reference),
        "published_at": _stamp(publication) if publication is not None else None,
        "age_days": age_days,
        "freshness_window_days": float(freshness_window_days),
        "freshness_score": freshness_score,
        "freshness_state": freshness_state,
        "valid_from": _stamp(start) if start is not None else None,
        "valid_until": _stamp(end) if end is not None else None,
        "validity_state": validity_state,
        "warnings": warnings,
    }
