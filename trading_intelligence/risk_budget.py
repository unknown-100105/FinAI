"""Deterministic portfolio risk-budget allocator.

Sizes candidate trades from stop distance and a shared portfolio risk budget.
This is not a broker margin or execution engine.
"""
from __future__ import annotations
from math import floor, isfinite
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping, Sequence

def _number(value: Any, name: str) -> float:
    # bool is a subclass of int in Python; accepting True/False as 1/0 can
    # silently turn malformed JSON financial inputs into plausible amounts.
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, not boolean")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be numeric") from None
    if not isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result

def _decimal_multiple(value: Decimal, step: Decimal) -> bool:
    """Check exact decimal divisibility without Decimal context precision limits.

    Decimal remainder can raise InvalidOperation when the quotient has more
    digits than the active context. Align integer coefficients at the smaller
    exponent instead; this remains exact for very large price/tick ratios.
    """
    value_tuple = value.as_tuple()
    step_tuple = step.as_tuple()
    if value_tuple.sign or step_tuple.sign or not value.is_finite() or not step.is_finite() or step <= 0:
        return False
    exponent = min(value_tuple.exponent, step_tuple.exponent)
    value_coefficient = int("".join(map(str, value_tuple.digits)) or "0")
    step_coefficient = int("".join(map(str, step_tuple.digits)) or "0")
    value_integer = value_coefficient * (10 ** (value_tuple.exponent - exponent))
    step_integer = step_coefficient * (10 ** (step_tuple.exponent - exponent))
    return step_integer != 0 and value_integer % step_integer == 0


def normalize_trade_symbol(value: str) -> str:
    """Validate and canonicalize a user-supplied instrument symbol.

    Symbols are identifiers, not arbitrary objects: coercing numbers, booleans
    or containers to text can create plausible but unintended instruments.
    Unicode canonicalization is deterministic; invisible/control formatting
    is rejected rather than silently removed.
    """
    if not isinstance(value, str):
        raise ValueError("Candidate symbol must be text")
    symbol = unicodedata.normalize("NFC", value).strip().upper()
    if not symbol or len(symbol) > 24:
        raise ValueError("Candidate requires a valid symbol of 1 to 24 characters")
    if any(unicodedata.category(char) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for char in symbol):
        raise ValueError("Candidate symbol contains an unsafe control or formatting character")
    return symbol


def normalize_exposure_group(value: str) -> str:
    """Return a safe, canonical exposure key or reject ambiguous identifiers.

    NFC joins canonically equivalent labels. Invisible formatting controls,
    control characters, separators and surrogates are rejected rather than
    silently stripped, preventing concealed or split concentration groups.
    """
    if not isinstance(value, str):
        raise ValueError("Exposure group must be text")
    normalized = unicodedata.normalize("NFC", value)
    if not normalized or len(normalized) > 256:
        raise ValueError("Exposure group must contain 1 to 256 characters")
    for char in normalized:
        if unicodedata.category(char) in {"Cc", "Cf", "Cs", "Zl", "Zp"}:
            raise ValueError("Exposure group contains an unsafe control or formatting character")
    key = " ".join(normalized.split()).casefold().upper()
    if not key or len(key) > 64:
        raise ValueError("Exposure group key must contain 1 to 64 normalized characters")
    return key


# Backward-compatible private alias for internal callers.
_normalize_exposure_group = normalize_exposure_group


