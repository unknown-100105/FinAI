"""Persistent local paper-trading ledger. This module never connects to a broker."""
from __future__ import annotations

import sqlite3
import json
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any, Mapping

CENT = Decimal("0.01")
QUANTITY_STEP = Decimal("0.00000001")
DEFAULT_STARTING_CASH = Decimal("1000000.00")

from paper_trading.backup import validate_backup, order_request_fingerprint, valid_client_order_id
from paper_trading.risk_limits import DEFAULT_MAX_ORDER_NOTIONAL, DEFAULT_MAX_POSITION_NOTIONAL


class LedgerError(ValueError):
    """Invalid or unaffordable simulation order."""


class PaperTradingPausedError(LedgerError):
    """New simulated orders are blocked by the persistent safety control."""


class IdempotencyConflictError(LedgerError):
    """A client order id was reused with different normalized order inputs."""


def _money(value: Decimal) -> Decimal:
    # Quantization needs room for the integer digits plus the requested scale.
    # The default Decimal precision (28) is too small for otherwise-valid,
    # bounded API inputs and can leak InvalidOperation before a risk limit
    # rejects an oversized order. Keep this context local to avoid changing
    # arithmetic behavior in callers or other threads.
    with localcontext() as context:
        context.prec = 64
        return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _qty(value: Decimal) -> Decimal:
    with localcontext() as context:
        context.prec = 64
        return value.quantize(QUANTITY_STEP, rounding=ROUND_HALF_UP)


def _decimal(value: Any, label: str) -> Decimal:
    # Bound parsing before Decimal construction/quantization. SQLite/API inputs
    # are untrusted; enormous strings or exponents can consume resources or
    # trigger InvalidOperation later in _money/_qty.
    if isinstance(value, bool) or value is None:
        raise LedgerError(f"{label} must be a valid number.")
    raw = str(value)
    if len(raw) > 64:
        raise LedgerError(f"{label} exceeds the supported numeric representation.")
    try:
        result = Decimal(raw)
    except (InvalidOperation, ValueError, TypeError):
        raise LedgerError(f"{label} must be a valid number.") from None
    if not result.is_finite():
        raise LedgerError(f"{label} must be finite.")
    parts = result.as_tuple()
    if len(parts.digits) > 40 or not -40 <= parts.exponent <= 30:
        raise LedgerError(f"{label} exceeds the supported numeric precision or exponent.")
    if result and not -40 <= result.adjusted() <= 30:
        raise LedgerError(f"{label} exceeds the supported numeric magnitude.")
    return result


