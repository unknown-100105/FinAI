"""Persistent local paper-trading ledger. This module never connects to a broker."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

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
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _qty(value: Decimal) -> Decimal:
    return value.quantize(QUANTITY_STEP, rounding=ROUND_HALF_UP)


def _decimal(value: Any, label: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise LedgerError(f"{label} must be a valid number.") from None
    if not result.is_finite():
        raise LedgerError(f"{label} must be finite.")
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
            symbol = str(raw_symbol).strip().upper()
            if not symbol or len(symbol) > 16 or any(not (ch.isalnum() or ch in ".-_") for ch in symbol):
                raise LedgerError("Every mark must use a valid 1–16 character symbol.")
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

    def place_order(self, symbol: str, side: str, quantity: Any, price: Any, fee_rate: Any = Decimal("0.001"), *, client_order_id: str | None = None) -> dict[str, Any]:
        symbol = str(symbol).strip().upper()
        if not symbol or len(symbol) > 16 or any(not (ch.isalnum() or ch in ".-_") for ch in symbol):
            raise LedgerError("Symbol must be 1–16 letters, digits, dots, hyphens or underscores.")
        side = str(side).strip().upper()
        if side not in {"BUY", "SELL"}:
            raise LedgerError("Side must be BUY or SELL.")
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
        try:
            request_hash = order_request_fingerprint(symbol, side, qty, unit_price, rate) if client_order_id is not None else None
        except ValueError as exc:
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
                    }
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

            if side == "BUY" and self.max_position_notional is not None:
                projected_position_value = _money((held_qty + qty) * unit_price)
                if projected_position_value > self.max_position_notional:
                    raise LedgerError(
                        f"Projected {symbol} position value {projected_position_value:,.2f} INR exceeds "
                        f"configured per-symbol limit {self.max_position_notional:,.2f} INR. "
                        f"Change FINAI_PAPER_MAX_POSITION_NOTIONAL to adjust; set it to 0 to disable."
                    )

            if side == "BUY":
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

            con.execute("UPDATE paper_account SET cash_balance=? WHERE account_id=1", (str(cash),))
            con.execute(
                """INSERT INTO paper_positions(symbol, quantity, average_cost, last_simulated_price)
                   VALUES(?,?,?,?)
                   ON CONFLICT(symbol) DO UPDATE SET quantity=excluded.quantity,
                     average_cost=excluded.average_cost, last_simulated_price=excluded.last_simulated_price""",
                (symbol, str(new_qty), str(new_avg_cost), str(unit_price)),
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
                "status": "FILLED_SIMULATED",
                "idempotency_replayed": False,
            }
        except Exception:
            con.rollback()
            raise
        finally:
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
            positions.append({
                "symbol": row["symbol"],
                "quantity": str(qty),
                "average_cost": str(average_cost),
                "last_simulated_price": str(last_price),
                "market_value": str(market_value),
                "cost_basis": str(cost_basis),
                "unrealized_pl": str(unrealized),
            })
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
                "SELECT symbol,quantity,average_cost,last_simulated_price FROM paper_positions "
                "WHERE CAST(quantity AS REAL)>0 ORDER BY symbol"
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
                "SELECT symbol,quantity,average_cost,last_simulated_price FROM paper_positions "
                "WHERE CAST(quantity AS REAL)>0 ORDER BY symbol"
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
                "SELECT symbol,quantity,average_cost,last_simulated_price FROM paper_positions "
                "WHERE CAST(quantity AS REAL)>0 ORDER BY symbol"
            ).fetchall()
            order_rows = con.execute(
                "SELECT order_id, created_at, symbol, side, quantity, price, gross_value, fees, realized_pl, "
                "client_order_id, request_hash, fee_rate, cash_balance_after "
                "FROM paper_orders ORDER BY order_id ASC"
            ).fetchall()
            account_snapshot = self._portfolio_snapshot(cash, position_rows)
            order_history = [dict(row) for row in order_rows]
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return {
            "format": "finai.paper-trading-backup",
            "schema_version": 2,
            "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "account": {**account_snapshot, "starting_cash": str(starting_cash)},
            "order_history": order_history,
            "order_count": len(order_history),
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
            con.execute("UPDATE paper_account SET cash_balance=?, starting_cash=? WHERE account_id=1",
                        (str(validated["cash_balance"]), str(validated["starting_cash"])))
            for position in validated["positions"]:
                con.execute(
                    "INSERT INTO paper_positions(symbol, quantity, average_cost, last_simulated_price) VALUES(?,?,?,?)",
                    (position["symbol"], position["quantity"], position["average_cost"], position["last_simulated_price"]),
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
