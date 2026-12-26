"""Persistent, order-linked journal and performance attribution for paper trading.

Journal records snapshot the simulated fills they reference. They remain readable
when a paper account is reset or restored; they never represent broker executions.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Mapping, Sequence

STRATEGY_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9._-]{0,15}$")
MAX_LINKED_ORDERS = 20
MAX_TAGS = 8


class PaperJournalError(ValueError):
    """Invalid journal input or order linkage."""


class PaperJournalNotFoundError(PaperJournalError):
    """The requested journal entry does not exist."""


def _decimal(value: Any, label: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise PaperJournalError(f"{label} must be a valid decimal.") from None
    if not result.is_finite():
        raise PaperJournalError(f"{label} must be finite.")
    return result


def _text(value: Any, label: str, limit: int) -> str:
    if not isinstance(value, str):
        raise PaperJournalError(f"{label} must be text.")
    cleaned = value.strip()
    if len(cleaned) > limit or any(ord(ch) < 32 and ch not in "\n\t" for ch in cleaned):
        raise PaperJournalError(f"{label} must be at most {limit} printable characters.")
    return cleaned


def _strategy_id(value: Any) -> str:
    cleaned = _text(value, "Strategy id", 48).lower()
    if not STRATEGY_RE.fullmatch(cleaned):
        raise PaperJournalError("Strategy id must use lowercase letters, digits, hyphens or underscores.")
    return cleaned


def _tags(value: Any) -> list[str]:
    if not isinstance(value, list) or len(value) > MAX_TAGS:
        raise PaperJournalError(f"Tags must be a list of at most {MAX_TAGS} values.")
    output: list[str] = []
    seen: set[str] = set()
    for raw in value:
        tag = _text(raw, "Tag", 24)
        if not tag:
            continue
        normalized = tag.casefold()
        if normalized not in seen:
            output.append(tag)
            seen.add(normalized)
    return output


def _fingerprint(order: Mapping[str, Any]) -> str:
    canonical = {
        "order_id": int(order["order_id"]),
        "created_at": str(order["created_at"]),
        "symbol": str(order["symbol"]),
        "side": str(order["side"]),
        "quantity": str(order["quantity"]),
        "price": str(order["price"]),
        "gross_value": str(order["gross_value"]),
        "fees": str(order["fees"]),
        "realized_pl": str(order["realized_pl"]),
    }
    return hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


class PaperTradeJournal:
    """SQLite journal sharing the paper ledger database, with immutable fill snapshots."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=10)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        return con

    def _initialize(self) -> None:
        with self._connect() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS paper_journal_entries (
                    journal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    strategy_id TEXT NOT NULL,
                    setup TEXT NOT NULL DEFAULT '',
                    thesis TEXT NOT NULL DEFAULT '',
                    entry_reason TEXT NOT NULL DEFAULT '',
                    exit_reason TEXT NOT NULL DEFAULT '',
                    emotional_state TEXT NOT NULL DEFAULT '',
                    lesson TEXT NOT NULL DEFAULT '',
                    rating INTEGER,
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    CHECK (rating IS NULL OR (rating >= 1 AND rating <= 5))
                );
                CREATE TABLE IF NOT EXISTS paper_journal_orders (
                    link_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    journal_id INTEGER NOT NULL REFERENCES paper_journal_entries(journal_id) ON DELETE CASCADE,
                    order_fingerprint TEXT NOT NULL UNIQUE,
                    order_id INTEGER NOT NULL,
                    order_created_at TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
                    quantity TEXT NOT NULL,
                    price TEXT NOT NULL,
                    gross_value TEXT NOT NULL,
                    fees TEXT NOT NULL,
                    realized_pl TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS paper_journal_orders_entry_idx
                    ON paper_journal_orders(journal_id, order_id);
                CREATE INDEX IF NOT EXISTS paper_journal_entries_updated_idx
                    ON paper_journal_entries(updated_at DESC, journal_id DESC);
                """
            )

    @staticmethod
    def _normalize_order_ids(order_ids: Any) -> list[int]:
        if not isinstance(order_ids, list) or not 1 <= len(order_ids) <= MAX_LINKED_ORDERS:
            raise PaperJournalError(f"Select between 1 and {MAX_LINKED_ORDERS} paper orders.")
        if any(type(value) is not int or value <= 0 for value in order_ids):
            raise PaperJournalError("Every linked order id must be a positive integer.")
        if len(set(order_ids)) != len(order_ids):
            raise PaperJournalError("Linked order ids must be unique.")
        return order_ids

    @staticmethod
    def _fetch_orders(con: sqlite3.Connection, order_ids: Sequence[int]) -> list[dict[str, Any]]:
        placeholders = ",".join("?" for _ in order_ids)
        rows = con.execute(
            f"""SELECT order_id, created_at, symbol, side, quantity, price,
                       gross_value, fees, realized_pl
                FROM paper_orders WHERE order_id IN ({placeholders}) ORDER BY order_id""",
            tuple(order_ids),
        ).fetchall()
        if len(rows) != len(order_ids):
            found = {int(row["order_id"]) for row in rows}
            missing = sorted(set(order_ids) - found)
            raise PaperJournalError("Unknown paper order id(s): " + ", ".join(map(str, missing)))
        return [dict(row) for row in rows]

    @staticmethod
    def _validate_order_group(orders: Sequence[Mapping[str, Any]], symbol: str | None = None) -> str:
        if not orders:
            raise PaperJournalError("At least one paper order must be linked.")
        symbols = {str(order["symbol"]).upper() for order in orders}
        if len(symbols) != 1:
            raise PaperJournalError("A journal entry can only group orders for one symbol.")
        normalized_symbol = next(iter(symbols))
        if not SYMBOL_RE.fullmatch(normalized_symbol):
            raise PaperJournalError("Linked order symbol is invalid.")
        if symbol is not None and normalized_symbol != symbol:
            raise PaperJournalError("New linked orders must match the journal entry symbol.")
        if not any(order["side"] == "BUY" for order in orders):
            raise PaperJournalError("Link at least one BUY order to establish the simulated trade.")
        available = Decimal("0")
        for order in sorted(orders, key=lambda item: int(item["order_id"])):
            quantity = _decimal(order["quantity"], "Order quantity")
            if order["side"] == "BUY":
                available += quantity
            else:
                available -= quantity
                if available < 0:
                    raise PaperJournalError("Linked SELL fills must follow enough linked BUY quantity.")
        return normalized_symbol

    @staticmethod
    def _insert_links(con: sqlite3.Connection, journal_id: int, orders: Sequence[Mapping[str, Any]]) -> None:
        for order in orders:
            try:
                con.execute(
                    """INSERT INTO paper_journal_orders
                       (journal_id, order_fingerprint, order_id, order_created_at, symbol, side,
                        quantity, price, gross_value, fees, realized_pl)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        journal_id, _fingerprint(order), order["order_id"], order["created_at"],
                        order["symbol"], order["side"], order["quantity"], order["price"],
                        order["gross_value"], order["fees"], order["realized_pl"],
                    ),
                )
            except sqlite3.IntegrityError:
                raise PaperJournalError(
                    f"Paper order {order['order_id']} is already linked to another journal entry."
                ) from None

    @staticmethod
    def _entry_view(entry: Mapping[str, Any], orders: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        buys = [order for order in orders if order["side"] == "BUY"]
        sells = [order for order in orders if order["side"] == "SELL"]
        buy_qty = sum((_decimal(order["quantity"], "Buy quantity") for order in buys), Decimal("0"))
        sell_qty = sum((_decimal(order["quantity"], "Sell quantity") for order in sells), Decimal("0"))
        realized = sum((_decimal(order["realized_pl"], "Realized P/L") for order in sells), Decimal("0"))
        fees = sum((_decimal(order["fees"], "Fees") for order in orders), Decimal("0"))
        turnover = sum((_decimal(order["gross_value"], "Turnover") for order in orders), Decimal("0"))
        buy_value = sum(
            (_decimal(order["quantity"], "Buy quantity") * _decimal(order["price"], "Buy price") for order in buys),
            Decimal("0"),
        )
        sell_value = sum(
            (_decimal(order["quantity"], "Sell quantity") * _decimal(order["price"], "Sell price") for order in sells),
            Decimal("0"),
        )
        if sell_qty == 0:
            status = "OPEN"
        elif sell_qty < buy_qty:
            status = "PARTIALLY_CLOSED"
        elif sell_qty == buy_qty:
            status = "CLOSED"
        else:
            status = "REVIEW_REQUIRED"
        return {
            "journal_id": int(entry["journal_id"]),
            "symbol": entry["symbol"],
            "strategy_id": entry["strategy_id"],
            "setup": entry["setup"],
            "thesis": entry["thesis"],
            "entry_reason": entry["entry_reason"],
            "exit_reason": entry["exit_reason"],
            "emotional_state": entry["emotional_state"],
            "lesson": entry["lesson"],
            "rating": entry["rating"],
            "tags": json.loads(entry["tags_json"]),
            "created_at": entry["created_at"],
            "updated_at": entry["updated_at"],
            "status": status,
            "order_ids": [int(order["order_id"]) for order in orders],
            "orders": [dict(order) for order in orders],
            "buy_order_count": len(buys),
            "sell_order_count": len(sells),
            "buy_quantity": str(buy_qty),
            "sell_quantity": str(sell_qty),
            "open_quantity": str(max(Decimal("0"), buy_qty - sell_qty)),
            "average_entry_price": str(buy_value / buy_qty if buy_qty else Decimal("0")),
            "average_exit_price": str(sell_value / sell_qty if sell_qty else Decimal("0")),
            "total_realized_pl": str(realized),
            "total_fees": str(fees),
            "gross_turnover": str(turnover),
        }

    def create_entry(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        order_ids = self._normalize_order_ids(payload.get("order_ids"))
        clean = {
            "strategy_id": _strategy_id(payload.get("strategy_id", "manual")),
            "setup": _text(payload.get("setup", ""), "Setup", 80),
            "thesis": _text(payload.get("thesis", ""), "Thesis", 2000),
            "entry_reason": _text(payload.get("entry_reason", ""), "Entry reason", 1000),
            "exit_reason": _text(payload.get("exit_reason", ""), "Exit reason", 500),
            "emotional_state": _text(payload.get("emotional_state", ""), "Emotional state", 120),
            "lesson": _text(payload.get("lesson", ""), "Lesson", 2000),
            "rating": payload.get("rating"),
            "tags": _tags(payload.get("tags", [])),
        }
        if clean["rating"] is not None and (type(clean["rating"]) is not int or not 1 <= clean["rating"] <= 5):
            raise PaperJournalError("Rating must be an integer from 1 to 5.")
        now = datetime.now(timezone.utc).isoformat()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            orders = self._fetch_orders(con, order_ids)
            symbol = self._validate_order_group(orders)
            cursor = con.execute(
                """INSERT INTO paper_journal_entries
                   (symbol, strategy_id, setup, thesis, entry_reason, exit_reason, emotional_state,
                    lesson, rating, tags_json, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    symbol, clean["strategy_id"], clean["setup"], clean["thesis"], clean["entry_reason"],
                    clean["exit_reason"], clean["emotional_state"], clean["lesson"], clean["rating"],
                    json.dumps(clean["tags"], ensure_ascii=False), now, now,
                ),
            )
            journal_id = int(cursor.lastrowid)
            self._insert_links(con, journal_id, orders)
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return self.get_entry(journal_id)

    def update_entry(self, journal_id: int, payload: Mapping[str, Any]) -> dict[str, Any]:
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            entry = con.execute(
                "SELECT * FROM paper_journal_entries WHERE journal_id=?", (journal_id,)
            ).fetchone()
            if entry is None:
                raise PaperJournalNotFoundError(f"Journal entry {journal_id} was not found.")
            existing_orders = [
                dict(row) for row in con.execute(
                    """SELECT order_id, order_created_at AS created_at, symbol, side, quantity,
                              price, gross_value, fees, realized_pl
                       FROM paper_journal_orders WHERE journal_id=? ORDER BY order_id""",
                    (journal_id,),
                ).fetchall()
            ]
            new_orders: list[dict[str, Any]] = []
            if "order_ids" in payload and payload["order_ids"] is not None:
                order_ids = self._normalize_order_ids(payload["order_ids"])
                new_orders = self._fetch_orders(con, order_ids)
                self._validate_order_group(existing_orders + new_orders, symbol=entry["symbol"])
            updates: dict[str, Any] = {}
            if "strategy_id" in payload and payload["strategy_id"] is not None:
                updates["strategy_id"] = _strategy_id(payload["strategy_id"])
            for field, limit in (
                ("setup", 80), ("thesis", 2000), ("entry_reason", 1000),
                ("exit_reason", 500), ("emotional_state", 120), ("lesson", 2000),
            ):
                if field in payload and payload[field] is not None:
                    updates[field] = _text(payload[field], field.replace("_", " ").title(), limit)
            if "rating" in payload:
                rating = payload["rating"]
                if rating is not None and (type(rating) is not int or not 1 <= rating <= 5):
                    raise PaperJournalError("Rating must be an integer from 1 to 5.")
                updates["rating"] = rating
            if "tags" in payload and payload["tags"] is not None:
                updates["tags_json"] = json.dumps(_tags(payload["tags"]), ensure_ascii=False)
            if new_orders:
                self._insert_links(con, journal_id, new_orders)
            if updates:
                updates["updated_at"] = datetime.now(timezone.utc).isoformat()
                assignments = ", ".join(f"{key}=?" for key in updates)
                con.execute(
                    f"UPDATE paper_journal_entries SET {assignments} WHERE journal_id=?",
                    (*updates.values(), journal_id),
                )
            elif new_orders:
                con.execute(
                    "UPDATE paper_journal_entries SET updated_at=? WHERE journal_id=?",
                    (datetime.now(timezone.utc).isoformat(), journal_id),
                )
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
        return self.get_entry(journal_id)

    def get_entry(self, journal_id: int) -> dict[str, Any]:
        con = self._connect()
        try:
            entry = con.execute(
                "SELECT * FROM paper_journal_entries WHERE journal_id=?", (journal_id,)
            ).fetchone()
            if entry is None:
                raise PaperJournalNotFoundError(f"Journal entry {journal_id} was not found.")
            orders = con.execute(
                """SELECT order_id, order_created_at AS created_at, symbol, side, quantity,
                          price, gross_value, fees, realized_pl
                   FROM paper_journal_orders WHERE journal_id=? ORDER BY order_id""",
                (journal_id,),
            ).fetchall()
            return self._entry_view(dict(entry), [dict(row) for row in orders])
        finally:
            con.close()

    def _load_entries(self, limit: int | None = None) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            if limit is None:
                entries = con.execute(
                    "SELECT * FROM paper_journal_entries ORDER BY updated_at DESC, journal_id DESC"
                ).fetchall()
            else:
                entries = con.execute(
                    "SELECT * FROM paper_journal_entries ORDER BY updated_at DESC, journal_id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            output = []
            for entry in entries:
                orders = con.execute(
                    """SELECT order_id, order_created_at AS created_at, symbol, side, quantity,
                              price, gross_value, fees, realized_pl
                       FROM paper_journal_orders WHERE journal_id=? ORDER BY order_id""",
                    (entry["journal_id"],),
                ).fetchall()
                output.append(self._entry_view(dict(entry), [dict(row) for row in orders]))
        finally:
            con.close()
        return output

    def list_entries(self, limit: int = 100) -> dict[str, Any]:
        limit = max(1, min(int(limit), 200))
        return {
            "entries": self._load_entries(limit),
            "disclaimer": "Journal records are user-authored and linked to immutable local paper-fill snapshots. P/L uses the simulator's average-cost accounting, not broker statements or tax-lot accounting.",
        }

    @staticmethod
    def _group_metrics(entries: Sequence[Mapping[str, Any]], key: str) -> list[dict[str, Any]]:
        groups: dict[str, list[Mapping[str, Any]]] = {}
        for entry in entries:
            if int(entry["sell_order_count"]) <= 0:
                continue
            value = entry.get(key)
            labels = (value or ["Untagged"]) if key == "tags" else [value or "Unspecified"]
            for label in labels:
                groups.setdefault(str(label), []).append(entry)
        output = []
        for label, rows in sorted(groups.items(), key=lambda item: item[0].casefold()):
            pnls = [_decimal(row["total_realized_pl"], "Realized P/L") for row in rows]
            wins = sum(1 for pnl in pnls if pnl > 0)
            losses = sum(1 for pnl in pnls if pnl < 0)
            gross_profit = sum((pnl for pnl in pnls if pnl > 0), Decimal("0"))
            gross_loss = sum((pnl for pnl in pnls if pnl < 0), Decimal("0"))
            total_fees = sum((_decimal(row["total_fees"], "Fees") for row in rows), Decimal("0"))
            turnover = sum((_decimal(row["gross_turnover"], "Turnover") for row in rows), Decimal("0"))
            total_pnl = sum(pnls, Decimal("0"))
            count = len(rows)
            ordered_pnls = sorted(pnls)
            middle = count // 2
            median_pnl = (
                ordered_pnls[middle]
                if count % 2
                else (ordered_pnls[middle - 1] + ordered_pnls[middle]) / Decimal("2")
            )
            average_win = gross_profit / Decimal(wins) if wins else None
            average_loss = gross_loss / Decimal(losses) if losses else None
            output.append({
                "label": label,
                "trade_count": count,
                "winning_trades": wins,
                "losing_trades": losses,
                "breakeven_trades": count - wins - losses,
                "win_rate_percent": str((Decimal(wins) / Decimal(count) * Decimal("100")).quantize(Decimal("0.01"))),
                "total_realized_pl": str(total_pnl.quantize(Decimal("0.01"))),
                "average_realized_pl": str((total_pnl / Decimal(count)).quantize(Decimal("0.01"))),
                "expectancy_per_closed_trade": str((total_pnl / Decimal(count)).quantize(Decimal("0.01"))),
                "median_realized_pl": str(median_pnl.quantize(Decimal("0.01"))),
                "best_trade_realized_pl": str(ordered_pnls[-1].quantize(Decimal("0.01"))),
                "worst_trade_realized_pl": str(ordered_pnls[0].quantize(Decimal("0.01"))),
                "average_winning_trade": str(average_win.quantize(Decimal("0.01"))) if average_win is not None else None,
                "average_losing_trade": str(average_loss.quantize(Decimal("0.01"))) if average_loss is not None else None,
                "payoff_ratio": str((average_win / abs(average_loss)).quantize(Decimal("0.01"))) if average_win is not None and average_loss is not None and average_loss < 0 else None,
                "gross_profit": str(gross_profit.quantize(Decimal("0.01"))),
                "gross_loss": str(gross_loss.quantize(Decimal("0.01"))),
                "profit_factor": str((gross_profit / abs(gross_loss)).quantize(Decimal("0.01"))) if gross_loss < 0 else None,
                "sample_warning": "SMALL_SAMPLE" if count < 30 else None,
                "total_fees": str(total_fees.quantize(Decimal("0.01"))),
                "gross_turnover": str(turnover.quantize(Decimal("0.01"))),
            })
        return output

    def attribution(self) -> dict[str, Any]:
        entries = self._load_entries(None)
        closed = [entry for entry in entries if entry["status"] == "CLOSED"]
        partially_closed = [entry for entry in entries if entry["status"] == "PARTIALLY_CLOSED"]
        con = self._connect()
        try:
            current_orders = con.execute(
                """SELECT order_id, created_at, symbol, side, quantity, price,
                          gross_value, fees, realized_pl FROM paper_orders ORDER BY order_id"""
            ).fetchall()
            linked = {
                row["order_fingerprint"]
                for row in con.execute("SELECT order_fingerprint FROM paper_journal_orders").fetchall()
            }
        finally:
            con.close()
        sell_orders = [dict(row) for row in current_orders if row["side"] == "SELL"]
        linked_sells = [order for order in sell_orders if _fingerprint(order) in linked]
        unlinked_sells = [order for order in sell_orders if _fingerprint(order) not in linked]
        unlinked_pnl = sum((_decimal(order["realized_pl"], "Realized P/L") for order in unlinked_sells), Decimal("0"))
        return {
            "status": "ANALYZED",
            "journaled_trade_count": len(closed),
            "open_journal_entry_count": sum(1 for entry in entries if entry["status"] == "OPEN"),
            "partially_closed_journal_entry_count": len(partially_closed),
            "partially_closed_realized_pl": str(sum((_decimal(entry["total_realized_pl"], "Realized P/L") for entry in partially_closed), Decimal("0")).quantize(Decimal("0.01"))),
            "journaled_realized_pl": str(sum((_decimal(entry["total_realized_pl"], "Realized P/L") for entry in closed), Decimal("0")).quantize(Decimal("0.01"))),
            "current_ledger_sell_order_count": len(sell_orders),
            "journaled_current_sell_order_count": len(linked_sells),
            "unlinked_sell_order_count": len(unlinked_sells),
            "unlinked_realized_pl": str(unlinked_pnl.quantize(Decimal("0.01"))),
            "journal_coverage_percent": str((Decimal(len(linked_sells)) / Decimal(len(sell_orders)) * Decimal("100")).quantize(Decimal("0.01"))) if sell_orders else "0.00",
            "by_strategy": self._group_metrics(closed, "strategy_id"),
            "by_setup": self._group_metrics(closed, "setup"),
            "by_exit_reason": self._group_metrics(closed, "exit_reason"),
            "by_tag": self._group_metrics(closed, "tags"),
            "disclaimer": "Attribution groups user-linked simulated orders and user-entered labels. Realized P/L follows the paper ledger's average-cost method; multi-strategy activity in the same symbol can be misattributed if orders are grouped incorrectly. Metrics are descriptive, not evidence of predictive edge.",
        }

    def export_snapshot(self) -> dict[str, Any]:
        """Export journal notes and immutable fill snapshots separately from the account backup."""
        con = self._connect()
        try:
            entries = [dict(row) for row in con.execute(
                "SELECT * FROM paper_journal_entries ORDER BY journal_id"
            ).fetchall()]
            orders = [dict(row) for row in con.execute(
                "SELECT * FROM paper_journal_orders ORDER BY link_id"
            ).fetchall()]
        finally:
            con.close()
        for entry in entries:
            entry["tags"] = json.loads(entry.pop("tags_json"))
        return {
            "format": "finai.paper-trade-journal-backup",
            "schema_version": 1,
            "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "entries": entries,
            "linked_order_snapshots": orders,
            "entry_count": len(entries),
            "linked_order_count": len(orders),
            "notes": [
                "Journal backup is separate from the paper-account backup.",
                "Linked orders are immutable simulated-fill snapshots; no broker data is included.",
            ],
        }