class PaperTradingLedger:
    """SQLite-backed simulator with cash, position-cost and order history."""

    def __init__(self, db_path: str | Path, starting_cash: Any = DEFAULT_STARTING_CASH, max_order_notional: Any = DEFAULT_MAX_ORDER_NOTIONAL, max_position_notional: Any = DEFAULT_MAX_POSITION_NOTIONAL):
        self.db_path = Path(db_path)
        self.starting_cash = _money(_decimal(starting_cash, "Starting cash"))
        if self.starting_cash <= 0:
            raise LedgerError("Starting cash must be greater than zero.")
        self.max_order_notional = self._normalize_notional_limit(max_order_notional, "Maximum order notional")
        self.max_position_notional = self._normalize_notional_limit(max_position_notional, "Maximum position notional")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @staticmethod
    def _normalize_notional_limit(value: Any, label: str) -> Decimal | None:
        if value is None:
            return None
        raw = _decimal(value, label)
        if raw < 0 or raw > Decimal("1000000000000"):
            raise LedgerError(f"{label} must be between 0 and 1000000000000.")
        rounded = _money(raw)
        if raw > 0 and rounded == 0:
            raise LedgerError(f"{label} must be at least 0.01.")
        return rounded if rounded > 0 else None

    @staticmethod
    def _normalize_percent_limit(value: Any, label: str) -> Decimal:
        raw = _decimal(value, label)
        if raw < 0 or raw > 100:
            raise LedgerError(f"{label} must be between 0 and 100 percent.")
        rounded = _money(raw)
        if raw > 0 and rounded == 0:
            raise LedgerError(f"{label} must be at least 0.01 percent.")
        return rounded

    @staticmethod
    def _normalize_symbol(value: Any, label: str = "Symbol") -> str:
        """Validate a symbol as text; never coerce booleans, numbers or containers."""
        if not isinstance(value, str):
            raise LedgerError(f"{label} must be text.")
        normalized = unicodedata.normalize("NFC", value).strip().upper()
        if not normalized or len(normalized) > 16 or any(
            not (ch.isalnum() or ch in ".-_") for ch in normalized
        ):
            raise LedgerError(f"{label} must be 1–16 letters, digits, dots, hyphens or underscores.")
        if any(unicodedata.category(ch) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for ch in normalized):
            raise LedgerError(f"{label} contains an unsafe control or formatting character.")
        return normalized

    @staticmethod
    def _normalize_classification_label(value: Any, label: str) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise LedgerError(f"{label} must be text.")
        # Reject invisible/control formatting before whitespace normalization;
        # otherwise tabs/newlines or bidi controls can be silently hidden in a key.
        normalized = unicodedata.normalize("NFC", value)
        if any(unicodedata.category(ch) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for ch in normalized):
            raise LedgerError(f"{label} must not contain control, format, surrogate, or line-separator characters.")
        cleaned = " ".join(normalized.split())
        if not cleaned:
            return None
        if len(cleaned) > 80:
            raise LedgerError(f"{label} must be at most 80 printable characters.")
        # Grouping keys use NFC + Unicode casefold so canonically equivalent
        # spellings and case variants cannot split concentration buckets.
        return unicodedata.normalize("NFC", cleaned.casefold().upper())

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=10)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        return con

    def _initialize(self) -> None:
        with self._connect() as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS paper_account (
                    account_id INTEGER PRIMARY KEY CHECK (account_id = 1),
                    cash_balance TEXT NOT NULL,
                    starting_cash TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_positions (
                    symbol TEXT PRIMARY KEY,
                    quantity TEXT NOT NULL,
                    average_cost TEXT NOT NULL,
                    last_simulated_price TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_orders (
                    order_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
                    quantity TEXT NOT NULL,
                    price TEXT NOT NULL,
                    gross_value TEXT NOT NULL,
                    fees TEXT NOT NULL,
                    realized_pl TEXT NOT NULL,
                    client_order_id TEXT,
                    request_hash TEXT,
                    fee_rate TEXT,
                    cash_balance_after TEXT
                );
                CREATE TABLE IF NOT EXISTS paper_trading_control (
                    control_id INTEGER PRIMARY KEY CHECK (control_id = 1),
                    enabled INTEGER NOT NULL CHECK (enabled IN (0, 1)),
                    reason TEXT,
                    risk_reducing_sells INTEGER NOT NULL DEFAULT 0 CHECK (risk_reducing_sells IN (0, 1)),
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_drawdown_guard (
                    guard_id INTEGER PRIMARY KEY CHECK (guard_id = 1),
                    max_drawdown_percent TEXT NOT NULL,
                    high_water_equity TEXT NOT NULL,
                    current_equity TEXT NOT NULL,
                    drawdown_percent TEXT NOT NULL,
                    triggered_at TEXT,
                    last_marked_at TEXT,
                    last_mark_source TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_position_stops (
                    symbol TEXT PRIMARY KEY,
                    stop_price TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(symbol) REFERENCES paper_positions(symbol) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS paper_position_contracts (
                    symbol TEXT PRIMARY KEY,
                    multiplier TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(symbol) REFERENCES paper_positions(symbol) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS paper_instrument_metadata (
                    symbol TEXT PRIMARY KEY,
                    sector TEXT,
                    issuer TEXT,
                    classification_source TEXT NOT NULL DEFAULT 'USER_SUPPLIED',
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_concentration_limits (
                    limit_id INTEGER PRIMARY KEY CHECK (limit_id = 1),
                    max_sector_exposure_percent TEXT NOT NULL,
                    max_issuer_exposure_percent TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_stop_risk_budget (
                    budget_id INTEGER PRIMARY KEY CHECK (budget_id = 1),
                    max_open_stop_risk TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
            """)
            order_columns = {row["name"] for row in con.execute("PRAGMA table_info(paper_orders)")}
            for column, definition in (("client_order_id", "TEXT"), ("request_hash", "TEXT"), ("fee_rate", "TEXT"), ("cash_balance_after", "TEXT")):
                if column not in order_columns:
                    con.execute(f"ALTER TABLE paper_orders ADD COLUMN {column} {definition}")
            con.execute("CREATE UNIQUE INDEX IF NOT EXISTS paper_orders_client_order_id_unique ON paper_orders(client_order_id) WHERE client_order_id IS NOT NULL")

            columns = {row["name"] for row in con.execute("PRAGMA table_info(paper_account)")}
            if "starting_cash" not in columns:
                con.execute("ALTER TABLE paper_account ADD COLUMN starting_cash TEXT NOT NULL DEFAULT '1000000.00'")
                con.execute("UPDATE paper_account SET starting_cash=? WHERE account_id=1", (str(self.starting_cash),))
            con.execute(
                "INSERT OR IGNORE INTO paper_account (account_id, cash_balance, starting_cash) VALUES (1, ?, ?)",
                (str(self.starting_cash), str(self.starting_cash)),
            )
            control_columns = {row["name"] for row in con.execute("PRAGMA table_info(paper_trading_control)")}
            if "risk_reducing_sells" not in control_columns:
                con.execute("ALTER TABLE paper_trading_control ADD COLUMN risk_reducing_sells INTEGER NOT NULL DEFAULT 0")
            con.execute(
                "INSERT OR IGNORE INTO paper_trading_control (control_id, enabled, reason, risk_reducing_sells, updated_at) VALUES (1, 1, NULL, 0, ?)",
                (datetime.now(timezone.utc).isoformat(),),
            )
            con.execute(
                """INSERT OR IGNORE INTO paper_drawdown_guard
                   (guard_id, max_drawdown_percent, high_water_equity, current_equity, drawdown_percent,
                    triggered_at, last_marked_at, last_mark_source)
                   VALUES (1, '0', ?, ?, '0.00', NULL, NULL, 'INITIAL')""",
                (str(self.starting_cash), str(self.starting_cash)),
            )
            con.execute(
                """INSERT OR IGNORE INTO paper_concentration_limits
                   (limit_id, max_sector_exposure_percent, max_issuer_exposure_percent, updated_at)
                   VALUES (1, '100.00', '100.00', ?)""",
                (datetime.now(timezone.utc).isoformat(),),
            )
            con.execute(
                """INSERT OR IGNORE INTO paper_stop_risk_budget
                   (budget_id, max_open_stop_risk, updated_at) VALUES (1, '0.00', ?)""",
                (datetime.now(timezone.utc).isoformat(),),
            )

    def _update_drawdown_state(
        self,
        con: sqlite3.Connection,
        now: str,
        *,
        mark_source: str | None = None,
        update_mark_timestamp: bool = False,
    ) -> dict[str, Any]:
        """Revalue the local account and latch the entry guard when its loss limit is reached."""
        account = con.execute("SELECT cash_balance FROM paper_account WHERE account_id=1").fetchone()
        if account is None:
            raise LedgerError("Paper account is not initialized.")
        positions = con.execute(
            "SELECT quantity, last_simulated_price FROM paper_positions WHERE CAST(quantity AS REAL)>0"
        ).fetchall()
        market_value = sum(
            (_money(Decimal(row["quantity"]) * Decimal(row["last_simulated_price"])) for row in positions),
            Decimal("0.00"),
        )
        current_equity = _money(Decimal(account["cash_balance"]) + market_value)
        guard = con.execute("SELECT * FROM paper_drawdown_guard WHERE guard_id=1").fetchone()
        if guard is None:
            raise LedgerError("Paper drawdown guard is not initialized.")
        high_water = max(_money(Decimal(guard["high_water_equity"])), current_equity)
        drawdown = _money((high_water - current_equity) / high_water * Decimal("100")) if high_water > 0 else Decimal("0.00")
        threshold = _money(Decimal(guard["max_drawdown_percent"]))
        triggered_at = guard["triggered_at"]
        if threshold > 0 and triggered_at is None and drawdown >= threshold:
            triggered_at = now
            reason = (
                f"Portfolio drawdown guard triggered at {drawdown:.2f}% "
                f"(configured limit {threshold:.2f}%). New BUY orders are blocked; "
                "SELL orders may only reduce existing holdings."
            )
            con.execute(
                """UPDATE paper_trading_control
                   SET enabled=0, reason=?, risk_reducing_sells=1, updated_at=?
                   WHERE control_id=1""",
                (reason, now),
            )
        last_marked_at = now if update_mark_timestamp else guard["last_marked_at"]
        last_mark_source = mark_source or guard["last_mark_source"]
        con.execute(
            """UPDATE paper_drawdown_guard
               SET high_water_equity=?, current_equity=?, drawdown_percent=?, triggered_at=?,
                   last_marked_at=?, last_mark_source=?
               WHERE guard_id=1""",
            (str(high_water), str(current_equity), str(drawdown), triggered_at, last_marked_at, last_mark_source),
        )
        return {
            "status": "TRIGGERED" if triggered_at else ("ARMED" if threshold > 0 else "DISABLED"),
            "max_drawdown_percent": str(threshold),
            "high_water_equity": str(high_water),
            "current_equity": str(current_equity),
            "current_drawdown_percent": str(drawdown),
            "triggered_at": triggered_at,
            "last_marked_at": last_marked_at,
            "last_mark_source": last_mark_source,
        }

    def concentration_status(self) -> dict[str, Any]:
        """Return persisted sector/issuer caps and current marked exposure coverage."""
        con = self._connect()
        try:
            limits = con.execute(
                "SELECT max_sector_exposure_percent, max_issuer_exposure_percent FROM paper_concentration_limits WHERE limit_id=1"
            ).fetchone()
            account = con.execute("SELECT cash_balance FROM paper_account WHERE account_id=1").fetchone()
            rows = con.execute(
                """SELECT p.symbol, p.quantity, p.last_simulated_price, m.sector, m.issuer
                   FROM paper_positions p
                   LEFT JOIN paper_instrument_metadata m ON m.symbol=p.symbol
                   WHERE CAST(p.quantity AS REAL)>0 ORDER BY p.symbol"""
            ).fetchall()
        finally:
            con.close()
        if limits is None or account is None:
            raise LedgerError("Paper concentration controls are not initialized.")
        sector_cap = _money(Decimal(limits["max_sector_exposure_percent"]))
        issuer_cap = _money(Decimal(limits["max_issuer_exposure_percent"]))
        sector_active = Decimal("0") < sector_cap < Decimal("100")
        issuer_active = Decimal("0") < issuer_cap < Decimal("100")
        cash = _money(Decimal(account["cash_balance"]))
        market_value = Decimal("0.00")
        sectors: dict[str, Decimal] = {}
        issuers: dict[str, Decimal] = {}
        unclassified_sector = 0
        unclassified_issuer = 0
        for row in rows:
            value = _money(Decimal(row["quantity"]) * Decimal(row["last_simulated_price"]))
            market_value += value
            # Canonicalize persisted values on read as well as on write. This
            # protects older SQLite ledgers created before canonical keys were
            # enforced and prevents mixed-case legacy rows splitting exposure.
            sector_key = self._normalize_classification_label(row["sector"], "Sector")
            issuer_key = self._normalize_classification_label(row["issuer"], "Issuer")
            if sector_key:
                sectors[sector_key] = sectors.get(sector_key, Decimal("0.00")) + value
            else:
                unclassified_sector += 1
            if issuer_key:
                issuers[issuer_key] = issuers.get(issuer_key, Decimal("0.00")) + value
            else:
                unclassified_issuer += 1
        equity = _money(cash + market_value)
        sector_percentages = {
            key: _money(value / equity * Decimal("100")) if equity > 0 else Decimal("0.00")
            for key, value in sorted(sectors.items())
        }
        issuer_percentages = {
            key: _money(value / equity * Decimal("100")) if equity > 0 else Decimal("0.00")
            for key, value in sorted(issuers.items())
        }
        breaches = []
        if sector_active:
            breaches.extend(
                {"dimension": "SECTOR", "label": key, "exposure_percent": str(value), "limit_percent": str(sector_cap)}
                for key, value in sector_percentages.items() if value > sector_cap
            )
        if issuer_active:
            breaches.extend(
                {"dimension": "ISSUER", "label": key, "exposure_percent": str(value), "limit_percent": str(issuer_cap)}
                for key, value in issuer_percentages.items() if value > issuer_cap
            )
        return {
            "max_sector_exposure_percent": str(sector_cap),
            "max_issuer_exposure_percent": str(issuer_cap),
            "sector_limit_enabled": sector_active,
            "issuer_limit_enabled": issuer_active,
            "open_positions": len(rows),
            "classified_sector_positions": len(rows) - unclassified_sector,
            "classified_issuer_positions": len(rows) - unclassified_issuer,
            "unclassified_sector_positions": unclassified_sector,
            "unclassified_issuer_positions": unclassified_issuer,
            "classification_required_for_new_buys": sector_active or issuer_active,
            "current_sector_exposure_percent": {key: str(value) for key, value in sector_percentages.items()},
            "current_issuer_exposure_percent": {key: str(value) for key, value in issuer_percentages.items()},
            "max_observed_sector_exposure_percent": str(max(sector_percentages.values(), default=Decimal("0.00"))),
            "max_observed_issuer_exposure_percent": str(max(issuer_percentages.values(), default=Decimal("0.00"))),
            "existing_breaches": breaches,
            "currency": "INR",
            "classification_source": "USER_SUPPLIED",
            "valuation_note": "Exposure uses the ledger's last simulated fill or user-supplied mark; classifications are manually supplied and not externally verified.",
        }

    def configure_concentration_limits(
        self, max_sector_exposure_percent: Any, max_issuer_exposure_percent: Any
    ) -> dict[str, Any]:
        """Persist 0–100% caps; zero disables a dimension and 100 is effectively uncapped."""
        sector_cap = self._normalize_percent_limit(max_sector_exposure_percent, "Maximum sector exposure")
        issuer_cap = self._normalize_percent_limit(max_issuer_exposure_percent, "Maximum issuer exposure")
        now = datetime.now(timezone.utc).isoformat()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            con.execute(
                """UPDATE paper_concentration_limits
                   SET max_sector_exposure_percent=?, max_issuer_exposure_percent=?, updated_at=?
                   WHERE limit_id=1""",
                (str(sector_cap), str(issuer_cap), now),
            )
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return self.control_status()

    def set_instrument_metadata(self, symbol: str, *, sector: Any = None, issuer: Any = None) -> dict[str, Any]:
        """Attach user-supplied sector/issuer labels to a previously traded symbol."""
        normalized_symbol = self._normalize_symbol(symbol)
        clean_sector = self._normalize_classification_label(sector, "Sector")
        clean_issuer = self._normalize_classification_label(issuer, "Issuer")
        if clean_sector is None and clean_issuer is None:
            raise LedgerError("Provide a sector, an issuer, or both.")
        now = datetime.now(timezone.utc).isoformat()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            known = con.execute("SELECT 1 FROM paper_orders WHERE symbol=? LIMIT 1", (normalized_symbol,)).fetchone()
            if known is None:
                raise LedgerError("Place a paper order for this symbol before adding its classification.")
            existing = con.execute(
                "SELECT sector, issuer FROM paper_instrument_metadata WHERE symbol=?", (normalized_symbol,)
            ).fetchone()
            position = con.execute(
                "SELECT quantity FROM paper_positions WHERE symbol=?", (normalized_symbol,)
            ).fetchone()
            is_open = position is not None and Decimal(position["quantity"]) > 0
            if is_open and existing is not None:
                if clean_sector is not None and existing["sector"] is not None and clean_sector != existing["sector"]:
                    raise LedgerError("Cannot change an open position's sector classification; close it first.")
                if clean_issuer is not None and existing["issuer"] is not None and clean_issuer != existing["issuer"]:
                    raise LedgerError("Cannot change an open position's issuer classification; close it first.")
            con.execute(
                """INSERT INTO paper_instrument_metadata(symbol, sector, issuer, classification_source, updated_at)
                   VALUES(?, ?, ?, 'USER_SUPPLIED', ?)
                   ON CONFLICT(symbol) DO UPDATE SET
                     sector=COALESCE(excluded.sector, paper_instrument_metadata.sector),
                     issuer=COALESCE(excluded.issuer, paper_instrument_metadata.issuer),
                     classification_source='USER_SUPPLIED', updated_at=excluded.updated_at""",
                (normalized_symbol, clean_sector, clean_issuer, now),
            )
            saved = con.execute(
                "SELECT sector, issuer FROM paper_instrument_metadata WHERE symbol=?", (normalized_symbol,)
            ).fetchone()
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return {
            "status": "UPDATED",
            "symbol": normalized_symbol,
            "sector": saved["sector"],
            "issuer": saved["issuer"],
            "risk_controls": self.concentration_status(),
            "disclaimer": "Classification is user-supplied metadata, not an exchange-verified industry or legal-entity mapping.",
        }

    def _enforce_concentration_limits(
        self,
        con: sqlite3.Connection,
        *,
        symbol: str,
        quantity: Decimal,
        price: Decimal,
        gross: Decimal,
        fees: Decimal,
        cash: Decimal,
        held_quantity: Decimal,
        sector: str | None,
        issuer: str | None,
    ) -> None:
        limits = con.execute(
            "SELECT max_sector_exposure_percent, max_issuer_exposure_percent FROM paper_concentration_limits WHERE limit_id=1"
        ).fetchone()
        if limits is None:
            raise LedgerError("Paper concentration controls are not initialized.")
        sector_cap = _money(Decimal(limits["max_sector_exposure_percent"]))
        issuer_cap = _money(Decimal(limits["max_issuer_exposure_percent"]))
        sector_active = Decimal("0") < sector_cap < Decimal("100")
        issuer_active = Decimal("0") < issuer_cap < Decimal("100")
        if not sector_active and not issuer_active:
            return
        rows = con.execute(
            """SELECT p.symbol, p.quantity, p.last_simulated_price, m.sector, m.issuer
               FROM paper_positions p
               LEFT JOIN paper_instrument_metadata m ON m.symbol=p.symbol
               WHERE CAST(p.quantity AS REAL)>0 ORDER BY p.symbol"""
        ).fetchall()
        if sector_active and sector is None:
            raise LedgerError("Sector classification is required before a BUY while the sector exposure cap is active.")
        if issuer_active and issuer is None:
            raise LedgerError("Issuer classification is required before a BUY while the issuer exposure cap is active.")
        market_value = Decimal("0.00")
        sector_values: dict[str, Decimal] = {}
        issuer_values: dict[str, Decimal] = {}
        target_seen = False
        for row in rows:
            current_symbol = row["symbol"]
            current_sector = sector if current_symbol == symbol else row["sector"]
            current_issuer = issuer if current_symbol == symbol else row["issuer"]
            if sector_active and not current_sector:
                raise LedgerError(f"Classify every open position's sector before placing BUY orders; {current_symbol} is unclassified.")
            if issuer_active and not current_issuer:
                raise LedgerError(f"Classify every open position's issuer before placing BUY orders; {current_symbol} is unclassified.")
            if current_symbol == symbol:
                value = _money((held_quantity + quantity) * price)
                target_seen = True
            else:
                value = _money(Decimal(row["quantity"]) * Decimal(row["last_simulated_price"]))
            market_value += value
            sector_key = self._normalize_classification_label(current_sector, "Sector")
            issuer_key = self._normalize_classification_label(current_issuer, "Issuer")
            if sector_key:
                sector_values[sector_key] = sector_values.get(sector_key, Decimal("0.00")) + value
            if issuer_key:
                issuer_values[issuer_key] = issuer_values.get(issuer_key, Decimal("0.00")) + value
        if not target_seen:
            value = _money(quantity * price)
            market_value += value
            if sector:
                sector_values[sector] = sector_values.get(sector, Decimal("0.00")) + value
            if issuer:
                issuer_values[issuer] = issuer_values.get(issuer, Decimal("0.00")) + value
        projected_equity = _money(cash - gross - fees + market_value)
        if projected_equity <= 0:
            raise LedgerError("Projected paper-account equity must remain positive.")
        if sector_active:
            for group, value in sector_values.items():
                exposure = value / projected_equity * Decimal("100")
                if exposure > sector_cap:
                    raise LedgerError(
                        f"Projected sector exposure for {group} is {exposure:.2f}%, above the configured {sector_cap:.2f}% cap."
                    )
        if issuer_active:
            for group, value in issuer_values.items():
                exposure = value / projected_equity * Decimal("100")
                if exposure > issuer_cap:
                    raise LedgerError(
                        f"Projected issuer exposure for {group} is {exposure:.2f}%, above the configured {issuer_cap:.2f}% cap."
                    )

    def control_status(self) -> dict[str, Any]:
        """Return persisted order-entry limits and portfolio drawdown guard state."""
        con = self._connect()
        try:
            row = con.execute(
                "SELECT enabled, reason, risk_reducing_sells, updated_at FROM paper_trading_control WHERE control_id=1"
            ).fetchone()
            guard = con.execute("SELECT * FROM paper_drawdown_guard WHERE guard_id=1").fetchone()
            open_positions = con.execute(
                "SELECT COUNT(*) AS count FROM paper_positions WHERE CAST(quantity AS REAL)>0"
            ).fetchone()["count"]
        finally:
            con.close()
        limit_info = {
            "max_order_notional": str(self.max_order_notional) if self.max_order_notional is not None else None,
            "max_order_notional_currency": "INR",
            "limit_enabled": self.max_order_notional is not None,
            "max_position_notional": str(self.max_position_notional) if self.max_position_notional is not None else None,
            "max_position_notional_currency": "INR",
            "position_limit_enabled": self.max_position_notional is not None,
        }
        concentration = self.concentration_status()
        enabled = bool(row["enabled"]) if row is not None else True
        risk_reducing_sells = bool(row["risk_reducing_sells"]) if row is not None else False
        threshold = _money(Decimal(guard["max_drawdown_percent"])) if guard is not None else Decimal("0")
        triggered_at = guard["triggered_at"] if guard is not None else None
        guard_status = "TRIGGERED" if triggered_at else ("ARMED" if threshold > 0 else "DISABLED")
        drawdown_guard = {
            "enabled": threshold > 0,
            "status": guard_status,
            "max_drawdown_percent": str(threshold),
            "high_water_equity": guard["high_water_equity"] if guard is not None else None,
            "current_equity": guard["current_equity"] if guard is not None else None,
            "current_drawdown_percent": guard["drawdown_percent"] if guard is not None else "0.00",
            "triggered_at": triggered_at,
            "last_marked_at": guard["last_marked_at"] if guard is not None else None,
            "last_mark_source": guard["last_mark_source"] if guard is not None else "UNAVAILABLE",
            "open_positions": int(open_positions),
            "allow_risk_reducing_sells": risk_reducing_sells,
            "valuation_note": (
                "The latest account value uses manually supplied marks."
                if guard is not None and guard["last_mark_source"] == "USER_SUPPLIED_PRICES"
                else "Values use the last simulated prices (fills and/or marks), not live quotes. Refresh every open symbol before relying on drawdown."
            ),
        }
        return {
            "mode": "PAPER_TRADING",
            "enabled": enabled,
            "status": "ACTIVE" if enabled else "PAUSED",
            "reason": row["reason"] if row is not None else None,
            "updated_at": row["updated_at"] if row is not None else None,
            "risk_reducing_sells": risk_reducing_sells,
            "drawdown_guard": drawdown_guard,
            "concentration_limits": concentration,
            **limit_info,
        }

    def drawdown_guard_status(self) -> dict[str, Any]:
        """Return only the persistent drawdown guard snapshot."""
        return self.control_status()["drawdown_guard"]

    def set_trading_enabled(self, enabled: bool, *, reason: str = "") -> dict[str, Any]:
        """Persist the local order-entry switch; a triggered drawdown lock needs acknowledgement."""
        if not isinstance(enabled, bool):
            raise LedgerError("enabled must be a boolean.")
        if not isinstance(reason, str) or len(reason) > 160 or any(ch in reason for ch in "\r\n"):
            raise LedgerError("reason must be text up to 160 characters without line breaks.")
        cleaned_reason = reason.strip()
        updated_at = datetime.now(timezone.utc).isoformat()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            guard = con.execute("SELECT triggered_at FROM paper_drawdown_guard WHERE guard_id=1").fetchone()
            control = con.execute(
                "SELECT risk_reducing_sells FROM paper_trading_control WHERE control_id=1"
            ).fetchone()
            if enabled and guard is not None and guard["triggered_at"] is not None:
                raise PaperTradingPausedError(
                    "Portfolio drawdown guard remains latched. Close all open positions and explicitly acknowledge the guard before resuming BUY orders."
                )
            if enabled:
                stored_reason = None
                risk_reducing_sells = 0
            else:
                stored_reason = cleaned_reason or "Paused by user"
                risk_reducing_sells = (
                    int(bool(control["risk_reducing_sells"]))
                    if guard is not None and guard["triggered_at"] is not None and control is not None
                    else 0
                )
            con.execute(
                """UPDATE paper_trading_control
                   SET enabled=?, reason=?, risk_reducing_sells=?, updated_at=?
                   WHERE control_id=1""",
                (1 if enabled else 0, stored_reason, risk_reducing_sells, updated_at),
            )
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return self.control_status()

    def configure_drawdown_guard(self, max_drawdown_percent: Any) -> dict[str, Any]:
        """Set a 0–100% close-mark drawdown threshold; zero disables future triggering."""
        raw_threshold = _decimal(max_drawdown_percent, "Maximum drawdown percent")
        if raw_threshold < 0 or raw_threshold > 100:
            raise LedgerError("Maximum drawdown percent must be between 0 and 100.")
        threshold = _money(raw_threshold)
        if raw_threshold > 0 and threshold == 0:
            raise LedgerError("Maximum drawdown percent must be at least 0.01.")
        now = datetime.now(timezone.utc).isoformat()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            con.execute(
                "UPDATE paper_drawdown_guard SET max_drawdown_percent=? WHERE guard_id=1",
                (str(threshold),),
            )
            self._update_drawdown_state(con, now)
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return self.control_status()

    def mark_to_market(self, prices: dict[str, Any]) -> dict[str, Any]:
        """Apply a complete user-supplied mark set and evaluate the persistent drawdown guard."""
        if not isinstance(prices, dict) or len(prices) > 100:
            raise LedgerError("Prices must be an object containing at most 100 open-position marks.")
        normalized: dict[str, Decimal] = {}
        for raw_symbol, raw_price in prices.items():
            symbol = self._normalize_symbol(raw_symbol, "Mark symbol")
            if symbol in normalized:
                raise LedgerError("Mark symbols must be unique after normalization.")
            price = _money(_decimal(raw_price, f"Mark price for {symbol}"))
            if price <= 0 or price > Decimal("1000000000"):
                raise LedgerError("Mark prices must be greater than zero and at most 1000000000.")
            normalized[symbol] = price
        now = datetime.now(timezone.utc).isoformat()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            rows = con.execute(
                "SELECT symbol FROM paper_positions WHERE CAST(quantity AS REAL)>0 ORDER BY symbol"
            ).fetchall()
            expected = {row["symbol"] for row in rows}
            supplied = set(normalized)
            missing = sorted(expected - supplied)
            unknown = sorted(supplied - expected)
            if missing or unknown:
                details = []
                if missing:
                    details.append("missing marks: " + ", ".join(missing))
                if unknown:
                    details.append("unknown or closed symbols: " + ", ".join(unknown))
                raise LedgerError("A complete mark set is required (" + "; ".join(details) + ").")
            for symbol, price in normalized.items():
                con.execute("UPDATE paper_positions SET last_simulated_price=? WHERE symbol=?", (str(price), symbol))
            self._update_drawdown_state(con, now, mark_source="USER_SUPPLIED_PRICES", update_mark_timestamp=True)
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return {
            "status": "MARKED",
            "portfolio": self.portfolio(),
            "risk_controls": self.drawdown_guard_status(),
            "disclaimer": "Marks are user-supplied simulation inputs, not live market prices or broker valuations.",
        }

    def acknowledge_drawdown_guard(self, *, confirm: bool = False) -> dict[str, Any]:
        """Clear a triggered lock only after explicit confirmation and a flat paper account."""
        if not confirm:
            raise LedgerError("Explicit confirmation is required to acknowledge the drawdown guard.")
        now = datetime.now(timezone.utc).isoformat()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            guard = con.execute("SELECT triggered_at FROM paper_drawdown_guard WHERE guard_id=1").fetchone()
            if guard is None or guard["triggered_at"] is None:
                raise LedgerError("The drawdown guard is not triggered.")
            count = con.execute("SELECT COUNT(*) AS count FROM paper_positions WHERE CAST(quantity AS REAL)>0").fetchone()["count"]
            if count:
                raise LedgerError("Close all open paper positions before acknowledging the drawdown guard.")
            account = con.execute("SELECT cash_balance FROM paper_account WHERE account_id=1").fetchone()
            if account is None:
                raise LedgerError("Paper account is not initialized.")
            equity = _money(Decimal(account["cash_balance"]))
            con.execute(
                """UPDATE paper_drawdown_guard
                   SET high_water_equity=?, current_equity=?, drawdown_percent='0.00',
                       triggered_at=NULL, last_marked_at=?, last_mark_source='ACKNOWLEDGED_AFTER_REVIEW'
                   WHERE guard_id=1""",
                (str(equity), str(equity), now),
            )
            con.execute(
                """UPDATE paper_trading_control
                   SET enabled=1, reason=NULL, risk_reducing_sells=0, updated_at=?
                   WHERE control_id=1""",
                (now,),
            )
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return self.control_status()

    def configure_stop_risk_budget(self, max_open_stop_risk: Any) -> dict[str, Any]:
        """Persist a maximum aggregate INR stop-risk budget; zero disables enforcement."""
        raw = _decimal(max_open_stop_risk, "Maximum open stop-risk budget")
        if raw < 0 or raw > Decimal("1000000000000"):
            raise LedgerError("Maximum open stop-risk budget must be between 0 and 1000000000000 INR.")
        budget = _money(raw)
        if raw > 0 and budget == 0:
            raise LedgerError("A positive stop-risk budget must be at least 0.01 INR.")
        now = datetime.now(timezone.utc).isoformat()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            con.execute(
                "UPDATE paper_stop_risk_budget SET max_open_stop_risk=?, updated_at=? WHERE budget_id=1",
                (str(budget), now),
            )
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return self.stop_risk_budget_status()

    def stop_risk_budget_status(self) -> dict[str, Any]:
        """Read the configured limit and its exposure from one SQLite snapshot.

        A second connection here could otherwise pair a newly changed budget
        with an older/newer position set while an order commits concurrently.
        """
        from paper_trading.stop_risk import summarize_open_stop_risk

        con = self._connect()
        try:
            con.execute("BEGIN")
            row = con.execute(
                "SELECT max_open_stop_risk, updated_at FROM paper_stop_risk_budget WHERE budget_id=1"
            ).fetchone()
            if row is None:
                raise LedgerError("Paper stop-risk budget is not initialized.")
            rows = con.execute(
                """SELECT p.symbol, p.quantity, p.average_cost, s.stop_price,
                          COALESCE(c.multiplier, '1') AS multiplier
                   FROM paper_positions p
                   LEFT JOIN paper_position_stops s ON s.symbol=p.symbol
                   LEFT JOIN paper_position_contracts c ON c.symbol=p.symbol
                   WHERE CAST(p.quantity AS REAL)>0 ORDER BY p.symbol"""
            ).fetchall()
            summary = summarize_open_stop_risk([dict(item) for item in rows])
            limit = Decimal(row["max_open_stop_risk"])
            current = Decimal(summary["total_stop_risk"]) if summary["total_stop_risk"] is not None else None
            result = {
                "enabled": limit > 0,
                "max_open_stop_risk": str(limit),
                "current_open_stop_risk": str(current) if current is not None else None,
                "complete": summary["complete"],
                "within_budget": (current is not None and current <= limit) if limit > 0 else None,
                "updated_at": row["updated_at"],
                "currency": "INR",
            }
            con.commit()
            return result
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def place_order(
        self, symbol: str, side: str, quantity: Any, price: Any,
        fee_rate: Any = Decimal("0.001"), *, client_order_id: str | None = None,
        sector: Any = None, issuer: Any = None, stop_price: Any = None,
        suitability: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        symbol = self._normalize_symbol(symbol)
        side = str(side).strip().upper()
        if side not in {"BUY", "SELL"}:
            raise LedgerError("Side must be BUY or SELL.")
        incoming_sector = self._normalize_classification_label(sector, "Sector")
        incoming_issuer = self._normalize_classification_label(issuer, "Issuer")
        if side == "SELL" and (incoming_sector is not None or incoming_issuer is not None):
            raise LedgerError("Supply sector/issuer metadata with a BUY or use the instrument metadata endpoint.")
        if side == "SELL" and stop_price is not None:
            raise LedgerError("Supply a protective stop only with a BUY paper order.")
        qty = _qty(_decimal(quantity, "Quantity"))
        unit_price = _money(_decimal(price, "Price"))
        rate = _decimal(fee_rate, "Fee rate")
        if qty <= 0:
            raise LedgerError("Quantity must be greater than zero.")
        if unit_price <= 0:
            raise LedgerError("Price must be greater than zero.")
        if rate < 0 or rate > Decimal("0.02"):
            raise LedgerError("Fee rate must be between 0 and 2 percent.")
        if client_order_id is not None and not valid_client_order_id(client_order_id):
            raise LedgerError("Client order id must be 1–64 ASCII letters, digits, dots, hyphens, underscores or colons.")
        suitability_payload: dict[str, Any] | None = None
        suitability_identity: str | None = None
        if suitability is not None:
            if not isinstance(suitability, Mapping):
                raise LedgerError("Suitability evidence must be an object.")
            try:
                suitability_payload = dict(suitability)
                suitability_identity = json.dumps(suitability_payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
            except (TypeError, ValueError):
                raise LedgerError("Suitability evidence must contain JSON-safe finite values.") from None
            if side != "BUY":
                raise LedgerError("Suitability evidence is accepted only for BUY paper orders.")
            if client_order_id is None:
                raise LedgerError("A client_order_id is required for suitability-gated paper orders.")
        try:
            request_hash = order_request_fingerprint(symbol, side, qty, unit_price, rate) if client_order_id is not None else None
            if request_hash is not None:
                # Risk and classification metadata are part of the order intent.
                # Preserve legacy hashes for orders without these optional fields,
                # including the established stop-only hash format.
                import hashlib
                if stop_price is not None:
                    stop_identity = str(_money(_decimal(stop_price, "Stop price")))
                    request_hash = hashlib.sha256(f"{request_hash}|stop={stop_identity}".encode("utf-8")).hexdigest()
                if incoming_sector is not None or incoming_issuer is not None:
                    classification_identity = (
                        f"{request_hash}|sector={incoming_sector or ''}|issuer={incoming_issuer or ''}"
                    )
                    request_hash = hashlib.sha256(classification_identity.encode("utf-8")).hexdigest()
                if suitability_payload is not None:
                    request_hash = hashlib.sha256(f"{request_hash}|suitability={suitability_identity}".encode("utf-8")).hexdigest()
        except (ValueError, LedgerError) as exc:
            raise LedgerError(str(exc)) from None
        stored_fee_rate = format(rate.normalize(), "f") if client_order_id is not None and rate else ("0" if client_order_id is not None else None)
        gross = _money(qty * unit_price)
        fees = _money(gross * rate)
        realized_pl = Decimal("0.00")
        now = datetime.now(timezone.utc).isoformat()

        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            if client_order_id is not None:
                existing = con.execute("SELECT * FROM paper_orders WHERE client_order_id=?", (client_order_id,)).fetchone()
                if existing is not None:
                    if existing["request_hash"] != request_hash:
                        raise IdempotencyConflictError("Client order id was already used for different order parameters.")
                    if existing["cash_balance_after"] is None:
                        raise LedgerError("Stored idempotent order is missing replay metadata; restore a verified backup or reset the simulator.")
                    con.commit()
                    return {
                        "order_id": existing["order_id"], "created_at": existing["created_at"],
                        "symbol": existing["symbol"], "side": existing["side"],
                        "quantity": existing["quantity"], "price": existing["price"],
                        "gross_value": existing["gross_value"], "fees": existing["fees"],
                        "realized_pl": existing["realized_pl"], "cash_balance": existing["cash_balance_after"],
                        "client_order_id": client_order_id, "status": "FILLED_SIMULATED",
                        "idempotency_replayed": True,
                        "suitability_decision": {"recommendation": "IDEMPOTENT_REPLAY", "reasons": []} if suitability_payload is not None else None,
                    }
            suitability_decision: dict[str, Any] | None = None
            if suitability_payload is not None:
                # The gate runs after BEGIN IMMEDIATE and before any ledger mutation.
                from trading_intelligence.suitability_gate import SuitabilityInput, evaluate_suitability
                try:
                    raw_observed = suitability_payload.get("observed_at")
                    observed_at = datetime.fromisoformat(raw_observed.replace("Z", "+00:00")) if isinstance(raw_observed, str) else None
                    evaluated_at = datetime.now(timezone.utc)
                    raw_event_observed = suitability_payload.get("event_context_observed_at")
                    event_observed_at = (
                        datetime.fromisoformat(raw_event_observed.replace("Z", "+00:00"))
                        if isinstance(raw_event_observed, str) else None
                    )
                    event_max_age = suitability_payload.get("max_event_context_age_seconds", 900)
                    event_age = (
                        (evaluated_at - event_observed_at.astimezone(timezone.utc)).total_seconds()
                        if event_observed_at is not None
                        and event_observed_at.tzinfo is not None
                        and event_observed_at.utcoffset() is not None
                        else None
                    )
                    event_context_fresh = (
                        bool(suitability_payload.get("event_context_available"))
                        and event_age is not None
                        and isinstance(event_max_age, (int, float))
                        and not isinstance(event_max_age, bool)
                        and 0 < event_max_age <= 86400
                        and -30 <= event_age <= event_max_age
                    )
                    decision = evaluate_suitability(SuitabilityInput(
                        strategy_id=suitability_payload.get("strategy_id"),
                        observed_at=observed_at,
                        evaluated_at=evaluated_at,
                        max_age_seconds=suitability_payload.get("max_age_seconds"),
                        gross_edge_bps=suitability_payload.get("gross_edge_bps"),
                        fee_bps=suitability_payload.get("fee_bps"),
                        slippage_bps=suitability_payload.get("slippage_bps"),
                        other_cost_bps=suitability_payload.get("other_cost_bps"),
                        risk_required=suitability_payload.get("risk_required"),
                        risk_available=suitability_payload.get("risk_available"),
                        required_metadata=tuple(suitability_payload.get("required_metadata", [])),
                        available_metadata=tuple(suitability_payload.get("available_metadata", [])),
                        event_context_required=suitability_payload.get("event_context_required"),
                        # Recompute freshness inside the transaction; a caller's
                        # availability boolean alone is not sufficient evidence.
                        event_context_available=event_context_fresh,
                        minimum_net_edge_bps=suitability_payload.get("minimum_net_edge_bps"),
                        kill_switch_active=suitability_payload.get("kill_switch_active"),
                        current_drawdown_percent=suitability_payload.get("current_drawdown_percent"),
                        max_drawdown_percent=suitability_payload.get("max_drawdown_percent"),
                        confidence_score=suitability_payload.get("confidence_score"),
                        minimum_confidence=suitability_payload.get("minimum_confidence"),
                    ))
                except (ValueError, TypeError, OverflowError, AttributeError) as exc:
                    raise LedgerError(f"Invalid suitability evidence: {exc}") from None
                suitability_decision = {
                    "recommendation": decision.recommendation,
                    "reasons": list(decision.reasons),
                    "gross_edge_bps": decision.gross_edge_bps,
                    "estimated_cost_bps": decision.estimated_cost_bps,
                    "net_edge_bps": decision.net_edge_bps,
                    "evidence_age_seconds": decision.evidence_age_seconds,
                    "risk_required": decision.risk_required,
                    "risk_available": decision.risk_available,
                    "event_context_evidence": {
                        "required": bool(suitability_payload.get("event_context_required")),
                        "caller_available": bool(suitability_payload.get("event_context_available")),
                        "observed_at": raw_event_observed,
                        "age_seconds": event_age,
                        "max_age_seconds": event_max_age,
                        "fresh": event_context_fresh,
                        "source_authenticated": False,
                    },
                    "semantics": "caller-supplied research evidence; not authenticated market data or order advice",
                }
                if decision.recommendation != "TRADE_CANDIDATE":
                    raise LedgerError("Suitability gate rejected paper BUY: " + ", ".join(decision.reasons))

            control = con.execute(
                "SELECT enabled, reason, risk_reducing_sells FROM paper_trading_control WHERE control_id=1"
            ).fetchone()
            if control is None or not bool(control["enabled"]):
                may_reduce_risk = side == "SELL" and control is not None and bool(control["risk_reducing_sells"])
                if not may_reduce_risk:
                    pause_reason = (control["reason"] if control is not None else None) or "Resume order entry to place new orders."
                    raise PaperTradingPausedError(f"Paper trading is paused. {pause_reason}")
            if self.max_order_notional is not None and gross > self.max_order_notional:
                raise LedgerError(
                    f"Order gross notional {gross:,.2f} INR exceeds configured per-order limit "
                    f"{self.max_order_notional:,.2f} INR. Change FINAI_PAPER_MAX_ORDER_NOTIONAL to adjust; set it to 0 to disable."
                )
            account = con.execute("SELECT cash_balance FROM paper_account WHERE account_id=1").fetchone()
            if account is None:
                raise LedgerError("Paper account is not initialized.")
            cash = _money(Decimal(account["cash_balance"]))
            position = con.execute("SELECT quantity, average_cost FROM paper_positions WHERE symbol=?", (symbol,)).fetchone()
            held_qty = _qty(Decimal(position["quantity"])) if position else Decimal("0")
            avg_cost = Decimal(position["average_cost"]) if position else Decimal("0")
            stored_metadata = con.execute(
                "SELECT sector, issuer FROM paper_instrument_metadata WHERE symbol=?", (symbol,)
            ).fetchone()
            stored_sector = stored_metadata["sector"] if stored_metadata is not None else None
            stored_issuer = stored_metadata["issuer"] if stored_metadata is not None else None
            if incoming_sector is not None and stored_sector is not None and incoming_sector != stored_sector:
                raise LedgerError("The symbol already has a different sector classification; use the metadata endpoint when the position is flat.")
            if incoming_issuer is not None and stored_issuer is not None and incoming_issuer != stored_issuer:
                raise LedgerError("The symbol already has a different issuer classification; use the metadata endpoint when the position is flat.")
            effective_sector = incoming_sector or stored_sector
            effective_issuer = incoming_issuer or stored_issuer

            if side == "BUY" and self.max_position_notional is not None:
                projected_position_value = _money((held_qty + qty) * unit_price)
                if projected_position_value > self.max_position_notional:
                    raise LedgerError(
                        f"Projected {symbol} position value {projected_position_value:,.2f} INR exceeds "
                        f"configured per-symbol limit {self.max_position_notional:,.2f} INR. "
                        f"Change FINAI_PAPER_MAX_POSITION_NOTIONAL to adjust; set it to 0 to disable."
                    )

            if side == "BUY":
                self._enforce_concentration_limits(
                    con, symbol=symbol, quantity=qty, price=unit_price,
                    gross=gross, fees=fees, cash=cash, held_quantity=held_qty,
                    sector=effective_sector, issuer=effective_issuer,
                )
                if effective_sector is not None or effective_issuer is not None:
                    con.execute(
                        """INSERT INTO paper_instrument_metadata(symbol, sector, issuer, classification_source, updated_at)
                           VALUES(?, ?, ?, 'USER_SUPPLIED', ?)
                           ON CONFLICT(symbol) DO UPDATE SET
                             sector=COALESCE(excluded.sector, paper_instrument_metadata.sector),
                             issuer=COALESCE(excluded.issuer, paper_instrument_metadata.issuer),
                             classification_source='USER_SUPPLIED', updated_at=excluded.updated_at""",
                        (symbol, effective_sector, effective_issuer, now),
                    )
                total_debit = _money(gross + fees)
                if total_debit > cash:
                    raise LedgerError(f"Insufficient simulated cash. Required {_money(total_debit)}, available {_money(cash)}.")
                new_qty = _qty(held_qty + qty)
                total_cost = _money(held_qty * avg_cost + gross + fees)
                new_avg_cost = (total_cost / new_qty).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
                cash = _money(cash - total_debit)
            else:
                if qty > held_qty:
                    raise LedgerError(f"Insufficient simulated holdings. Available quantity: {held_qty}.")
                net_credit = _money(gross - fees)
                realized_pl = _money(net_credit - (qty * avg_cost))
                new_qty = _qty(held_qty - qty)
                new_avg_cost = avg_cost if new_qty > 0 else Decimal("0")
                cash = _money(cash + net_credit)

            # A fully closed position must not carry its old protective stop into
            # a later re-entry. The stop belongs to the position lifecycle, not
            # permanently to the ticker; retaining it could silently understate
            # risk after a new fill at a different cost basis.
            if new_qty == 0:
                con.execute("DELETE FROM paper_position_stops WHERE symbol=?", (symbol,))
                con.execute("DELETE FROM paper_position_contracts WHERE symbol=?", (symbol,))

            con.execute("UPDATE paper_account SET cash_balance=? WHERE account_id=1", (str(cash),))
            con.execute(
                """INSERT INTO paper_positions(symbol, quantity, average_cost, last_simulated_price)
                   VALUES(?,?,?,?)
                   ON CONFLICT(symbol) DO UPDATE SET quantity=excluded.quantity,
                     average_cost=excluded.average_cost, last_simulated_price=excluded.last_simulated_price""",
                (symbol, str(new_qty), str(new_avg_cost), str(unit_price)),
            )
            if side == "BUY" and stop_price is not None:
                proposed_stop = _money(_decimal(stop_price, "Stop price"))
                if proposed_stop <= 0 or proposed_stop >= new_avg_cost:
                    raise LedgerError("Long-position stop must be positive and below the post-fill average cost.")
                con.execute(
                    """INSERT INTO paper_position_stops(symbol, stop_price, updated_at) VALUES (?, ?, ?)
                       ON CONFLICT(symbol) DO UPDATE SET stop_price=excluded.stop_price, updated_at=excluded.updated_at""",
                    (symbol, str(proposed_stop), now),
                )
            budget_row = con.execute(
                "SELECT max_open_stop_risk FROM paper_stop_risk_budget WHERE budget_id=1"
            ).fetchone()
            budget = Decimal(budget_row["max_open_stop_risk"]) if budget_row is not None else Decimal("0")
            if side == "BUY" and budget > 0:
                from paper_trading.stop_risk import summarize_open_stop_risk
                risk_rows = con.execute(
                    """SELECT p.symbol,p.quantity,p.average_cost,s.stop_price,
                              COALESCE(c.multiplier,'1') AS multiplier
                       FROM paper_positions p
                       LEFT JOIN paper_position_stops s ON s.symbol=p.symbol
                       LEFT JOIN paper_position_contracts c ON c.symbol=p.symbol
                       WHERE CAST(p.quantity AS REAL)>0 ORDER BY p.symbol"""
                ).fetchall()
                try:
                    risk_summary = summarize_open_stop_risk([dict(row) for row in risk_rows])
                except ValueError as exc:
                    raise LedgerError(f"Cannot place BUY because persisted stop-risk metadata is invalid: {exc}") from None
                if not risk_summary["complete"] or risk_summary["total_stop_risk"] is None:
                    raise LedgerError("Cannot place BUY: existing or proposed open-position stop risk is unknown. Protect every open position first.")
                projected_risk = Decimal(risk_summary["total_stop_risk"])
                if projected_risk > budget:
                    raise LedgerError(
                        f"Projected open stop-risk {projected_risk:.2f} INR exceeds configured budget {budget:.2f} INR."
                    )
            cursor = con.execute(
                """INSERT INTO paper_orders(created_at,symbol,side,quantity,price,gross_value,fees,realized_pl,
                   client_order_id,request_hash,fee_rate,cash_balance_after)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (now, symbol, side, str(qty), str(unit_price), str(gross), str(fees), str(realized_pl),
                 client_order_id, request_hash, stored_fee_rate, str(cash) if client_order_id is not None else None),
            )
            order_id = cursor.lastrowid
            self._update_drawdown_state(con, now, mark_source="SIMULATED_LEDGER_PRICES", update_mark_timestamp=True)
            con.commit()
            return {
                "order_id": order_id,
                "created_at": now,
                "symbol": symbol,
                "side": side,
                "quantity": str(qty),
                "price": str(unit_price),
                "gross_value": str(gross),
                "fees": str(fees),
                "realized_pl": str(realized_pl),
                "cash_balance": str(cash),
                "client_order_id": client_order_id,
                "sector": effective_sector,
                "issuer": effective_issuer,
                "status": "FILLED_SIMULATED",
                "idempotency_replayed": False,
                "suitability_decision": suitability_decision,
            }
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def set_position_stop(self, symbol: str, stop_price: Any | None) -> dict[str, Any]:
        """Persist a protective stop without allowing it to bypass an active risk budget.

        Stop changes are simulation metadata only; this method never submits broker orders.
        """
        symbol = self._normalize_symbol(symbol, "Position symbol")
        now = datetime.now(timezone.utc).isoformat()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            position = con.execute(
                "SELECT quantity, average_cost FROM paper_positions WHERE symbol=?",
                (symbol,),
            ).fetchone()
            if position is None or Decimal(position["quantity"]) <= 0:
                raise LedgerError("A protective stop can only be set for an open position.")
            budget_row = con.execute(
                "SELECT max_open_stop_risk FROM paper_stop_risk_budget WHERE budget_id=1"
            ).fetchone()
            budget = Decimal(budget_row["max_open_stop_risk"]) if budget_row is not None else Decimal("0")
            previous_stop_row = con.execute(
                "SELECT stop_price FROM paper_position_stops WHERE symbol=?", (symbol,)
            ).fetchone()
            previous_stop = Decimal(previous_stop_row["stop_price"]) if previous_stop_row is not None else None
            if stop_price is None:
                if budget > 0:
                    raise LedgerError("Cannot clear a protective stop while the stop-risk budget is enabled; disable the budget explicitly first.")
                con.execute("DELETE FROM paper_position_stops WHERE symbol=?", (symbol,))
                result = {"symbol": symbol, "stop_price": None, "status": "UNPROTECTED"}
            else:
                stop = _money(_decimal(stop_price, "Stop price"))
                average_cost = Decimal(position["average_cost"])
                if stop <= 0 or stop >= average_cost:
                    raise LedgerError("Long-position stop must be positive and below average cost.")
                con.execute(
                    """INSERT INTO paper_position_stops(symbol, stop_price, updated_at)
                       VALUES (?, ?, ?)
                       ON CONFLICT(symbol) DO UPDATE SET
                         stop_price=excluded.stop_price, updated_at=excluded.updated_at""",
                    (symbol, str(stop), now),
                )
                if budget > 0:
                    from paper_trading.stop_risk import summarize_open_stop_risk
                    risk_rows = con.execute(
                        """SELECT p.symbol,p.quantity,p.average_cost,s.stop_price,
                                  COALESCE(c.multiplier,'1') AS multiplier
                           FROM paper_positions p
                           LEFT JOIN paper_position_stops s ON s.symbol=p.symbol
                           LEFT JOIN paper_position_contracts c ON c.symbol=p.symbol
                           WHERE CAST(p.quantity AS REAL)>0 ORDER BY p.symbol"""
                    ).fetchall()
                    try:
                        summary = summarize_open_stop_risk([dict(row) for row in risk_rows])
                    except ValueError as exc:
                        raise LedgerError(f"Cannot update protective stop because persisted stop-risk metadata is invalid: {exc}") from None
                    if not summary["complete"] or summary["total_stop_risk"] is None:
                        # Allow the first stop to be attached to an unprotected
                        # position so an account with several legacy positions
                        # can be brought under protection incrementally. Once a
                        # position already has a stop, an incomplete portfolio
                        # may only tighten it (raise a long stop), never widen it.
                        if previous_stop is not None and stop < previous_stop:
                            raise LedgerError("Cannot widen a protective stop while another open position has unknown stop risk.")
                    else:
                        projected = Decimal(summary["total_stop_risk"])
                        if projected > budget:
                            if previous_stop is not None and stop >= previous_stop:
                                # Tightening a stop reduces risk even when other
                                # positions already leave the account over budget.
                                pass
                            else:
                                raise LedgerError(
                                    f"Updated open stop-risk {projected:.2f} INR exceeds configured budget {budget:.2f} INR."
                                )
                result = {"symbol": symbol, "stop_price": str(stop), "status": "PROTECTED"}
            con.commit()
            return result
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def set_position_multiplier(self, symbol: str, multiplier: Any) -> dict[str, Any]:
        """Persist a user-supplied contract multiplier for an open paper position.

        The multiplier is metadata for modeled stop-risk only; it is not an
        exchange-verified contract specification or a broker quantity rule.
        """
        normalized = self._normalize_symbol(symbol, "Position symbol")
        value = _decimal(multiplier, "Contract multiplier")
        if value <= 0 or value > Decimal("1000000"):
            raise LedgerError("Contract multiplier must be greater than zero and at most 1000000.")
        now = datetime.now(timezone.utc).isoformat()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            position = con.execute(
                "SELECT quantity FROM paper_positions WHERE symbol=?", (normalized,)
            ).fetchone()
            if position is None or Decimal(position["quantity"]) <= 0:
                raise LedgerError("A contract multiplier can only be set for an open position.")
            previous_row = con.execute(
                "SELECT multiplier FROM paper_position_contracts WHERE symbol=?", (normalized,)
            ).fetchone()
            previous_value = Decimal(previous_row["multiplier"]) if previous_row is not None else Decimal("1")
            con.execute(
                """INSERT INTO paper_position_contracts(symbol, multiplier, updated_at)
                   VALUES (?, ?, ?)
                   ON CONFLICT(symbol) DO UPDATE SET
                     multiplier=excluded.multiplier, updated_at=excluded.updated_at""",
                (normalized, format(value.normalize(), "f"), now),
            )
            budget_row = con.execute(
                "SELECT max_open_stop_risk FROM paper_stop_risk_budget WHERE budget_id=1"
            ).fetchone()
            budget = Decimal(budget_row["max_open_stop_risk"]) if budget_row is not None else Decimal("0")
            if budget > 0:
                # A user-editable multiplier directly scales modeled risk. Allowing
                # it to be lowered while a budget is active would let an operator
                # make an over-budget position appear compliant without reducing
                # exposure. Require an explicit budget disable before corrections
                # that reduce the multiplier; increases remain subject to the
                # complete-snapshot and projected-budget checks below.
                if value < previous_value:
                    raise LedgerError(
                        "Cannot reduce a contract multiplier while the stop-risk budget is enabled; disable the budget explicitly first."
                    )
                from paper_trading.stop_risk import summarize_open_stop_risk
                risk_rows = con.execute(
                    """SELECT p.symbol,p.quantity,p.average_cost,s.stop_price,
                              COALESCE(c.multiplier,'1') AS multiplier
                       FROM paper_positions p
                       LEFT JOIN paper_position_stops s ON s.symbol=p.symbol
                       LEFT JOIN paper_position_contracts c ON c.symbol=p.symbol
                       WHERE CAST(p.quantity AS REAL)>0 ORDER BY p.symbol"""
                ).fetchall()
                try:
                    summary = summarize_open_stop_risk([dict(row) for row in risk_rows])
                except ValueError as exc:
                    raise LedgerError(f"Cannot update contract multiplier because persisted stop-risk metadata is invalid: {exc}") from None
                if not summary["complete"] or summary["total_stop_risk"] is None:
                    if value > previous_value:
                        raise LedgerError("Cannot increase a contract multiplier while another open position has unknown stop risk.")
                else:
                    projected = Decimal(summary["total_stop_risk"])
                    if projected > budget:
                        raise LedgerError(
                            f"Updated open stop-risk {projected:.2f} INR exceeds configured budget {budget:.2f} INR."
                        )
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return {"symbol": normalized, "multiplier": format(value.normalize(), "f"), "status": "UPDATED"}

    def open_position_stop_risk(self) -> dict[str, Any]:
        """Read persisted open positions and stops in one SQLite snapshot."""
        from paper_trading.stop_risk import summarize_open_stop_risk

        con = self._connect()
        try:
            con.execute("BEGIN")
            rows = con.execute(
                """SELECT p.symbol, p.quantity, p.average_cost, s.stop_price,
                          COALESCE(c.multiplier, '1') AS multiplier
                   FROM paper_positions p
                   LEFT JOIN paper_position_stops s ON s.symbol=p.symbol
                   LEFT JOIN paper_position_contracts c ON c.symbol=p.symbol
                   WHERE CAST(p.quantity AS REAL)>0
                   ORDER BY p.symbol"""
            ).fetchall()
            snapshot = [
                {
                    "symbol": row["symbol"],
                    "quantity": row["quantity"],
                    "average_cost": row["average_cost"],
                    "stop_price": row["stop_price"],
                    "multiplier": row["multiplier"],
                }
                for row in rows
            ]
            return summarize_open_stop_risk(snapshot)
        finally:
            # sqlite3.Connection's context manager commits/rolls back but does
            # not close the connection. Close explicitly after the read snapshot.
            con.close()

    @staticmethod
    def _portfolio_snapshot(cash: Decimal, rows: list[sqlite3.Row]) -> dict[str, Any]:
        cash = _money(cash)
        positions = []
        total_market_value = Decimal("0")
        total_cost_basis = Decimal("0")
        for row in rows:
            qty = Decimal(row["quantity"])
            average_cost = Decimal(row["average_cost"])
            last_price = Decimal(row["last_simulated_price"])
            market_value = _money(qty * last_price)
            cost_basis = _money(qty * average_cost)
            unrealized = _money(market_value - cost_basis)
            total_market_value += market_value
            total_cost_basis += cost_basis
            position = {
                "symbol": row["symbol"],
                "quantity": str(qty),
                "average_cost": str(average_cost),
                "last_simulated_price": str(last_price),
                "market_value": str(market_value),
                "cost_basis": str(cost_basis),
                "unrealized_pl": str(unrealized),
            }
            if "sector" in row.keys() and row["sector"] is not None:
                position["sector"] = row["sector"]
            if "issuer" in row.keys() and row["issuer"] is not None:
                position["issuer"] = row["issuer"]
            positions.append(position)
        total_market_value = _money(total_market_value)
        total_cost_basis = _money(total_cost_basis)
        return {
            "mode": "PAPER_TRADING",
            "cash_balance": str(cash),
            "total_market_value": str(total_market_value),
            "equity": str(_money(cash + total_market_value)),
            "total_cost_basis": str(total_cost_basis),
            "total_unrealized_pl": str(_money(total_market_value - total_cost_basis)),
            "positions": positions,
            "price_source": "last_simulated_fill_only",
            "disclaimer": "Prices are simulated order inputs, not live quotes. This ledger is not connected to a broker.",
        }

    def portfolio(self) -> dict[str, Any]:
        with self._connect() as con:
            account = con.execute("SELECT cash_balance FROM paper_account WHERE account_id=1").fetchone()
            if account is None:
                raise LedgerError("Paper account is not initialized.")
            cash = _money(Decimal(account["cash_balance"]))
            rows = con.execute(
                """SELECT p.symbol,p.quantity,p.average_cost,p.last_simulated_price,m.sector,m.issuer
                   FROM paper_positions p LEFT JOIN paper_instrument_metadata m ON m.symbol=p.symbol
                   WHERE CAST(p.quantity AS REAL)>0 ORDER BY p.symbol"""
            ).fetchall()
            guard = con.execute("SELECT last_mark_source FROM paper_drawdown_guard WHERE guard_id=1").fetchone()
        snapshot = self._portfolio_snapshot(cash, rows)
        source = guard["last_mark_source"] if guard is not None else "INITIAL"
        snapshot["price_source"] = (
            "user_supplied_marks" if source == "USER_SUPPLIED_PRICES"
            else "simulated_prices" if source in {"SIMULATED_LEDGER_PRICES", "RESTORED_SIMULATED_PRICES"}
            else "last_simulated_fill_only"
        )
        snapshot["disclaimer"] = (
            "Values use simulated fills and/or user-supplied marks, never live quotes. "
            "This local ledger is not connected to a broker."
        )
        return snapshot

    def orders(self, limit: int = 50) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 200))
        with self._connect() as con:
            rows = con.execute("SELECT order_id,created_at,symbol,side,quantity,price,gross_value,fees,realized_pl,client_order_id FROM paper_orders ORDER BY order_id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in rows]

    def statistics(self) -> dict[str, Any]:
        """Return all-history performance statistics for the local simulation.

        Metrics are derived from the persisted order ledger and a consistent
        account/position snapshot. SELL orders are used as the closed-trade
        denominator for win rate; realized P/L already includes sell fees and
        buy fees are incorporated into average-cost basis.
        """
        con = self._connect()
        try:
            con.execute("BEGIN")
            account = con.execute("SELECT cash_balance, starting_cash FROM paper_account WHERE account_id=1").fetchone()
            if account is None:
                raise LedgerError("Paper account is not initialized.")
            cash = _money(Decimal(account["cash_balance"]))
            starting_cash = _money(Decimal(account["starting_cash"]))
            position_rows = con.execute(
                """SELECT p.symbol,p.quantity,p.average_cost,p.last_simulated_price,m.sector,m.issuer
                   FROM paper_positions p LEFT JOIN paper_instrument_metadata m ON m.symbol=p.symbol
                   WHERE CAST(p.quantity AS REAL)>0 ORDER BY p.symbol"""
            ).fetchall()
            order_rows = con.execute(
                "SELECT order_id,created_at,symbol,side,quantity,price,gross_value,fees,realized_pl "
                "FROM paper_orders ORDER BY order_id ASC"
            ).fetchall()
            portfolio = self._portfolio_snapshot(cash, position_rows)
            orders = [dict(row) for row in order_rows]
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

        total_fees = Decimal("0")
        gross_buy = Decimal("0")
        gross_sell = Decimal("0")
        realized_total = Decimal("0")
        gross_profit = Decimal("0")
        gross_loss = Decimal("0")
        buy_count = sell_count = wins = losses = breakeven = 0
        symbols: dict[str, dict[str, Any]] = {}

        for order in orders:
            symbol = order["symbol"]
            side = order["side"]
            quantity = Decimal(order["quantity"])
            gross = Decimal(order["gross_value"])
            fees = Decimal(order["fees"])
            realized = Decimal(order["realized_pl"])
            total_fees += fees
            entry = symbols.setdefault(symbol, {
                "order_count": 0, "buy_count": 0, "sell_count": 0,
                "quantity_bought": Decimal("0"), "quantity_sold": Decimal("0"),
                "gross_buy_value": Decimal("0"), "gross_sell_value": Decimal("0"),
                "fees": Decimal("0"), "realized_pl": Decimal("0"),
            })
            entry["order_count"] += 1
            entry["fees"] += fees
            if side == "BUY":
                buy_count += 1
                gross_buy += gross
                entry["buy_count"] += 1
                entry["quantity_bought"] += quantity
                entry["gross_buy_value"] += gross
            else:
                sell_count += 1
                gross_sell += gross
                realized_total += realized
                entry["sell_count"] += 1
                entry["quantity_sold"] += quantity
                entry["gross_sell_value"] += gross
                entry["realized_pl"] += realized
                if realized > 0:
                    wins += 1
                    gross_profit += realized
                elif realized < 0:
                    losses += 1
                    gross_loss += realized
                else:
                    breakeven += 1

        closed_count = sell_count
        win_rate = (Decimal(wins) / Decimal(closed_count) * Decimal("100")) if closed_count else Decimal("0")
        equity = Decimal(portfolio["equity"])
        total_return = _money(equity - starting_cash)
        return_percent = (total_return / starting_cash * Decimal("100")) if starting_cash else Decimal("0")
        profit_factor = (_money(gross_profit / abs(gross_loss))) if gross_loss < 0 else None
        open_quantities = {p["symbol"]: Decimal(p["quantity"]) for p in portfolio["positions"]}

        per_symbol = []
        for symbol, entry in sorted(symbols.items()):
            buy_value = _money(entry["gross_buy_value"])
            sell_value = _money(entry["gross_sell_value"])
            per_symbol.append({
                "symbol": symbol,
                "order_count": entry["order_count"],
                "buy_count": entry["buy_count"],
                "sell_count": entry["sell_count"],
                "quantity_bought": str(_qty(entry["quantity_bought"])),
                "quantity_sold": str(_qty(entry["quantity_sold"])),
                "open_quantity": str(open_quantities.get(symbol, Decimal("0"))),
                "gross_buy_value": str(buy_value),
                "gross_sell_value": str(sell_value),
                "gross_turnover": str(_money(buy_value + sell_value)),
                "fees": str(_money(entry["fees"])),
                "realized_pl": str(_money(entry["realized_pl"])),
            })

        return {
            "mode": "PAPER_TRADING",
            "starting_cash": str(_money(starting_cash)),
            "cash_balance": portfolio["cash_balance"],
            "equity": portfolio["equity"],
            "total_unrealized_pl": portfolio["total_unrealized_pl"],
            "total_return": str(total_return),
            "total_return_percent": str(_money(return_percent)),
            "order_count": len(orders),
            "buy_count": buy_count,
            "sell_count": sell_count,
            "winning_sells": wins,
            "losing_sells": losses,
            "breakeven_sells": breakeven,
            "win_rate_percent": str(_money(win_rate)),
            "gross_buy_value": str(_money(gross_buy)),
            "gross_sell_value": str(_money(gross_sell)),
            "gross_turnover": str(_money(gross_buy + gross_sell)),
            "total_fees": str(_money(total_fees)),
            "total_realized_pl": str(_money(realized_total)),
            "gross_profit": str(_money(gross_profit)),
            "gross_loss": str(_money(gross_loss)),
            "profit_factor": str(profit_factor) if profit_factor is not None else None,
            "per_symbol": per_symbol,
        }

    def export_snapshot(self) -> dict[str, Any]:
        """Export a consistent, versioned JSON backup of the local simulation.

        The account and complete order history are read inside one SQLite
        transaction so a concurrent order cannot produce a mismatched snapshot.
        No credentials or database filesystem path are included.
        """
        con = self._connect()
        try:
            con.execute("BEGIN")
            account = con.execute("SELECT cash_balance, starting_cash FROM paper_account WHERE account_id=1").fetchone()
            if account is None:
                raise LedgerError("Paper account is not initialized.")
            cash = _money(Decimal(account["cash_balance"]))
            starting_cash = _money(Decimal(account["starting_cash"]))
            position_rows = con.execute(
                """SELECT p.symbol,p.quantity,p.average_cost,p.last_simulated_price,m.sector,m.issuer
                   FROM paper_positions p LEFT JOIN paper_instrument_metadata m ON m.symbol=p.symbol
                   WHERE CAST(p.quantity AS REAL)>0 ORDER BY p.symbol"""
            ).fetchall()
            order_rows = con.execute(
                "SELECT order_id, created_at, symbol, side, quantity, price, gross_value, fees, realized_pl, "
                "client_order_id, request_hash, fee_rate, cash_balance_after "
                "FROM paper_orders ORDER BY order_id ASC"
            ).fetchall()
            metadata_rows = con.execute(
                "SELECT symbol, sector, issuer FROM paper_instrument_metadata ORDER BY symbol"
            ).fetchall()
            concentration_row = con.execute(
                "SELECT max_sector_exposure_percent, max_issuer_exposure_percent FROM paper_concentration_limits WHERE limit_id=1"
            ).fetchone()
            account_snapshot = self._portfolio_snapshot(cash, position_rows)
            metadata_by_symbol = {row["symbol"]: row for row in metadata_rows}
            for position in account_snapshot["positions"]:
                metadata = metadata_by_symbol.get(position["symbol"])
                position["sector"] = metadata["sector"] if metadata is not None else None
                position["issuer"] = metadata["issuer"] if metadata is not None else None
            order_history = [dict(row) for row in order_rows]
            instrument_metadata = [dict(row) for row in metadata_rows]
            concentration_limits = {
                "max_sector_exposure_percent": concentration_row["max_sector_exposure_percent"],
                "max_issuer_exposure_percent": concentration_row["max_issuer_exposure_percent"],
            }
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return {
            "format": "finai.paper-trading-backup",
            "schema_version": 3,
            "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "account": {**account_snapshot, "starting_cash": str(starting_cash)},
            "order_history": order_history,
            "order_count": len(order_history),
            "instrument_metadata": instrument_metadata,
            "concentration_limits": concentration_limits,
            "notes": [
                "Paper-trading simulation only; no real funds or broker activity.",
                "Prices are simulated order inputs, not live market quotes.",
                "Restore/import is supported with explicit confirmation.",
            ],
        }

    def restore_snapshot(self, snapshot: Any) -> dict[str, Any]:
        """Atomically replace the local simulation after validating a backup."""
        validated = validate_backup(snapshot)
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            con.execute("DELETE FROM paper_orders")
            con.execute("DELETE FROM paper_positions")
            con.execute("DELETE FROM paper_instrument_metadata")
            con.execute("UPDATE paper_account SET cash_balance=?, starting_cash=? WHERE account_id=1",
                        (str(validated["cash_balance"]), str(validated["starting_cash"])))
            for position in validated["positions"]:
                con.execute(
                    "INSERT INTO paper_positions(symbol, quantity, average_cost, last_simulated_price) VALUES(?,?,?,?)",
                    (position["symbol"], position["quantity"], position["average_cost"], position["last_simulated_price"]),
                )
            if validated["schema_version"] == 3:
                now = datetime.now(timezone.utc).isoformat()
                for metadata in validated["instrument_metadata"]:
                    con.execute(
                        """INSERT INTO paper_instrument_metadata(symbol, sector, issuer, classification_source, updated_at)
                           VALUES(?, ?, ?, 'RESTORED_BACKUP', ?)""",
                        (metadata["symbol"], metadata["sector"], metadata["issuer"], now),
                    )
                limits = validated["concentration_limits"]
                con.execute(
                    """UPDATE paper_concentration_limits
                       SET max_sector_exposure_percent=?, max_issuer_exposure_percent=?, updated_at=?
                       WHERE limit_id=1""",
                    (limits["max_sector_exposure_percent"], limits["max_issuer_exposure_percent"], now),
                )
            con.execute("DELETE FROM sqlite_sequence WHERE name='paper_orders'")
            for order in validated["orders"]:
                con.execute(
                    "INSERT INTO paper_orders(order_id,created_at,symbol,side,quantity,price,gross_value,fees,realized_pl,client_order_id,request_hash,fee_rate,cash_balance_after) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (order["order_id"], order["created_at"], order["symbol"], order["side"], order["quantity"],
                     order["price"], order["gross_value"], order["fees"], order["realized_pl"],
                     order.get("client_order_id"), order.get("request_hash"), order.get("fee_rate"), order.get("cash_balance_after")),
                )
            self._update_drawdown_state(
                con, datetime.now(timezone.utc).isoformat(),
                mark_source="RESTORED_SIMULATED_PRICES", update_mark_timestamp=True,
            )
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        self.starting_cash = validated["starting_cash"]
        return {"status": "RESTORED", "order_count": len(validated["orders"]),
                "starting_cash": str(validated["starting_cash"]), "cash_balance": str(validated["cash_balance"]),
                "message": "Paper-trading backup restored. No real funds or broker activity were involved."}

    def reset(self) -> dict[str, Any]:
        with self._connect() as con:
            con.execute("BEGIN IMMEDIATE")
            con.execute("DELETE FROM paper_orders")
            con.execute("DELETE FROM paper_positions")
            con.execute("DELETE FROM paper_instrument_metadata")
            account = con.execute("SELECT starting_cash FROM paper_account WHERE account_id=1").fetchone()
            if account is None:
                raise LedgerError("Paper account is not initialized.")
            starting_cash = _money(Decimal(account["starting_cash"]))
            con.execute("UPDATE paper_account SET cash_balance=? WHERE account_id=1", (str(starting_cash),))
            now = datetime.now(timezone.utc).isoformat()
            con.execute(
                """UPDATE paper_drawdown_guard
                   SET high_water_equity=?, current_equity=?, drawdown_percent='0.00',
                       triggered_at=NULL, last_marked_at=?, last_mark_source='RESET'
                   WHERE guard_id=1""",
                (str(starting_cash), str(starting_cash), now),
            )
            control = con.execute(
                "SELECT risk_reducing_sells FROM paper_trading_control WHERE control_id=1"
            ).fetchone()
            reset_reason = (
                "Reset after drawdown guard; order entry remains paused until explicitly resumed."
                if control is not None and bool(control["risk_reducing_sells"])
                else None
            )
            con.execute(
                """UPDATE paper_trading_control
                   SET risk_reducing_sells=0,
                       reason=CASE WHEN risk_reducing_sells=1 THEN ? ELSE reason END,
                       updated_at=?
                   WHERE control_id=1""",
                (reset_reason, now),
            )
            con.commit()
        self.starting_cash = starting_cash
        return {"status": "RESET", "cash_balance": str(starting_cash), "message": "Paper-trading simulation reset. No real funds were involved."}
