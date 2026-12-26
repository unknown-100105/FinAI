"""Deterministic factor-shock scenarios for portfolio research."""
from __future__ import annotations
from math import isfinite
from typing import Mapping, Sequence

def _finite(value: object, name: str) -> float:
    if isinstance(value, bool): raise ValueError(f"{name} must be numeric, not boolean")
    try: result = float(value)
    except (TypeError, ValueError): raise ValueError(f"{name} must be numeric") from None
    if not isfinite(result): raise ValueError(f"{name} must be finite")
    return result

def run_factor_scenarios(positions: Sequence[Mapping[str, object]], scenarios: Sequence[Mapping[str, object]]) -> dict[str, object]:
    """Apply fractional factor shocks to signed market values and explicit betas.

    This is linear sensitivity research, not VaR, a forecast or causal inference.
    Every position must declare exposures; unknown scenario factors fail closed.
    """
    if not positions or len(positions) > 200: raise ValueError("one to 200 positions are required")
    if not scenarios or len(scenarios) > 20: raise ValueError("one to 20 scenarios are required")
    normalized, symbols, factors = [], set(), set()
    for position in positions:
        if not isinstance(position, Mapping): raise ValueError("each position must be an object")
        raw = position.get("symbol")
        if not isinstance(raw, str) or not raw.strip(): raise ValueError("position symbol is required")
        symbol = raw.strip().upper()
        if symbol in symbols: raise ValueError("position symbols must be unique")
        symbols.add(symbol)
        value = _finite(position.get("market_value"), "market_value")
        raw_betas = position.get("factor_betas")
        if not isinstance(raw_betas, Mapping) or not raw_betas: raise ValueError(f"{symbol} requires factor exposures")
        betas = {}
        for raw_factor, raw_beta in raw_betas.items():
            if not isinstance(raw_factor, str) or not raw_factor.strip(): raise ValueError("factor names must be non-empty text")
            factor = raw_factor.strip().upper()
            if factor in betas: raise ValueError("duplicate normalized factor names")
            betas[factor] = _finite(raw_beta, "factor beta"); factors.add(factor)
        normalized.append({"symbol": symbol, "market_value": value, "betas": betas})
    results, names = [], set()
    for index, scenario in enumerate(scenarios, 1):
        if not isinstance(scenario, Mapping): raise ValueError(f"scenario {index} must be an object")
        name, raw_shocks = scenario.get("name"), scenario.get("shocks")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 60: raise ValueError(f"scenario {index} requires a 1–60 character name")
        if name.strip().casefold() in names: raise ValueError("scenario names must be unique")
        names.add(name.strip().casefold())
        if not isinstance(raw_shocks, Mapping) or not raw_shocks: raise ValueError(f"scenario {name} requires factor shocks")
        shocks = {}
        for raw_factor, raw_shock in raw_shocks.items():
            if not isinstance(raw_factor, str) or not raw_factor.strip(): raise ValueError("shock factor names must be non-empty text")
            factor = raw_factor.strip().upper()
            if factor not in factors: raise ValueError(f"unknown scenario factor: {factor}")
            if factor in shocks: raise ValueError("duplicate normalized shock factors")
            shock = _finite(raw_shock, "factor shock")
            if not -1 <= shock <= 1: raise ValueError("factor shocks must be between -1 and +1")
            shocks[factor] = shock
        contributions, total = [], 0.0
        for position in normalized:
            pnl = position["market_value"] * sum(beta * shocks.get(factor, 0.0) for factor, beta in position["betas"].items())
            total += pnl
            contributions.append({"symbol": position["symbol"], "estimated_pnl": round(pnl, 2)})
        results.append({"name": name.strip(), "shocks": shocks, "estimated_pnl": round(total, 2), "position_contributions": contributions})
    return {"status": "SCENARIO_RESEARCH_ONLY", "model": "LINEAR_FACTOR_SENSITIVITY", "factor_universe": sorted(factors), "scenarios": results, "limitations": ["Linear model; no convexity, nonlinear interactions or options Greeks.", "Exposures and shocks are caller-supplied, unauthenticated and uncalibrated.", "No probability, forecast, VaR, liquidity, funding, tax, margin or execution estimate."]}