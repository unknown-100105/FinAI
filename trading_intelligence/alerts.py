"""Persistent, user-marked price alerts for the keyless trading workspace.

This module never fetches market data, sends push notifications, or places orders.
A rule is evaluated only when a caller explicitly submits a timestamped mark.
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Mapping
import re

SYMBOL_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9._:/-]{0,23}$")
MAX_ACTIVE_ALERTS = 100
MAX_PRICE = Decimal("1000000000000")


class TradingAlertError(ValueError):
    """Invalid alert rule or mark."""


class TradingAlertNotFoundError(TradingAlertError):
    """Requested alert does not exist."""


class TradingAlertConflictError(TradingAlertError):
    """Alert cannot transition from its current state."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _symbol(value: Any) -> str:
    if not isinstance(value, str):
        raise TradingAlertError("Symbol must be text.")
    result = value.strip().upper()
    if not SYMBOL_PATTERN.fullmatch(result):
        raise TradingAlertError("Symbol must be 1–24 uppercase letters, digits or . _ : / - characters.")
    return result


def _price(value: Any, label: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise TradingAlertError(f"{label} must be a valid decimal number.") from None
    if not result.is_finite() or result <= 0 or result > MAX_PRICE:
        raise TradingAlertError(f"{label} must be greater than zero and at most 1,000,000,000,000.")
    return result


def _timestamp(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 64:
        raise TradingAlertError("Observed time must be an ISO-8601 timestamp with a UTC offset.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise TradingAlertError("Observed time must be a valid ISO-8601 timestamp.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise TradingAlertError("Observed time must include a timezone offset.")
    return parsed.astimezone(timezone.utc).isoformat()


def _row(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}


class TradingAlertStore:
    """SQLite alert rules and immutable trigger events, sharing the paper DB file."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=10)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA busy_timeout=10000")
        return con

    def _initialize(self) -> None:
        with closing(self._connect()) as con, con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS trading_alerts (
                    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    condition TEXT NOT NULL CHECK (condition IN ('AT_OR_ABOVE', 'AT_OR_BELOW')),
                    threshold TEXT NOT NULL,
                    label TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'TRIGGERED', 'CANCELLED')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_price TEXT,
                    last_observed_at TEXT,
                    last_source TEXT,
                    triggered_at TEXT,
                    trigger_price TEXT,
                    trigger_source TEXT,
                    trigger_reason TEXT
                );
                CREATE INDEX IF NOT EXISTS trading_alerts_symbol_status
                    ON trading_alerts(symbol, status, alert_id);
                CREATE TABLE IF NOT EXISTS trading_alert_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id INTEGER NOT NULL REFERENCES trading_alerts(alert_id),
                    symbol TEXT NOT NULL,
                    condition TEXT NOT NULL,
                    threshold TEXT NOT NULL,
                    price TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    source TEXT NOT NULL CHECK (source IN ('user_provided', 'synthetic_demo', 'paper_fill')),
                    trigger_reason TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS trading_alert_events_time
                    ON trading_alert_events(observed_at DESC, event_id DESC);
                """
            )
            # Migrate the original two-source CHECK without losing saved events.
            event_schema = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='trading_alert_events'").fetchone()
            if event_schema is not None and "paper_fill" not in (event_schema["sql"] or ""):
                con.execute("ALTER TABLE trading_alert_events RENAME TO trading_alert_events_legacy")
                con.execute("""CREATE TABLE trading_alert_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id INTEGER NOT NULL REFERENCES trading_alerts(alert_id),
                    symbol TEXT NOT NULL, condition TEXT NOT NULL, threshold TEXT NOT NULL,
                    price TEXT NOT NULL, observed_at TEXT NOT NULL,
                    source TEXT NOT NULL CHECK (source IN ('user_provided', 'synthetic_demo', 'paper_fill')),
                    trigger_reason TEXT NOT NULL
                )""")
                con.execute("""INSERT INTO trading_alert_events
                    (event_id, alert_id, symbol, condition, threshold, price, observed_at, source, trigger_reason)
                    SELECT event_id, alert_id, symbol, condition, threshold, price, observed_at, source, trigger_reason
                    FROM trading_alert_events_legacy""")
                con.execute("DROP TABLE trading_alert_events_legacy")
                con.execute("CREATE INDEX IF NOT EXISTS trading_alert_events_time ON trading_alert_events(observed_at DESC, event_id DESC)")

    @staticmethod
    def _alert(row: sqlite3.Row) -> dict[str, Any]:
        return _row(row)

    @staticmethod
    def _event(row: sqlite3.Row) -> dict[str, Any]:
        return _row(row)

    def create(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        symbol = _symbol(payload.get("symbol"))
        condition = payload.get("condition")
        if condition not in {"AT_OR_ABOVE", "AT_OR_BELOW"}:
            raise TradingAlertError("Condition must be AT_OR_ABOVE or AT_OR_BELOW.")
        threshold = _price(payload.get("threshold"), "Threshold")
        label = payload.get("label", "")
        if not isinstance(label, str) or len(label) > 120 or any(ord(ch) < 32 and ch not in "\t" for ch in label):
            raise TradingAlertError("Alert label must be at most 120 printable characters.")
        label = " ".join(label.split())
        now = _now()
        with self._connect() as con:
            active_count = con.execute(
                "SELECT COUNT(*) FROM trading_alerts WHERE status='ACTIVE'"
            ).fetchone()[0]
            if active_count >= MAX_ACTIVE_ALERTS:
                raise TradingAlertConflictError(f"At most {MAX_ACTIVE_ALERTS} active alerts are allowed.")
            cursor = con.execute(
                """INSERT INTO trading_alerts
                   (symbol, condition, threshold, label, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'ACTIVE', ?, ?)""",
                (symbol, condition, format(threshold, "f"), label, now, now),
            )
            row = con.execute(
                "SELECT * FROM trading_alerts WHERE alert_id=?", (cursor.lastrowid,)
            ).fetchone()
            return self._alert(row)

    def list_alerts(self, limit: int = 100) -> list[dict[str, Any]]:
        bounded = max(1, min(int(limit), 200))
        with self._connect() as con:
            rows = con.execute(
                "SELECT * FROM trading_alerts ORDER BY alert_id DESC LIMIT ?", (bounded,)
            ).fetchall()
        return [self._alert(row) for row in rows]

    def list_events(self, limit: int = 100) -> list[dict[str, Any]]:
        bounded = max(1, min(int(limit), 200))
        with self._connect() as con:
            rows = con.execute(
                "SELECT * FROM trading_alert_events ORDER BY event_id DESC LIMIT ?", (bounded,)
            ).fetchall()
        return [self._event(row) for row in rows]

    def evaluate_mark(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        symbol = _symbol(payload.get("symbol"))
        price = _price(payload.get("price"), "Mark price")
        observed_at = _timestamp(payload.get("observed_at"))
        source = payload.get("source")
        if source not in {"user_provided", "synthetic_demo", "paper_fill"}:
            raise TradingAlertError("Source must be user_provided, synthetic_demo or paper_fill.")

        triggered: list[dict[str, Any]] = []
        evaluated = 0
        with self._connect() as con:
            con.execute("BEGIN IMMEDIATE")
            rows = con.execute(
                "SELECT * FROM trading_alerts WHERE symbol=? AND status='ACTIVE' ORDER BY alert_id",
                (symbol,),
            ).fetchall()
            # Validate the whole batch before mutating any rule. A stale mark must
            # not partially advance one alert while leaving another unchanged.
            for row in rows:
                previous_at = row["last_observed_at"]
                if previous_at and observed_at <= previous_at:
                    raise TradingAlertConflictError(
                        f"Mark time must be later than the last evaluated mark for alert {row['alert_id']}."
                    )
            now = _now()
            for row in rows:
                evaluated += 1
                threshold = Decimal(row["threshold"])
                previous_price = Decimal(row["last_price"]) if row["last_price"] is not None else None
                if row["condition"] == "AT_OR_ABOVE":
                    met = price >= threshold
                    previously_met = previous_price >= threshold if previous_price is not None else None
                else:
                    met = price <= threshold
                    previously_met = previous_price <= threshold if previous_price is not None else None
                reason = None
                if met and previously_met is None:
                    reason = "INITIAL_MARK_ALREADY_MET"
                elif met and previously_met is False:
                    reason = "THRESHOLD_CROSSED"

                if reason:
                    con.execute(
                        """UPDATE trading_alerts
                           SET status='TRIGGERED', updated_at=?, last_price=?, last_observed_at=?,
                               last_source=?, triggered_at=?, trigger_price=?, trigger_source=?, trigger_reason=?
                           WHERE alert_id=?""",
                        (now, format(price, "f"), observed_at, source, observed_at,
                         format(price, "f"), source, reason, row["alert_id"]),
                    )
                    cursor = con.execute(
                        """INSERT INTO trading_alert_events
                           (alert_id, symbol, condition, threshold, price, observed_at, source, trigger_reason)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (row["alert_id"], symbol, row["condition"], row["threshold"],
                         format(price, "f"), observed_at, source, reason),
                    )
                    event = con.execute(
                        "SELECT * FROM trading_alert_events WHERE event_id=?", (cursor.lastrowid,)
                    ).fetchone()
                    triggered.append(self._event(event))
                else:
                    con.execute(
                        """UPDATE trading_alerts
                           SET updated_at=?, last_price=?, last_observed_at=?, last_source=?
                           WHERE alert_id=?""",
                        (now, format(price, "f"), observed_at, source, row["alert_id"]),
                    )
        return {
            "status": "EVALUATED",
            "symbol": symbol,
            "price": format(price, "f"),
            "source": source.upper(),
            "observed_at": observed_at,
            "evaluated_count": evaluated,
            "triggered_count": len(triggered),
            "triggered": triggered,
            "disclaimer": (
                "A PAPER_FILL mark comes only from a newly committed local simulated order. Other marks are explicitly user-provided or synthetic. FinAI did not fetch a quote, send a push notification or place a broker order."
                if source == "paper_fill"
                else "Only active rules for this symbol were evaluated. FinAI did not fetch a quote, send a push notification or place an order."
            ),
        }

    def rearm(self, alert_id: int) -> dict[str, Any]:
        with self._connect() as con:
            row = con.execute(
                "SELECT * FROM trading_alerts WHERE alert_id=?", (alert_id,)
            ).fetchone()
            if row is None:
                raise TradingAlertNotFoundError("Alert was not found.")
            if row["status"] != "TRIGGERED":
                raise TradingAlertConflictError("Only a triggered alert can be re-armed.")
            con.execute(
                """UPDATE trading_alerts SET status='ACTIVE', updated_at=?,
                   triggered_at=NULL, trigger_price=NULL, trigger_source=NULL, trigger_reason=NULL
                   WHERE alert_id=?""",
                (_now(), alert_id),
            )
            return self._alert(con.execute(
                "SELECT * FROM trading_alerts WHERE alert_id=?", (alert_id,)
            ).fetchone())

    def cancel(self, alert_id: int) -> dict[str, Any]:
        with self._connect() as con:
            row = con.execute(
                "SELECT * FROM trading_alerts WHERE alert_id=?", (alert_id,)
            ).fetchone()
            if row is None:
                raise TradingAlertNotFoundError("Alert was not found.")
            if row["status"] == "CANCELLED":
                return self._alert(row)
            con.execute(
                "UPDATE trading_alerts SET status='CANCELLED', updated_at=? WHERE alert_id=?",
                (_now(), alert_id),
            )
            return self._alert(con.execute(
                "SELECT * FROM trading_alerts WHERE alert_id=?", (alert_id,)
            ).fetchone())
