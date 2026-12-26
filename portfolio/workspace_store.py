"""Persistent local holdings for the manual Portfolio workspace.

Values are user supplied. This store neither fetches nor authenticates prices,
positions, corporate actions or account balances.
"""
from __future__ import annotations

import math
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class PortfolioWorkspaceError(ValueError):
    """Invalid holding input or missing local holding."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _text(value: Any, field: str, maximum: int, *, required: bool) -> str | None:
    if value is None and not required:
        return None
    if not isinstance(value, str):
        raise PortfolioWorkspaceError(f"{field} must be text.")
    normalized = value.strip()
    if required and not normalized:
        raise PortfolioWorkspaceError(f"{field} is required.")
    if len(normalized) > maximum:
        raise PortfolioWorkspaceError(f"{field} must be at most {maximum} characters.")
    if any(ord(char) < 32 for char in normalized):
        raise PortfolioWorkspaceError(f"{field} cannot contain control characters.")
    return normalized or None


def _number(value: Any, field: str, *, minimum: float, maximum: float) -> float:
    if isinstance(value, bool):
        raise PortfolioWorkspaceError(f"{field} must be numeric, not boolean.")
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        raise PortfolioWorkspaceError(f"{field} must be numeric.") from None
    if not math.isfinite(parsed) or parsed < minimum or parsed > maximum:
        raise PortfolioWorkspaceError(f"{field} is outside supported bounds.")
    return parsed


def normalize_holding(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise PortfolioWorkspaceError("Holding must be an object.")
    name = _text(payload.get("name"), "Asset / ticker", 80, required=True)
    quantity = _number(payload.get("quantity"), "Quantity", minimum=0.00000001, maximum=1_000_000_000)
    current_price = _number(payload.get("current_price"), "Current price", minimum=0, maximum=1_000_000_000)
    raw_cost = payload.get("cost_basis")
    cost_basis = None if raw_cost is None else _number(
        raw_cost, "Total cost basis", minimum=0, maximum=1_000_000_000_000
    )
    sector = _text(payload.get("sector"), "Sector", 80, required=False)
    asset_class = _text(payload.get("asset_class"), "Asset class", 80, required=False)
    if sector and sector.casefold() == "unclassified":
        raise PortfolioWorkspaceError("Sector cannot use the reserved label Unclassified.")
    if asset_class and asset_class.casefold() == "unclassified":
        raise PortfolioWorkspaceError("Asset class cannot use the reserved label Unclassified.")
    return {
        "name": name,
        "quantity": quantity,
        "current_price": current_price,
        "cost_basis": cost_basis,
        "sector": sector,
        "asset_class": asset_class,
    }


class PortfolioWorkspaceStore:
    """SQLite CRUD store for the manual holdings workspace."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.db_path), timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 15000")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS portfolio_workspace_holdings (
                    holding_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 80),
                    quantity REAL NOT NULL CHECK(quantity > 0),
                    current_price REAL NOT NULL CHECK(current_price >= 0),
                    cost_basis REAL NULL CHECK(cost_basis IS NULL OR cost_basis >= 0),
                    sector TEXT NULL,
                    asset_class TEXT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_portfolio_workspace_name "
                "ON portfolio_workspace_holdings(name COLLATE NOCASE, holding_id)"
            )
            connection.commit()

    @staticmethod
    def _row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "holding_id": int(row["holding_id"]),
            "name": row["name"],
            "quantity": float(row["quantity"]),
            "current_price": float(row["current_price"]),
            "cost_basis": None if row["cost_basis"] is None else float(row["cost_basis"]),
            "sector": row["sector"],
            "asset_class": row["asset_class"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "price_source": "USER_SUPPLIED",
            "live_price": False,
        }

    def list_holdings(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT * FROM portfolio_workspace_holdings ORDER BY holding_id ASC"
            ).fetchall()
        return [self._row(row) for row in rows]

    def add_holding(self, payload: dict[str, Any]) -> dict[str, Any]:
        holding = normalize_holding(payload)
        now = _utc_now()
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                INSERT INTO portfolio_workspace_holdings (
                    name, quantity, current_price, cost_basis, sector, asset_class, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    holding["name"], holding["quantity"], holding["current_price"],
                    holding["cost_basis"], holding["sector"], holding["asset_class"], now, now,
                ),
            )
            holding_id = int(cursor.lastrowid)
            row = connection.execute(
                "SELECT * FROM portfolio_workspace_holdings WHERE holding_id = ?",
                (holding_id,),
            ).fetchone()
            connection.commit()
        return self._row(row)

    def update_holding(self, holding_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        if type(holding_id) is not int or holding_id <= 0:
            raise PortfolioWorkspaceError("Holding ID must be a positive integer.")
        holding = normalize_holding(payload)
        now = _utc_now()
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE portfolio_workspace_holdings
                SET name = ?, quantity = ?, current_price = ?, cost_basis = ?,
                    sector = ?, asset_class = ?, updated_at = ?
                WHERE holding_id = ?
                """,
                (
                    holding["name"], holding["quantity"], holding["current_price"],
                    holding["cost_basis"], holding["sector"], holding["asset_class"], now, holding_id,
                ),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                raise PortfolioWorkspaceError("Holding was not found.")
            row = connection.execute(
                "SELECT * FROM portfolio_workspace_holdings WHERE holding_id = ?",
                (holding_id,),
            ).fetchone()
            connection.commit()
        return self._row(row)

    def delete_holding(self, holding_id: int) -> None:
        if type(holding_id) is not int or holding_id <= 0:
            raise PortfolioWorkspaceError("Holding ID must be a positive integer.")
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "DELETE FROM portfolio_workspace_holdings WHERE holding_id = ?",
                (holding_id,),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                raise PortfolioWorkspaceError("Holding was not found.")
            connection.commit()

    def clear_holdings(self) -> int:
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute("DELETE FROM portfolio_workspace_holdings")
            count = int(cursor.rowcount)
            connection.commit()
        return count
