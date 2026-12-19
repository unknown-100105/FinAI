"""Local, provenance-labelled storage for user-supplied historical OHLCV data.

This store does not connect to exchanges or claim that an uploaded source is
authentic. It provides deterministic dataset identity, idempotent import,
transactional persistence and checksum verification for research reproducibility.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from trading_intelligence.engine import TIMEFRAMES

_SYMBOL = re.compile(r"^[A-Z0-9][A-Z0-9._:/-]{0,23}$")
_MAX_BARS = 2_000
_MAX_PRICE = 1_000_000_000_000.0
_MAX_VOLUME = 1_000_000_000_000_000_000.0


class MarketDataStoreError(ValueError):
    """Invalid dataset or missing local dataset."""


def _utc_timestamp(raw: Any, index: int) -> str:
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 64:
        raise MarketDataStoreError(
            f"Candle {index}: timestamp must be ISO-8601 text with a UTC offset."
        )
    try:
        parsed = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError:
        raise MarketDataStoreError(f"Candle {index}: timestamp is invalid ISO-8601.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise MarketDataStoreError(f"Candle {index}: timestamp must include a UTC offset.")
    return parsed.astimezone(timezone.utc).isoformat()


def _canonical_json(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _bars_checksum(bars: Sequence[Mapping[str, Any]]) -> str:
    return hashlib.sha256(_canonical_json(list(bars))).hexdigest()


def _normalize_bars(bars: Sequence[Mapping[str, Any]], timeframe: str) -> list[dict[str, Any]]:
    if not isinstance(bars, (list, tuple)) or not 2 <= len(bars) <= _MAX_BARS:
        raise MarketDataStoreError(f"Import must contain 2–{_MAX_BARS} candles.")

    normalized: list[dict[str, Any]] = []
    previous_timestamp: str | None = None
    for index, candle in enumerate(bars, start=1):
        if not isinstance(candle, Mapping):
            raise MarketDataStoreError(f"Candle {index}: expected an object.")
        values: dict[str, float] = {}
        for field in ("open", "high", "low", "close", "volume"):
            if isinstance(candle.get(field), bool):
                raise MarketDataStoreError(f"Candle {index}: {field} must be numeric, not boolean.")
            try:
                value = float(candle[field])
            except (KeyError, TypeError, ValueError, OverflowError):
                raise MarketDataStoreError(f"Candle {index}: {field} must be numeric.") from None
            if not math.isfinite(value):
                raise MarketDataStoreError(f"Candle {index}: {field} must be finite.")
            if field == "volume":
                if value < 0 or value > _MAX_VOLUME:
                    raise MarketDataStoreError(f"Candle {index}: volume is outside supported bounds.")
            elif value <= 0 or value > _MAX_PRICE:
                raise MarketDataStoreError(f"Candle {index}: prices must be positive and within supported bounds.")
            values[field] = value

        if (
            values["high"] < max(values["open"], values["close"], values["low"])
            or values["low"] > min(values["open"], values["close"], values["high"])
        ):
            raise MarketDataStoreError(f"Candle {index}: OHLC range is inconsistent.")

        timestamp = _utc_timestamp(candle.get("timestamp"), index)
        if previous_timestamp is not None and timestamp <= previous_timestamp:
            raise MarketDataStoreError("Candle timestamps must be unique and strictly chronological (oldest first).")
        previous_timestamp = timestamp
        normalized.append({**values, "timestamp": timestamp})

    return normalized


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _gap_count(bars: Sequence[Mapping[str, Any]], timeframe: str) -> int:
    interval_seconds = TIMEFRAMES[timeframe][0]
    timestamps = [datetime.fromisoformat(str(bar["timestamp"])) for bar in bars]
    return sum(
        1 for left, right in zip(timestamps, timestamps[1:])
        if (right - left).total_seconds() > interval_seconds * 4
    )


class HistoricalOhlcvStore:
    """A separate SQLite store for immutable, user-provided OHLCV datasets."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.db_path), timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 15000")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS market_data_datasets (
                    dataset_id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    asset_class TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    source_name TEXT NOT NULL,
                    source_type TEXT NOT NULL CHECK(source_type = 'USER_PROVIDED'),
                    imported_at TEXT NOT NULL,
                    first_timestamp TEXT NOT NULL,
                    last_timestamp TEXT NOT NULL,
                    bar_count INTEGER NOT NULL CHECK(bar_count BETWEEN 2 AND 2000),
                    content_sha256 TEXT NOT NULL,
                    gap_count INTEGER NOT NULL DEFAULT 0 CHECK(gap_count >= 0),
                    live_data INTEGER NOT NULL DEFAULT 0 CHECK(live_data = 0)
                );
                CREATE INDEX IF NOT EXISTS idx_market_data_symbol_time
                ON market_data_datasets(symbol, timeframe, imported_at DESC);
                CREATE TABLE IF NOT EXISTS market_data_bars (
                    dataset_id TEXT NOT NULL REFERENCES market_data_datasets(dataset_id) ON DELETE CASCADE,
                    bar_index INTEGER NOT NULL CHECK(bar_index >= 0),
                    timestamp_utc TEXT NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume REAL NOT NULL,
                    PRIMARY KEY(dataset_id, bar_index),
                    UNIQUE(dataset_id, timestamp_utc),
                    CHECK(open > 0 AND high > 0 AND low > 0 AND close > 0 AND volume >= 0),
                    CHECK(high >= open AND high >= close AND high >= low),
                    CHECK(low <= open AND low <= close AND low <= high)
                );
                CREATE INDEX IF NOT EXISTS idx_market_data_bars_timestamp
                ON market_data_bars(dataset_id, timestamp_utc);
                """
            )
            connection.commit()

    @staticmethod
    def _validate_metadata(
        symbol: Any, asset_class: Any, timeframe: Any, source_name: Any
    ) -> tuple[str, str, str, str]:
        if not isinstance(symbol, str):
            raise MarketDataStoreError("Symbol must be text.")
        normalized_symbol = symbol.strip().upper()
        if not _SYMBOL.fullmatch(normalized_symbol):
            raise MarketDataStoreError("Symbol must be 1–24 supported ticker characters.")
        allowed_assets = {"EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO", "FUTURES", "OPTIONS"}
        if not isinstance(asset_class, str) or asset_class not in allowed_assets:
            raise MarketDataStoreError("Unsupported asset class.")
        if not isinstance(timeframe, str) or timeframe not in TIMEFRAMES:
            raise MarketDataStoreError("Unsupported timeframe.")
        if not isinstance(source_name, str) or not source_name.strip() or len(source_name.strip()) > 120:
            raise MarketDataStoreError("Source name must contain 1–120 characters.")
        normalized_source = source_name.strip()
        if any(ord(character) < 32 for character in normalized_source):
            raise MarketDataStoreError("Source name cannot contain control characters.")
        return normalized_symbol, asset_class, timeframe, normalized_source

    def import_dataset(
        self, *, symbol: str, asset_class: str, timeframe: str,
        source_name: str, bars: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        symbol, asset_class, timeframe, source_name = self._validate_metadata(
            symbol, asset_class, timeframe, source_name
        )
        normalized = _normalize_bars(bars, timeframe)
        checksum = _bars_checksum(normalized)
        identity = {
            "symbol": symbol, "asset_class": asset_class,
            "timeframe": timeframe, "content_sha256": checksum,
        }
        dataset_id = hashlib.sha256(_canonical_json(identity)).hexdigest()
        first_timestamp = normalized[0]["timestamp"]
        last_timestamp = normalized[-1]["timestamp"]
        gap_count = _gap_count(normalized, timeframe)
        imported_at = _now()

        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT dataset_id FROM market_data_datasets WHERE dataset_id = ?",
                (dataset_id,),
            ).fetchone()
            duplicate = existing is not None
            if not duplicate:
                connection.execute(
                    """
                    INSERT INTO market_data_datasets (
                        dataset_id, symbol, asset_class, timeframe, source_name,
                        source_type, imported_at, first_timestamp, last_timestamp,
                        bar_count, content_sha256, gap_count, live_data
                    ) VALUES (?, ?, ?, ?, ?, 'USER_PROVIDED', ?, ?, ?, ?, ?, ?, 0)
                    """,
                    (
                        dataset_id, symbol, asset_class, timeframe, source_name,
                        imported_at, first_timestamp, last_timestamp,
                        len(normalized), checksum, gap_count,
                    ),
                )
                connection.executemany(
                    """
                    INSERT INTO market_data_bars (
                        dataset_id, bar_index, timestamp_utc, open, high, low, close, volume
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            dataset_id, index, bar["timestamp"], bar["open"], bar["high"],
                            bar["low"], bar["close"], bar["volume"],
                        )
                        for index, bar in enumerate(normalized)
                    ],
                )
            connection.commit()

        detail = self.get_dataset(dataset_id)
        if not detail["checksum_verified"]:
            raise MarketDataStoreError("Stored dataset checksum verification failed after import.")
        return {
            "status": "ALREADY_EXISTS" if duplicate else "STORED",
            "duplicate": duplicate,
            "dataset": {**detail["dataset"], "checksum_verified": True},
            "message": "Historical OHLCV saved locally. Source authenticity is not independently verified; this is not live market data.",
        }

    def get_dataset_metadata(self, dataset_id: str) -> dict[str, Any]:
        if not isinstance(dataset_id, str) or not re.fullmatch(r"[a-f0-9]{64}", dataset_id):
            raise MarketDataStoreError("Dataset ID must be a 64-character SHA-256 identifier.")
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM market_data_datasets WHERE dataset_id = ?", (dataset_id,)
            ).fetchone()
        if row is None:
            raise MarketDataStoreError("Dataset was not found.")
        return {
            "dataset_id": row["dataset_id"],
            "symbol": row["symbol"],
            "asset_class": row["asset_class"],
            "timeframe": row["timeframe"],
            "source_name": row["source_name"],
            "source_type": row["source_type"],
            "imported_at": row["imported_at"],
            "first_timestamp": row["first_timestamp"],
            "last_timestamp": row["last_timestamp"],
            "bar_count": row["bar_count"],
            "content_sha256": row["content_sha256"],
            "gap_count": row["gap_count"],
            "live_data": False,
        }

    def list_datasets(self, *, symbol: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        if type(limit) is not int or not 1 <= limit <= 100:
            raise MarketDataStoreError("Dataset limit must be from 1 to 100.")
        normalized_symbol = None
        if symbol is not None:
            if not isinstance(symbol, str) or not _SYMBOL.fullmatch(symbol.strip().upper()):
                raise MarketDataStoreError("Symbol filter is invalid.")
            normalized_symbol = symbol.strip().upper()
        query = "SELECT * FROM market_data_datasets"
        parameters: list[Any] = []
        if normalized_symbol:
            query += " WHERE symbol = ?"
            parameters.append(normalized_symbol)
        query += " ORDER BY imported_at DESC, dataset_id ASC LIMIT ?"
        parameters.append(limit)
        with closing(self._connect()) as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [
            {
                "dataset_id": row["dataset_id"], "symbol": row["symbol"],
                "asset_class": row["asset_class"], "timeframe": row["timeframe"],
                "source_name": row["source_name"], "source_type": row["source_type"],
                "imported_at": row["imported_at"], "first_timestamp": row["first_timestamp"],
                "last_timestamp": row["last_timestamp"], "bar_count": row["bar_count"],
                "content_sha256": row["content_sha256"], "gap_count": row["gap_count"],
                "live_data": False,
            }
            for row in rows
        ]

    def get_dataset(self, dataset_id: str) -> dict[str, Any]:
        metadata = self.get_dataset_metadata(dataset_id)
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT timestamp_utc, open, high, low, close, volume
                FROM market_data_bars WHERE dataset_id = ? ORDER BY bar_index ASC
                """,
                (dataset_id,),
            ).fetchall()
        bars = [
            {
                "timestamp": row["timestamp_utc"], "open": float(row["open"]),
                "high": float(row["high"]), "low": float(row["low"]),
                "close": float(row["close"]), "volume": float(row["volume"]),
            }
            for row in rows
        ]
        verified = len(bars) == metadata["bar_count"] and _bars_checksum(bars) == metadata["content_sha256"]
        # Never hand unverified persisted candles to downstream strategy or
        # backtest code. Keep metadata/status available for diagnosis, but fail
        # closed on the data payload itself.
        return {
            "status": "FOUND" if verified else "INTEGRITY_CHECK_FAILED",
            "dataset": metadata, "bars": bars if verified else [],
            "checksum_verified": verified, "live_data": False,
            "disclaimer": (
                "Locally stored user-provided historical OHLCV. Checksum verifies stored bytes against the import record; "
                "it does not authenticate the original provider or prove market-data correctness."
            ),
        }
