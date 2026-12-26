"""Transparent portfolio allocation and diversification diagnostics.

All metrics are computed from user-entered positions. The report is descriptive,
not a recommendation, risk forecast, or claim that labels are independently verified.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

MAX_POSITIONS = 100
MAX_LABEL_LENGTH = 80
MAX_AMOUNT = Decimal("1000000000000")


def _decimal(value: Any, field: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{field} must be a finite numeric value.") from None
    if not number.is_finite():
        raise ValueError(f"{field} must be a finite numeric value.")
    return number


def _optional_label(value: Any, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string.")
    label = value.strip()
    if not label:
        return None
    if len(label) > MAX_LABEL_LENGTH:
        raise ValueError(f"{field} must be at most {MAX_LABEL_LENGTH} characters.")
    if label.casefold() == "unclassified":
        raise ValueError(f"{field} cannot use the reserved label 'Unclassified'.")
    return label


def _group_rows(positions: list[dict[str, Any]], field: str, total: Decimal) -> tuple[list[dict[str, Any]], Decimal, Decimal]:
    values: dict[str, Decimal] = {}
    counts: dict[str, int] = {}
    display: dict[str, str] = {}
    classified_value = Decimal("0")
    for position in positions:
        label = position[field] or "Unclassified"
        key = label.casefold()
        values[key] = values.get(key, Decimal("0")) + position["market_value"]
        counts[key] = counts.get(key, 0) + 1
        display.setdefault(key, label)
        if position[field] is not None:
            classified_value += position["market_value"]
    rows = []
    for key, value in values.items():
        weight = value / total * Decimal("100") if total else Decimal("0")
        rows.append({
            "label": display[key],
            "market_value": round(float(value), 2),
            "weight_percent": round(float(weight), 4),
            "position_count": counts[key],
        })
    rows.sort(key=lambda row: (-row["market_value"], row["label"].casefold()))
    hhi = sum((value / total) ** 2 for value in values.values()) * Decimal("10000") if total else Decimal("0")
    effective_count = Decimal("1") / sum((value / total) ** 2 for value in values.values()) if total and any(values.values()) else Decimal("0")
    return rows, classified_value, hhi


def analyze_allocations(assets: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate holdings and return sector/class allocation plus explicit warnings."""
    if not isinstance(assets, list) or not assets or len(assets) > MAX_POSITIONS:
        raise ValueError(f"Provide 1 to {MAX_POSITIONS} holdings.")
    holdings: dict[str, dict[str, Any]] = {}
    for index, asset in enumerate(assets):
        if not isinstance(asset, dict):
            raise ValueError(f"assets[{index}] must be an object.")
        name = asset.get("name")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > MAX_LABEL_LENGTH:
            raise ValueError(f"assets[{index}].name must be a non-empty string up to {MAX_LABEL_LENGTH} characters.")
        name = name.strip()
        key = name.casefold()
        quantity = _decimal(asset.get("quantity"), f"assets[{index}].quantity")
        price = _decimal(asset.get("current_price"), f"assets[{index}].current_price")
        if quantity < 0 or price < 0 or quantity > MAX_AMOUNT or price > MAX_AMOUNT:
            raise ValueError(f"assets[{index}] quantity and price must be within the allowed non-negative range.")
        sector = _optional_label(asset.get("sector"), f"assets[{index}].sector")
        asset_class = _optional_label(asset.get("asset_class"), f"assets[{index}].asset_class")
        value = quantity * price
        if key in holdings:
            prior = holdings[key]
            if (prior["sector"] or "").casefold() != (sector or "").casefold() or (prior["asset_class"] or "").casefold() != (asset_class or "").casefold():
                raise ValueError(f"Duplicate holding '{name}' has conflicting sector or asset-class labels.")
            prior["quantity"] += quantity
            prior["market_value"] += value
        else:
            holdings[key] = {"name": name, "quantity": quantity, "market_value": value, "sector": sector, "asset_class": asset_class}

    positions = list(holdings.values())
    total = sum((position["market_value"] for position in positions), Decimal("0"))
    for position in positions:
        weight = position["market_value"] / total * Decimal("100") if total else Decimal("0")
        position["weight_percent"] = round(float(weight), 4)
    positions.sort(key=lambda row: (-row["market_value"], row["name"].casefold()))

    sectors, sector_covered, sector_hhi = _group_rows(positions, "sector", total)
    classes, class_covered, class_hhi = _group_rows(positions, "asset_class", total)
    for position in positions:
        position["market_value"] = round(float(position["market_value"]), 2)
        position["quantity"] = round(float(position["quantity"]), 8)
    coverage_sector = sector_covered / total * Decimal("100") if total else Decimal("0")
    coverage_class = class_covered / total * Decimal("100") if total else Decimal("0")
    largest = positions[0]["weight_percent"] if positions else 0.0
    largest_sector = next((row["weight_percent"] for row in sectors if row["label"] != "Unclassified"), 0.0)
    largest_class = next((row["weight_percent"] for row in classes if row["label"] != "Unclassified"), 0.0)

    warnings: list[str] = []
    if len(positions) < 5:
        warnings.append("Fewer than five unique holdings; breadth is limited.")
    if largest >= 40:
        warnings.append("A single holding represents at least 40% of portfolio value.")
    if largest_sector >= 60:
        warnings.append("A classified sector represents at least 60% of portfolio value.")
    if largest_class >= 80:
        warnings.append("A classified asset class represents at least 80% of portfolio value.")
    if coverage_sector < 80:
        warnings.append("Less than 80% of portfolio value has a sector classification.")
    if coverage_class < 80:
        warnings.append("Less than 80% of portfolio value has an asset-class classification.")
    if total == 0:
        warnings.append("All holdings have zero market value; allocation percentages are undefined and shown as zero.")

    return {
        "status": "ANALYZED",
        "unique_holding_count": len(positions),
        "total_market_value": round(float(total), 2),
        "positions": positions,
        "sector_allocation": sectors,
        "asset_class_allocation": classes,
        "sector_classification_coverage_percent": round(float(coverage_sector), 4),
        "asset_class_classification_coverage_percent": round(float(coverage_class), 4),
        "sector_hhi_10000": round(float(sector_hhi), 2),
        "effective_sector_count": round(float(Decimal("10000") / sector_hhi), 4) if sector_hhi else 0.0,
        "asset_class_hhi_10000": round(float(class_hhi), 2),
        "effective_asset_class_count": round(float(Decimal("10000") / class_hhi), 4) if class_hhi else 0.0,
        "largest_holding_weight_percent": round(float(largest), 4),
        "largest_classified_sector_weight_percent": round(float(largest_sector), 4),
        "largest_classified_asset_class_weight_percent": round(float(largest_class), 4),
        "warnings": warnings,
        "xai": {
            "method": "market-value-weighted allocation and Herfindahl-Hirschman concentration index",
            "hhi_scale": "0 to 10000; includes the Unclassified bucket when present",
            "effective_count": "inverse sum of squared group portfolio weights; descriptive, not a recommendation",
            "classification_coverage": "market value with user-supplied labels divided by total portfolio market value",
            "source": "user-entered quantities, prices, sector and asset-class labels",
            "limitations": [
                "Labels are user supplied and are not checked against an external security master.",
                "Allocation is a snapshot of the supplied prices and quantities.",
                "Concentration thresholds are transparent heuristics, not personalized advice.",
                "Zero-value portfolios have undefined proportions; the API returns zero percentages and warns.",
            ],
        },
    }
