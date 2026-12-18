"""Validation for versioned paper-trading backup JSON."""
from __future__ import annotations
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
import hashlib
import json
from typing import Any

MAX_ORDERS = 50000
CENT = Decimal("0.01")
STEP = Decimal("0.00000001")
SYMBOL_RE = re.compile(r"^[A-Z0-9._-]{1,16}$")
CLIENT_ORDER_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class BackupValidationError(ValueError):
    """Backup has unsupported, malformed, or inconsistent values."""


def _decimal(value: Any, label: str) -> Decimal:
    if isinstance(value, bool):
        raise BackupValidationError(f"{label} must be numeric.")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise BackupValidationError(f"{label} must be numeric.") from None
    if not result.is_finite() or abs(result) > Decimal("1000000000000000"):
        raise BackupValidationError(f"{label} is out of bounds.")
    return result


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def valid_client_order_id(value: Any) -> bool:
    return isinstance(value, str) and CLIENT_ORDER_ID_RE.fullmatch(value) is not None


def order_request_fingerprint(symbol: str, side: str, quantity: Any, price: Any, fee_rate: Any) -> str:
    """Canonical SHA-256 for normalized simulated-order inputs."""
    qty = _decimal(quantity, "Quantity").quantize(STEP, rounding=ROUND_HALF_UP)
    unit_price = _money(_decimal(price, "Price"))
    rate = _decimal(fee_rate, "Fee rate")
    canonical = {
        "symbol": str(symbol).strip().upper(),
        "side": str(side).strip().upper(),
        "quantity": format(qty, "f"),
        "price": format(unit_price, "f"),
        "fee_rate": format(rate.normalize(), "f") if rate else "0",
    }
    return hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def validate_backup(data: Any) -> dict[str, Any]:
    """Validate schema, fill arithmetic, dates and derived account fields."""
    if not isinstance(data, dict) or data.get("format") != "finai.paper-trading-backup":
        raise BackupValidationError("Unrecognized backup format.")
    version = data.get("schema_version")
    if type(version) is not int or version not in (1, 2, 3):
        raise BackupValidationError("Unsupported backup schema version.")
    account = data.get("account")
    if not isinstance(account, dict) or account.get("mode") != "PAPER_TRADING":
        raise BackupValidationError("Missing or unsupported paper account.")
    cash = _decimal(account.get("cash_balance"), "Cash")
    if cash < 0 or cash != _money(cash):
        raise BackupValidationError("Cash must be non-negative and cent-rounded.")
    orders = data.get("order_history")
    if not isinstance(orders, list) or len(orders) > MAX_ORDERS:
        raise BackupValidationError(f"Order history is limited to {MAX_ORDERS}.")
    if type(data.get("order_count")) is not int or data["order_count"] != len(orders):
        raise BackupValidationError("Order count mismatch.")
    clean_instrument_metadata: list[dict[str, Any]] = []
    metadata_by_symbol: dict[str, dict[str, Any]] = {}
    clean_concentration_limits: dict[str, str] | None = None
    if version == 3:
        raw_metadata = data.get("instrument_metadata")
        if not isinstance(raw_metadata, list) or len(raw_metadata) > MAX_ORDERS:
            raise BackupValidationError("Instrument metadata must be a list of at most 50000 records.")
        for raw_metadata_item in raw_metadata:
            if not isinstance(raw_metadata_item, dict):
                raise BackupValidationError("Instrument metadata entry must be an object.")
            symbol = raw_metadata_item.get("symbol")
            if not isinstance(symbol, str) or not SYMBOL_RE.fullmatch(symbol) or symbol != symbol.upper():
                raise BackupValidationError("Instrument metadata symbol invalid.")
            if symbol in metadata_by_symbol:
                raise BackupValidationError("Instrument metadata symbols must be unique.")
            labels = {}
            for field in ("sector", "issuer"):
                value = raw_metadata_item.get(field)
                if value is not None:
                    if not isinstance(value, str) or not value or value != " ".join(value.split()) or len(value) > 80 or any(ord(ch) < 32 for ch in value):
                        raise BackupValidationError(f"Instrument metadata {field} must be normalized printable text up to 80 characters.")
                labels[field] = value
            if labels["sector"] is None and labels["issuer"] is None:
                raise BackupValidationError("Instrument metadata must include a sector, issuer, or both.")
            clean_item = {"symbol": symbol, **labels}
            metadata_by_symbol[symbol] = clean_item
            clean_instrument_metadata.append(clean_item)
        raw_limits = data.get("concentration_limits")
        if not isinstance(raw_limits, dict):
            raise BackupValidationError("Concentration limits are required for schema version 3.")
        clean_concentration_limits = {}
        for field in ("max_sector_exposure_percent", "max_issuer_exposure_percent"):
            value = _decimal(raw_limits.get(field), field)
            if value < 0 or value > 100 or value != _money(value):
                raise BackupValidationError(f"{field} must be between 0 and 100 and cent-rounded.")
            clean_concentration_limits[field] = str(_money(value))
    last_id, last_dt, flow = 0, None, Decimal("0.00")
    clean_orders = []
    seen_client_ids: set[str] = set()
    for raw in orders:
        if not isinstance(raw, dict):
            raise BackupValidationError("Order entry must be an object.")
        oid = raw.get("order_id")
        if type(oid) is not int or oid <= last_id or oid > 2147483647:
            raise BackupValidationError("Order IDs must be positive and increasing.")
        last_id = oid
        symbol, side, stamp = raw.get("symbol"), raw.get("side"), raw.get("created_at")
        if not isinstance(symbol, str) or not SYMBOL_RE.fullmatch(symbol) or symbol != symbol.upper():
            raise BackupValidationError(f"Order {oid} symbol invalid.")
        if side not in ("BUY", "SELL") or not isinstance(stamp, str) or len(stamp) > 64:
            raise BackupValidationError(f"Order {oid} side or timestamp invalid.")
        try:
            dt = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        except ValueError:
            raise BackupValidationError(f"Order {oid} timestamp invalid.") from None
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise BackupValidationError(f"Order {oid} timestamp requires timezone.")
        dt = dt.astimezone(timezone.utc)
        if last_dt and dt < last_dt:
            raise BackupValidationError("Order timestamps must be chronological.")
        last_dt = dt
        qty, price = _decimal(raw.get("quantity"), "Quantity"), _decimal(raw.get("price"), "Price")
        gross, fee, realized = (_decimal(raw.get(k), k) for k in ("gross_value", "fees", "realized_pl"))
        if qty <= 0 or qty > Decimal("1000000000") or qty != qty.quantize(STEP):
            raise BackupValidationError(f"Order {oid} quantity invalid.")
        if price <= 0 or price != _money(price) or gross != _money(qty * price):
            raise BackupValidationError(f"Order {oid} gross arithmetic invalid.")
        if fee < 0 or fee != _money(fee) or fee > _money(gross * Decimal("0.02")) or realized != _money(realized):
            raise BackupValidationError(f"Order {oid} fee or realized P/L invalid.")
        metadata: dict[str, Any] = {}
        if version >= 2:
            client_order_id = raw.get("client_order_id")
            request_hash = raw.get("request_hash")
            fee_rate_raw = raw.get("fee_rate")
            cash_after_raw = raw.get("cash_balance_after")
            if client_order_id is None:
                if any(value is not None for value in (request_hash, fee_rate_raw, cash_after_raw)):
                    raise BackupValidationError(f"Order {oid} has incomplete idempotency metadata.")
                metadata = {"client_order_id": None, "request_hash": None, "fee_rate": None, "cash_balance_after": None}
            else:
                if not valid_client_order_id(client_order_id) or client_order_id in seen_client_ids:
                    raise BackupValidationError(f"Order {oid} client id is invalid or duplicated.")
                seen_client_ids.add(client_order_id)
                if not isinstance(request_hash, str) or not SHA256_RE.fullmatch(request_hash):
                    raise BackupValidationError(f"Order {oid} request hash invalid.")
                rate = _decimal(fee_rate_raw, "Fee rate")
                if rate < 0 or rate > Decimal("0.02") or fee != _money(gross * rate):
                    raise BackupValidationError(f"Order {oid} fee rate does not reconcile.")
                cash_after = _decimal(cash_after_raw, "Cash after order")
                if cash_after < 0 or cash_after != _money(cash_after):
                    raise BackupValidationError(f"Order {oid} cash after order invalid.")
                expected_hash = order_request_fingerprint(symbol, side, qty, price, rate)
                if request_hash != expected_hash:
                    raise BackupValidationError(f"Order {oid} request hash does not reconcile.")
                metadata = {"client_order_id": client_order_id, "request_hash": request_hash,
                    "fee_rate": format(rate.normalize(), "f") if rate else "0",
                    "cash_balance_after": str(cash_after)}
        clean_orders.append({"order_id": oid, "created_at": stamp, "symbol": symbol, "side": side,
            "quantity": str(qty), "price": str(price), "gross_value": str(gross),
            "fees": str(fee), "realized_pl": str(realized), **metadata})
        flow += (gross - fee) if side == "SELL" else -(gross + fee)
    if version == 3:
        order_symbols = {order["symbol"] for order in clean_orders}
        if not set(metadata_by_symbol).issubset(order_symbols):
            raise BackupValidationError("Instrument metadata contains a symbol absent from order history.")
    starting_cash = _money(cash - flow)
    if starting_cash <= 0:
        raise BackupValidationError("Inferred starting cash must be positive.")
    if account.get("starting_cash") is not None and _decimal(account["starting_cash"], "Starting cash") != starting_cash:
        raise BackupValidationError("Starting cash does not reconcile with order history.")
    # Reconstruct the ledger from fills instead of trusting the exported holdings.
    replay_cash, replay = starting_cash, {}
    for order in clean_orders:
        oid, symbol, side = order["order_id"], order["symbol"], order["side"]
        qty, price = Decimal(order["quantity"]), Decimal(order["price"])
        gross, fee, realized = Decimal(order["gross_value"]), Decimal(order["fees"]), Decimal(order["realized_pl"])
        held = replay.get(symbol, {"qty": Decimal("0"), "avg": Decimal("0"), "last": Decimal("0")})
        hq, avg = held["qty"], held["avg"]
        if side == "BUY":
            if realized != Decimal("0.00"):
                raise BackupValidationError(f"BUY order {oid} realized P/L must be zero.")
            debit = _money(gross + fee)
            if debit > replay_cash:
                raise BackupValidationError(f"Order {oid} exceeds available cash.")
            nq = hq + qty
            total_cost = _money(hq * avg + gross + fee)
            na = (total_cost / nq).quantize(STEP, rounding=ROUND_HALF_UP)
            replay_cash = _money(replay_cash - debit)
        else:
            if qty > hq:
                raise BackupValidationError(f"Order {oid} sells more than available holdings.")
            credit = _money(gross - fee)
            if realized != _money(credit - qty * avg):
                raise BackupValidationError(f"Order {oid} realized P/L does not reconcile.")
            nq, na = hq - qty, avg if hq - qty > 0 else Decimal("0")
            replay_cash = _money(replay_cash + credit)
        if order.get("cash_balance_after") is not None and replay_cash != Decimal(order["cash_balance_after"]):
            raise BackupValidationError(f"Order {oid} cash after order does not reconcile with replay.")
        if nq > 0:
            replay[symbol] = {"qty": nq, "avg": na, "last": price}
        else:
            replay.pop(symbol, None)
    if replay_cash != cash:
        raise BackupValidationError("Replayed cash does not match the exported account.")

    clean_positions, market, basis, unreal = [], Decimal("0.00"), Decimal("0.00"), Decimal("0.00")
    for symbol, p in sorted(replay.items()):
        qty, avg, last = p["qty"], p["avg"], p["last"]
        mv, cb = _money(qty * last), _money(qty * avg)
        upl = _money(mv - cb)
        market, basis, unreal = market + mv, basis + cb, unreal + upl
        position = {"symbol": symbol, "quantity": str(qty), "average_cost": str(avg),
            "last_simulated_price": str(last), "market_value": str(mv), "cost_basis": str(cb), "unrealized_pl": str(upl)}
        if version == 3:
            classification = metadata_by_symbol.get(symbol, {"sector": None, "issuer": None})
            position["sector"] = classification["sector"]
            position["issuer"] = classification["issuer"]
        clean_positions.append(position)
    supplied = account.get("positions")
    if not isinstance(supplied, list) or len(supplied) != len(clean_positions):
        raise BackupValidationError("Position count does not reconcile with order history.")
    fields = ("quantity", "average_cost", "last_simulated_price", "market_value", "cost_basis", "unrealized_pl")
    for actual, derived in zip(supplied, clean_positions):
        if not isinstance(actual, dict) or actual.get("symbol") != derived["symbol"]:
            raise BackupValidationError("Position symbols do not reconcile with order history.")
        for field in fields:
            if _decimal(actual.get(field), f"{derived['symbol']} {field}") != Decimal(derived[field]):
                raise BackupValidationError(f"Position {derived['symbol']} {field} does not reconcile.")
        if version == 3:
            for field in ("sector", "issuer"):
                if actual.get(field) != derived[field]:
                    raise BackupValidationError(f"Position {derived['symbol']} {field} does not reconcile with instrument metadata.")
    expected = {"total_market_value": _money(market), "equity": _money(cash + market),
        "total_cost_basis": _money(basis), "total_unrealized_pl": _money(unreal)}
    for key, value in expected.items():
        if _decimal(account.get(key), key) != value:
            raise BackupValidationError(f"Account {key} does not reconcile with replayed trades.")
    return {
        "schema_version": version,
        "starting_cash": starting_cash,
        "cash_balance": cash,
        "positions": clean_positions,
        "orders": clean_orders,
        "instrument_metadata": clean_instrument_metadata,
        "concentration_limits": clean_concentration_limits,
    }