def allocate_portfolio_risk(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Rank and size candidates against one shared stop-risk budget.

    A zero drawdown threshold disables the optional guard. Multipliers are
    caller-supplied and never inferred from an exchange contract catalogue.
    Correlated exposure is not inferred by this allocator.
    """
    equity = _number(payload.get("account_equity"), "account_equity")
    budget_pct = _number(payload.get("portfolio_risk_percent"), "portfolio_risk_percent")
    if "open_risk_amount" not in payload:
        raise ValueError("open_risk_amount is required; unknown existing risk must not be treated as zero")
    open_risk = _number(payload.get("open_risk_amount"), "open_risk_amount")
    max_position_pct = _number(payload.get("max_position_percent", 20), "max_position_percent")
    max_new_notional_pct = _number(payload.get("max_new_notional_percent", 100), "max_new_notional_percent")
    available_margin_raw = payload.get("available_margin_amount")
    available_margin = None if available_margin_raw is None else _number(available_margin_raw, "available_margin_amount")
    require_margin_metadata = payload.get("require_margin_metadata", False)
    if not isinstance(require_margin_metadata, bool):
        raise ValueError("require_margin_metadata must be a boolean")
    require_freshness_metadata = payload.get("require_freshness_metadata", False)
    if not isinstance(require_freshness_metadata, bool):
        raise ValueError("require_freshness_metadata must be a boolean")
    if require_margin_metadata and available_margin is None:
        raise ValueError("available_margin_amount is required when require_margin_metadata is true")
    max_total_exposure_pct_raw = payload.get("max_total_exposure_percent")
    max_total_exposure_pct = None if max_total_exposure_pct_raw is None else _number(max_total_exposure_pct_raw, "max_total_exposure_percent")
    existing_exposure_raw = payload.get("existing_exposure_amount")
    existing_exposure = None if existing_exposure_raw is None else _number(existing_exposure_raw, "existing_exposure_amount")
    max_group_exposure_pct_raw = payload.get("max_group_exposure_percent")
    max_group_exposure_pct = None if max_group_exposure_pct_raw is None else _number(max_group_exposure_pct_raw, "max_group_exposure_percent")
    existing_group_raw = payload.get("existing_group_exposure_amounts")
    existing_group_exposure = None
    if max_group_exposure_pct is not None:
        if not 0 < max_group_exposure_pct <= 1000:
            raise ValueError("max_group_exposure_percent must be in (0, 1000]")
        if not isinstance(existing_group_raw, Mapping) or not existing_group_raw:
            raise ValueError("existing_group_exposure_amounts is required when max_group_exposure_percent is set")
        existing_group_exposure = {}
        for raw_key, raw_value in existing_group_raw.items():
            if not isinstance(raw_key, str):
                raise ValueError("Existing group exposure keys must be text")
            key = _normalize_exposure_group(raw_key)
            if not key or len(key) > 64:
                raise ValueError("Existing group exposure keys and values must be valid and non-negative")
            if key in existing_group_exposure:
                raise ValueError(
                    "existing_group_exposure_amounts contains duplicate group keys after normalization"
                )
            amount = _number(raw_value, "existing group exposure")
            if amount < 0:
                raise ValueError("Existing group exposure keys and values must be valid and non-negative")
            existing_group_exposure[key] = amount
    if max_total_exposure_pct is not None:
        if not 0 < max_total_exposure_pct <= 1000:
            raise ValueError("max_total_exposure_percent must be in (0, 1000]")
        if existing_exposure is None or existing_exposure < 0:
            raise ValueError("existing_exposure_amount is required and must be non-negative when max_total_exposure_percent is set")
    elif existing_exposure is not None and existing_exposure < 0:
        raise ValueError("existing_exposure_amount must be non-negative")
    if available_margin is not None and available_margin < 0:
        raise ValueError("available_margin_amount must be non-negative")
    minimum_confidence = _number(payload.get("minimum_confidence", 0), "minimum_confidence")
    minimum_net_edge_bps = _number(payload.get("minimum_net_edge_bps", 0), "minimum_net_edge_bps")
    minimum_reward_risk_ratio = _number(payload.get("minimum_reward_risk_ratio", 0), "minimum_reward_risk_ratio")
    max_drawdown = _number(payload.get("max_drawdown_percent", 20), "max_drawdown_percent")
    current_drawdown = _number(payload.get("current_drawdown_percent", 0), "current_drawdown_percent")
    if equity <= 0 or not 0 < budget_pct <= 10 or open_risk < 0:
        raise ValueError("Equity must be positive, risk budget in (0, 10]%, and open risk non-negative")
    if not 0 <= minimum_confidence <= 1:
        raise ValueError("minimum_confidence must be in [0, 1]")
    if not 0 <= minimum_net_edge_bps <= 100000:
        raise ValueError("minimum_net_edge_bps must be in [0, 100000]")
    if not 0 <= minimum_reward_risk_ratio <= 1000:
        raise ValueError("minimum_reward_risk_ratio must be in [0, 1000]")
    if not 0 < max_position_pct <= 100 or not 0 < max_new_notional_pct <= 100 or not 0 <= max_drawdown <= 100:
        raise ValueError("Position and aggregate new-notional caps must be in (0, 100]% and drawdown limit in [0, 100]%")
    if not 0 <= current_drawdown <= 100:
        raise ValueError("Current drawdown must be in [0, 100]%")
    candidates = payload.get("candidates")
    if not isinstance(candidates, Sequence) or isinstance(candidates, (str, bytes)) or not candidates:
        raise ValueError("At least one candidate is required")
    if len(candidates) > 100:
        raise ValueError("At most 100 candidates are supported")

    # Validate derived portfolio amounts as well as raw inputs: finite values
    # can overflow when multiplied by percentages or aggregated.
    budget = _number(equity * budget_pct / 100, "derived portfolio risk budget")
    remaining = max(0.0, _number(budget - open_risk, "remaining portfolio risk budget"))
    drawdown_breached = max_drawdown > 0 and current_drawdown >= max_drawdown
    kill_switch_active = payload.get("kill_switch_active", False)
    if not isinstance(kill_switch_active, bool):
        raise ValueError("kill_switch_active must be a boolean")
    halted = kill_switch_active or drawdown_breached
    remaining_new_notional = _number(equity * max_new_notional_pct / 100, "derived new-notional budget")
    total_exposure_cap = (
        _number(equity * max_total_exposure_pct / 100, "derived total-exposure cap")
        if max_total_exposure_pct is not None else None
    )
    remaining_gross_exposure = (
        max(0.0, _number(total_exposure_cap - existing_exposure, "remaining gross exposure"))
        if total_exposure_cap is not None else None
    )
    normalized = []
    seen_symbols: set[str] = set()
    for item in candidates:
        if not isinstance(item, Mapping):
            raise ValueError("Each candidate must be an object")
        symbol = normalize_trade_symbol(item.get("symbol", ""))
        side = str(item.get("side", "LONG")).strip().upper()
        entry = _number(item.get("entry_price"), "entry_price")
        stop = _number(item.get("stop_price"), "stop_price")
        multiplier = _number(item.get("multiplier", 1), "multiplier")
        quantity_step = _number(item.get("quantity_step", 1), "quantity_step")
        tick_raw = item.get("tick_size")
        tick_size = None if tick_raw is None else _number(tick_raw, "tick_size")
        margin_raw = item.get("initial_margin_per_unit")
        margin_per_unit = None if margin_raw is None else _number(margin_raw, "initial_margin_per_unit")
        margin_required = item.get("margin_required", False)
        if not isinstance(margin_required, bool):
            raise ValueError("margin_required must be a boolean")
        if margin_per_unit is not None:
            if margin_per_unit <= 0:
                raise ValueError("initial_margin_per_unit must be positive")
            if available_margin is None:
                raise ValueError("available_margin_amount is required when a candidate supplies initial_margin_per_unit")
        if margin_required and margin_per_unit is None:
            raise ValueError("initial_margin_per_unit is required when margin_required is true")
        if margin_required and available_margin is None:
            raise ValueError("available_margin_amount is required when margin_required is true")
        if require_margin_metadata and margin_per_unit is None:
            raise ValueError("initial_margin_per_unit is required for every candidate when require_margin_metadata is true")
        exposure_group_raw = item.get("exposure_group")
        if exposure_group_raw is not None and not isinstance(exposure_group_raw, str):
            raise ValueError("exposure_group must be text")
        exposure_group = None if exposure_group_raw is None else _normalize_exposure_group(exposure_group_raw)
        if exposure_group is not None and len(exposure_group) > 64:
            raise ValueError("exposure_group must be at most 64 characters")
        if max_group_exposure_pct is not None and not exposure_group:
            raise ValueError("Every candidate requires exposure_group when max_group_exposure_percent is set")
        if max_group_exposure_pct is not None and exposure_group not in existing_group_exposure:
            raise ValueError("existing_group_exposure_amounts must explicitly include every candidate exposure_group, including groups with zero existing exposure")
        candidate_cap = item.get("max_position_percent")
        # model_dump() includes optional fields as None; treat None as omitted.
        candidate_position_pct = _number(
            max_position_pct if candidate_cap is None else candidate_cap,
            "Candidate max_position_percent",
        )
        if not 0 < candidate_position_pct <= 100:
            raise ValueError("Candidate max_position_percent must be in (0, 100]")
        candidate_risk_cap = item.get("max_risk_percent")
        candidate_risk_pct = None if candidate_risk_cap is None else _number(candidate_risk_cap, "Candidate max_risk_percent")
        if candidate_risk_pct is not None and not 0 < candidate_risk_pct <= 10:
            raise ValueError("Candidate max_risk_percent must be in (0, 10]")
        observed_spread_raw = item.get("observed_spread_bps")
        max_spread_raw = item.get("max_spread_bps")
        observed_spread = None if observed_spread_raw is None else _number(observed_spread_raw, "observed_spread_bps")
        max_spread = None if max_spread_raw is None else _number(max_spread_raw, "max_spread_bps")
        if observed_spread is not None and observed_spread < 0:
            raise ValueError("observed_spread_bps must be non-negative")
        if max_spread is not None and max_spread <= 0:
            raise ValueError("max_spread_bps must be positive")
        if (observed_spread is None) != (max_spread is None):
            raise ValueError("observed_spread_bps and max_spread_bps must be supplied together")
        edge = _number(item.get("expected_edge_bps"), "expected_edge_bps")
        costs = _number(item.get("estimated_cost_bps", 0), "estimated_cost_bps")
        stop_execution_cost_bps = _number(
            item.get("stop_execution_cost_bps", 0), "stop_execution_cost_bps"
        )
        if not 0 <= stop_execution_cost_bps <= 10000:
            raise ValueError("stop_execution_cost_bps must be in [0, 10000]")
        confidence = _number(item.get("confidence", 0), "confidence")
        data_status = str(item.get("data_status", "VALID")).strip().upper()
        # Unknown provider/client labels must never be echoed as trusted statuses.
        if data_status not in {"VALID", "STALE", "MISSING", "UNAVAILABLE"}:
            data_status = "UNAVAILABLE"
        observed_at = item.get("observed_at")
        if require_freshness_metadata and observed_at is None:
            raise ValueError("observed_at is required for every candidate when require_freshness_metadata is true")
        max_data_age_seconds = _number(item.get("max_data_age_seconds", 300), "max_data_age_seconds")
        if max_data_age_seconds <= 0 or max_data_age_seconds > 86400:
            raise ValueError("max_data_age_seconds must be in (0, 86400]")
        if observed_at is not None:
            if not isinstance(observed_at, str) or not observed_at.strip():
                raise ValueError("observed_at must be a timezone-aware ISO-8601 timestamp")
            try:
                observed = datetime.fromisoformat(observed_at.strip().replace("Z", "+00:00"))
            except ValueError:
                raise ValueError("observed_at must be a timezone-aware ISO-8601 timestamp") from None
            if observed.tzinfo is None or observed.utcoffset() is None:
                raise ValueError("observed_at must be a timezone-aware ISO-8601 timestamp")
            age_seconds = (datetime.now(timezone.utc) - observed.astimezone(timezone.utc)).total_seconds()
            if age_seconds < -30:
                data_status = "FUTURE_TIMESTAMP"
            elif age_seconds > max_data_age_seconds:
                data_status = "STALE"
        if not symbol or len(symbol) > 24 or entry <= 0 or stop <= 0 or entry == stop:
            raise ValueError("Candidate requires a valid symbol and distinct positive entry/stop prices")
        if side not in {"LONG", "SHORT"}:
            raise ValueError("Candidate side must be LONG or SHORT")
        if (side == "LONG" and stop >= entry) or (side == "SHORT" and stop <= entry):
            raise ValueError("Stop must be below entry for LONG and above entry for SHORT")
        if not 0 < multiplier <= 1_000_000:
            raise ValueError("Candidate multiplier must be in (0, 1000000]")
        if not 0 < quantity_step <= 1_000_000:
            raise ValueError("Candidate quantity_step must be in (0, 1000000]")
        # Allocation responses serialize units to eight decimal places. A
        # finer venue lot increment could therefore be rounded off-grid in
        # the response even though the internal float was on-grid. Fail
        # closed instead of returning a quantity the venue would reject.
        try:
            step_exponent = Decimal(str(quantity_step)).normalize().as_tuple().exponent
        except (InvalidOperation, ValueError):
            raise ValueError("Candidate quantity_step must be a finite decimal") from None
        if step_exponent < -8:
            raise ValueError("Candidate quantity_step precision must not exceed 8 decimal places")
        if tick_size is not None:
            if not 0 < tick_size <= 1_000_000:
                raise ValueError("Candidate tick_size must be in (0, 1000000]")
            # Compare decimal representations rather than a relative tolerance
            # on the tick count. A relative tolerance grows with price and can
            # accept materially off-tick prices for high-notional instruments.
            decimal_tick = Decimal(str(tick_size))
            for price_name, price in (("entry_price", entry), ("stop_price", stop)):
                if not _decimal_multiple(Decimal(str(price)), decimal_tick):
                    raise ValueError(f"Candidate {price_name} must align to tick_size")
        if symbol in seen_symbols:
            raise ValueError(f"Duplicate candidate symbol is not allowed: {symbol}")
        seen_symbols.add(symbol)
        if not 0 <= confidence <= 1 or costs < 0 or edge < -10000 or edge > 100000 or costs > 10000:
            raise ValueError("Candidate confidence or edge/cost values are outside supported bounds")
        entry_notional_per_unit = _number(entry * multiplier, "derived entry notional per unit")
        stop_execution_cost_per_unit = _number(
            stop * multiplier * stop_execution_cost_bps / 10000,
            "derived stop execution cost per unit",
        )
        risk_per_unit = _number(
            abs(entry - stop) * multiplier + stop_execution_cost_per_unit,
            "derived stop risk per unit",
        )
        if entry_notional_per_unit <= 0 or risk_per_unit <= 0:
            raise ValueError("Derived entry notional and stop risk per unit must be positive")
        normalized.append({
            "symbol": symbol, "side": side, "entry": entry, "stop": stop,
            "multiplier": multiplier, "quantity_step": quantity_step, "tick_size": tick_size,
            "max_position_percent": min(max_position_pct, candidate_position_pct),
            "exposure_group": exposure_group,
            "max_risk_percent": candidate_risk_pct,
            "initial_margin_per_unit": margin_per_unit, "margin_required": margin_required,
            # Reserve an explicit adverse stop-fill cost in the same currency
            # as stop risk. This is separate from expected round-trip costs used
            # for edge ranking; callers must avoid double-counting the same fee.
            "entry_notional_per_unit": entry_notional_per_unit,
            "stop_execution_cost_per_unit": stop_execution_cost_per_unit,
            "risk_per_unit": risk_per_unit,
            "risk_distance_bps": _number(risk_per_unit / entry_notional_per_unit * 10000, "derived stop-risk distance bps"),
            "reward_risk_ratio": _number((edge - costs) / (risk_per_unit / entry_notional_per_unit * 10000), "derived reward-to-risk ratio"),
            "stop_execution_cost_bps": stop_execution_cost_bps,
            "edge": edge - costs, "confidence": confidence, "data_status": data_status,
            "observed_at": observed_at, "max_data_age_seconds": max_data_age_seconds,
            "observed_spread_bps": observed_spread, "max_spread_bps": max_spread,
        })

    normalized.sort(key=lambda x: (-x["edge"], -x["confidence"], x["symbol"]))
    remaining_margin = available_margin
    remaining_group_exposure = (
        {
            key: max(0.0, _number(
                equity * max_group_exposure_pct / 100 - amount,
                "derived remaining group exposure",
            ))
            for key, amount in existing_group_exposure.items()
        }
        if existing_group_exposure is not None else None
    )
    allocations = []
    for item in normalized:
        reason = None
        risk_amount = units = notional = 0.0
        if halted:
            reason = "KILL_SWITCH_OR_DRAWDOWN_LIMIT"
        elif item["data_status"] != "VALID":
            reason = "MARKET_DATA_FRESHNESS_UNVERIFIED" if item["data_status"] == "FUTURE_TIMESTAMP" else "MARKET_DATA_STALE_OR_MISSING"
        elif item["max_spread_bps"] is not None and item["observed_spread_bps"] > item["max_spread_bps"]:
            reason = "SPREAD_EXCEEDS_LIMIT"
        elif item["confidence"] < minimum_confidence:
            reason = "CONFIDENCE_BELOW_MINIMUM"
        elif item["edge"] <= 0:
            reason = "COSTS_OVERWHELM_EXPECTED_EDGE"
        elif item["edge"] <= minimum_net_edge_bps:
            reason = "NET_EDGE_BELOW_MINIMUM"
        elif item["reward_risk_ratio"] < minimum_reward_risk_ratio:
            reason = "REWARD_RISK_BELOW_MINIMUM"
        elif remaining <= 0:
            reason = "PORTFOLIO_RISK_BUDGET_EXHAUSTED"
        else:
            max_notional = min(
                _number(equity * item["max_position_percent"] / 100, "derived position notional cap"),
                remaining_new_notional,
            )
            risk_allowance = remaining
            if item["max_risk_percent"] is not None:
                risk_allowance = min(
                    risk_allowance,
                    _number(equity * item["max_risk_percent"] / 100, "derived candidate risk cap"),
                )
            raw_units = _number(
                min(
                    risk_allowance / item["risk_per_unit"],
                    max_notional / item["entry_notional_per_unit"],
                ),
                "derived raw position quantity",
            )
            if remaining_gross_exposure is not None:
                raw_units = min(raw_units, _number(
                    remaining_gross_exposure / item["entry_notional_per_unit"],
                    "quantity under total-exposure cap",
                ))
            if remaining_group_exposure is not None:
                group_remaining = remaining_group_exposure.get(item["exposure_group"], max(0.0, equity * max_group_exposure_pct / 100))
                raw_units = min(raw_units, _number(
                    group_remaining / item["entry_notional_per_unit"],
                    "quantity under group-exposure cap",
                ))
            if item["initial_margin_per_unit"] is not None:
                raw_units = min(raw_units, _number(
                    remaining_margin / item["initial_margin_per_unit"],
                    "quantity under available-margin cap",
                ))
            step = item["quantity_step"]
            # Round down to a valid venue/instrument quantity increment; never round risk upward.
            step_count = _number(raw_units / step, "derived venue quantity-step count")
            units = _number(floor(step_count) * step, "derived stepped position quantity")
            risk_amount = _number(units * item["risk_per_unit"], "derived allocated stop risk")
            notional = _number(units * item["entry_notional_per_unit"], "derived allocated notional")
            risk_amount = _number(risk_amount, "derived allocated stop risk")
            if units <= 0:
                minimum_step_notional = item["entry"] * item["multiplier"] * step
                if item["initial_margin_per_unit"] is not None and remaining_margin + 1e-9 < item["initial_margin_per_unit"] * step:
                    reason = "AVAILABLE_MARGIN_EXHAUSTED"
                elif remaining_gross_exposure is not None and remaining_gross_exposure + 1e-9 < minimum_step_notional:
                    reason = "AGGREGATE_GROSS_EXPOSURE_CAP_EXHAUSTED"
                elif remaining_group_exposure is not None and remaining_group_exposure.get(item["exposure_group"], max(0.0, equity * max_group_exposure_pct / 100)) + 1e-9 < minimum_step_notional:
                    reason = "GROUP_EXPOSURE_CAP_EXHAUSTED"
                elif remaining_new_notional + 1e-9 < minimum_step_notional:
                    reason = "AGGREGATE_NEW_NOTIONAL_CAP_EXHAUSTED"
                else:
                    reason = "NO_AFFORDABLE_POSITION"
            else:
                remaining -= risk_amount
                remaining_new_notional -= notional
                if remaining_gross_exposure is not None:
                    remaining_gross_exposure -= notional
                if remaining_group_exposure is not None:
                    remaining_group_exposure[item["exposure_group"]] = remaining_group_exposure.get(item["exposure_group"], max(0.0, equity * max_group_exposure_pct / 100)) - notional
                if item["initial_margin_per_unit"] is not None:
                    remaining_margin -= units * item["initial_margin_per_unit"]
        allocations.append({
            "symbol": item["symbol"], "side": item["side"], "exposure_group": item["exposure_group"],
            "decision": "NO_TRADE" if reason else "PAPER_SIZING_CANDIDATE",
            "reason": reason or "WITHIN_SHARED_STOP_RISK_AND_NOTIONAL_CAPS",
            "entry_price": item["entry"], "stop_price": item["stop"],
            "multiplier": item["multiplier"], "quantity_step": item["quantity_step"], "tick_size": item["tick_size"],
            "effective_max_position_percent": item["max_position_percent"],
            "effective_max_risk_percent": item["max_risk_percent"],
            "initial_margin_per_unit": item["initial_margin_per_unit"], "margin_required": item["margin_required"],
            # Preserve calculation precision at the API boundary. Formatting
            # to currency minor units belongs in clients; rounding here can
            # report zero risk/notional for a non-zero allocation.
            "estimated_initial_margin": units * item["initial_margin_per_unit"] if item["initial_margin_per_unit"] is not None else None,
            "risk_per_unit": item["risk_per_unit"],
            "risk_distance_bps": item["risk_distance_bps"],
            "reward_risk_ratio": item["reward_risk_ratio"],
            "minimum_reward_risk_ratio": minimum_reward_risk_ratio,
            "stop_execution_cost_bps": item["stop_execution_cost_bps"],
            "stop_execution_cost_per_unit": item["stop_execution_cost_per_unit"],
            "units": units, "notional": notional,
            "risk_amount": risk_amount,
            "net_expected_edge_bps": round(item["edge"], 4),
            "confidence": item["confidence"], "data_status": item["data_status"],
            "observed_at": item["observed_at"], "max_data_age_seconds": item["max_data_age_seconds"],
            "observed_spread_bps": item["observed_spread_bps"], "max_spread_bps": item["max_spread_bps"],
        })
    allocated = budget - open_risk - remaining
    tradeable_count = sum(
        1 for allocation in allocations
        if allocation["decision"] == "PAPER_SIZING_CANDIDATE"
    )
    # Preserve the legacy allocator status for existing clients, but expose
    # an unambiguous decision summary so an all-abstain batch is not mistaken
    # for a successful allocation merely because the kill switch is inactive.
    decision_summary = (
        "HALTED" if halted else ("READY" if tradeable_count else "NO_TRADE")
    )
    return {
        "status": "HALTED" if halted else "ALLOCATED",
        "decision_summary": decision_summary,
        "tradeable_candidate_count": tradeable_count,
        "live_execution": False,
        "account_equity": equity, "portfolio_risk_budget": round(budget, 2),
        "existing_open_risk": round(open_risk, 2),
        "new_risk_allocated": round(max(0.0, allocated), 2),
        "remaining_risk_budget": round(remaining, 2),
        "max_new_notional_percent": max_new_notional_pct,
        "remaining_new_notional_budget": round(remaining_new_notional, 2),
        "available_margin_budget": available_margin,
        "require_margin_metadata": require_margin_metadata,
        "require_freshness_metadata": require_freshness_metadata,
        "remaining_margin_budget": round(remaining_margin, 2) if remaining_margin is not None else None,
        "max_total_exposure_percent": max_total_exposure_pct,
        "total_exposure_cap": round(total_exposure_cap, 2) if total_exposure_cap is not None else None,
        "existing_exposure_amount": existing_exposure,
        "remaining_gross_exposure_budget": (
            round(remaining_gross_exposure, 2)
            if remaining_gross_exposure is not None else None
        ),
        "max_group_exposure_percent": max_group_exposure_pct,
        "existing_group_exposure_amounts": existing_group_exposure,
        "remaining_group_exposure_budgets": (
            {key: round(value, 2) for key, value in remaining_group_exposure.items()}
            if remaining_group_exposure is not None else None
        ),
        "max_position_percent": max_position_pct,
        "minimum_confidence": minimum_confidence,
        "minimum_net_edge_bps": minimum_net_edge_bps,
        "minimum_reward_risk_ratio": minimum_reward_risk_ratio,
        "max_drawdown_percent": max_drawdown,
        "current_drawdown_percent": current_drawdown,
        "assumptions": [
            "Confidence is a caller-supplied score and is not calibrated as a probability.",
            "Expected edge and estimated costs are caller-supplied estimates, not forecasts.",
            "Market-data status and timestamps are not authenticated provider provenance.",
            "Multipliers, quantity steps, tick sizes and margin estimates are caller-supplied.",
            "Exposure groups are caller-defined buckets, not verified issuer/sector/correlation classifications.",
            "This allocator produces paper-sizing candidates only; it does not submit orders.",
        ],
        "allocations": allocations,
    }
