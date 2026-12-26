"""Shared-cash, long-only multi-instrument portfolio backtests."""
from __future__ import annotations

from math import floor, isfinite, sqrt
from statistics import mean
from typing import Any, Mapping

from trading_intelligence.backtest import _atr, _exit_signal, _signal, _timestamp, STRATEGIES

MAX_INSTRUMENTS = 8
MAX_BARS_PER_INSTRUMENT = 2000
MAX_TOTAL_BARS = 8000
SUPPORTED_ASSET_CLASSES = {"EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO"}


def _r(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


def _quantity(value: float) -> float:
    return floor(max(0.0, value) * 1_000_000) / 1_000_000


def _correlation(left: list[float], right: list[float]) -> float | None:
    if len(left) != len(right) or len(left) < 2:
        return None
    left_mean = mean(left)
    right_mean = mean(right)
    left_variance = sum((value - left_mean) ** 2 for value in left)
    right_variance = sum((value - right_mean) ** 2 for value in right)
    denominator = sqrt(left_variance * right_variance)
    if denominator <= 1e-15:
        return None
    covariance = sum((a - left_mean) * (b - right_mean) for a, b in zip(left, right))
    return _r(max(-1.0, min(1.0, covariance / denominator)), 4)


def _group_name(value: Any, label: str, symbol: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("%s: %s metadata must be text or null." % (symbol, label))
    normalized = " ".join(value.strip().split()).upper()
    if not normalized:
        return None
    if len(normalized) > 64:
        raise ValueError("%s: %s metadata must be at most 64 characters." % (symbol, label))
    return normalized


def _entry_correlation(
    records: Mapping[str, Mapping[str, Any]], left: str, right: str, index: int, lookback: int
) -> tuple[float | None, int]:
    # A signal is formed at the preceding close and filled at this bar's open.
    # Exclude the current bar's close and every later observation.
    available = max(0, index - 1)
    left_returns = records[left]["returns"]
    right_returns = records[right]["returns"]
    end = min(available, len(left_returns), len(right_returns))
    start = max(0, end - lookback)
    sample_left = left_returns[start:end]
    sample_right = right_returns[start:end]
    if len(sample_left) < 20:
        return None, len(sample_left)
    return _correlation(sample_left, sample_right), len(sample_left)


def run_shared_cash_portfolio_backtest(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Simulate several cash instruments against one unlevered cash account."""
    instruments = payload.get("instruments")
    if not isinstance(instruments, list) or not 2 <= len(instruments) <= MAX_INSTRUMENTS:
        raise ValueError("Provide between 2 and 8 portfolio instruments.")
    strategy = str(payload.get("strategy", ""))
    if strategy not in STRATEGIES:
        raise ValueError("Unsupported strategy.")

    capital = round(float(payload.get("initial_capital", 100000)), 2)
    risk_pct = float(payload.get("risk_percent", 1))
    symbol_cap_pct = float(payload.get("max_position_percent", 20))
    portfolio_cap_pct = float(payload.get("max_portfolio_exposure_percent", 100))
    fees_bps = float(payload.get("transaction_cost_bps", 10))
    slippage_bps = float(payload.get("slippage_bps", 15))
    drawdown_guard_pct = float(payload.get("max_drawdown_percent", 0))
    sector_cap_pct = float(payload.get("max_sector_exposure_percent", 100))
    issuer_cap_pct = float(payload.get("max_issuer_exposure_percent", 100))
    correlation_penalty = float(payload.get("correlation_penalty", 0.5))
    raw_lookback = payload.get("correlation_lookback_bars", 60)
    if isinstance(raw_lookback, bool) or not isinstance(raw_lookback, int):
        raise ValueError("Correlation lookback must be an integer between 20 and 252.")
    correlation_lookback = raw_lookback
    if not all(isfinite(x) for x in (capital, risk_pct, symbol_cap_pct, portfolio_cap_pct, fees_bps, slippage_bps, drawdown_guard_pct, sector_cap_pct, issuer_cap_pct, correlation_penalty)):
        raise ValueError("Portfolio backtest settings must be finite numeric values.")
    if not 0 < capital <= 1e12:
        raise ValueError("Initial capital must be between 0 and 1e12.")
    if not 0 < risk_pct <= 2:
        raise ValueError("Risk percent must be greater than 0 and at most 2.")
    if not 0 < symbol_cap_pct <= 100:
        raise ValueError("Maximum position percent must be between 0 and 100.")
    if not 0 < portfolio_cap_pct <= 100:
        raise ValueError("Maximum portfolio exposure percent must be greater than 0 and at most 100.")
    if not 0 <= drawdown_guard_pct <= 100:
        raise ValueError("Maximum drawdown guard must be between 0 and 100 percent.")
    if not 0 < sector_cap_pct <= 100 or not 0 < issuer_cap_pct <= 100:
        raise ValueError("sector and issuer exposure limits must be greater than 0 and at most 100 percent.")
    if not 0 <= correlation_penalty <= 1:
        raise ValueError("Correlation penalty must be between 0 and 1.")
    if not 20 <= correlation_lookback <= 252:
        raise ValueError("Correlation lookback must be between 20 and 252 return observations.")
    if not 0 <= fees_bps <= 5000 or not 0 <= slippage_bps <= 5000:
        raise ValueError("Fees and slippage must be between 0 and 5000 basis points.")

    records: dict[str, dict[str, Any]] = {}
    total_bars = 0
    for n, item in enumerate(instruments, 1):
        if not isinstance(item, Mapping):
            raise ValueError("Instrument %d must be an object." % n)
        symbol = str(item.get("symbol", "")).strip().upper()
        if not symbol or len(symbol) > 24:
            raise ValueError("Instrument %d: symbol must contain 1–24 characters." % n)
        if symbol in records:
            raise ValueError("Portfolio instrument symbols must be unique (case-insensitive).")
        asset_class = str(item.get("asset_class", "EQUITY")).upper()
        sector = _group_name(item.get("sector"), "sector", symbol)
        issuer = _group_name(item.get("issuer"), "issuer", symbol)
        if asset_class not in SUPPORTED_ASSET_CLASSES:
            raise ValueError("%s: %s is not supported; futures and options require contract-specific engines." % (symbol, asset_class))
        raw_bars = item.get("bars")
        if not isinstance(raw_bars, list) or not 50 <= len(raw_bars) <= MAX_BARS_PER_INSTRUMENT:
            raise ValueError("%s: provide between 50 and %d candles." % (symbol, MAX_BARS_PER_INSTRUMENT))
        total_bars += len(raw_bars)
        bars: list[dict[str, float]] = []
        stamps = []
        for index, raw in enumerate(raw_bars):
            if not isinstance(raw, Mapping):
                raise ValueError("%s candle %d must be an object." % (symbol, index + 1))
            row: dict[str, float] = {}
            for key in ("open", "high", "low", "close", "volume"):
                try:
                    value = float(raw[key])
                except (KeyError, TypeError, ValueError):
                    raise ValueError("%s candle %d: %s must be numeric." % (symbol, index + 1, key)) from None
                if not isfinite(value):
                    raise ValueError("%s candle %d: %s must be finite." % (symbol, index + 1, key))
                if (key == "volume" and value < 0) or (key != "volume" and value <= 0):
                    raise ValueError("%s candle %d: invalid %s." % (symbol, index + 1, key))
                row[key] = value
            if row["high"] < max(row["open"], row["close"]) or row["low"] > min(row["open"], row["close"]) or row["high"] < row["low"]:
                raise ValueError("%s candle %d: OHLC range is inconsistent." % (symbol, index + 1))
            bars.append(row)
            stamps.append(_timestamp(raw.get("timestamp"), index))
        if any(stamps[i] <= stamps[i - 1] for i in range(1, len(stamps))):
            raise ValueError("%s candle timestamps must be unique and strictly chronological." % symbol)
        records[symbol] = {
            "symbol": symbol, "asset_class": asset_class, "sector": sector, "issuer": issuer,
            "bars": bars, "stamps": stamps,
            "closes": [bar["close"] for bar in bars],
            "stats": {"gross_pnl": 0.0, "net_pnl": 0.0, "costs": 0.0, "trades": 0,
                      "wins": 0, "losses": 0, "peak_notional": 0.0, "max_exposure_pct": 0.0},
        }
    if total_bars > MAX_TOTAL_BARS:
        raise ValueError("Portfolio backtest accepts at most %d total candles." % MAX_TOTAL_BARS)

    symbols = sorted(records)
    timeline = records[symbols[0]]["stamps"]
    for symbol in symbols[1:]:
        if records[symbol]["stamps"] != timeline:
            raise ValueError("%s: all instruments must have identical chronological timestamps." % symbol)

    # Retrospective Pearson correlations on unadjusted close-to-close simple
    # returns. This diagnostic is not used by the strategy or position sizer.
    return_series = {
        symbol: [
            records[symbol]["closes"][i] / records[symbol]["closes"][i - 1] - 1.0
            for i in range(1, len(timeline))
        ]
        for symbol in symbols
    }
    for symbol in symbols:
        records[symbol]["returns"] = return_series[symbol]
    correlation_matrix = []
    for symbol in symbols:
        correlations = {
            other: _correlation(return_series[symbol], return_series[other])
            for other in symbols
        }
        correlation_matrix.append({"symbol": symbol, "correlations": correlations})

    fee_side = fees_bps / 20000.0
    slip_side = slippage_bps / 20000.0
    cash = capital
    positions: dict[str, dict[str, Any]] = {}
    pending_entries: dict[str, dict[str, Any]] = {}
    pending_exits: set[str] = set()
    trades: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    blocked_count = blocked_shorts = 0
    total_costs = 0.0
    curve: list[dict[str, Any]] = []
    exposure_samples: list[float] = []
    cash_samples: list[float] = []
    hhi_samples: list[float] = []
    sector_exposure_samples: list[float] = []
    issuer_exposure_samples: list[float] = []
    max_sector_exposure_by_group: dict[str, float] = {}
    max_issuer_exposure_by_group: dict[str, float] = {}
    max_open_positions = 0
    intrabar_max_exposure_pct = 0.0
    peak_equity = capital
    kill_switch_active = False
    kill_switch_pending = False
    kill_switch_triggered = False
    kill_switch_trigger_timestamp: str | None = None
    kill_switch_flattened_timestamp: str | None = None
    kill_switch_flattening_method = "NOT_TRIGGERED"
    blocked_entries_after_kill_switch = 0

    def marked_equity(prices: Mapping[str, float]) -> float:
        return cash + sum(p["quantity"] * prices[s] for s, p in positions.items())

    def gross_exposure(prices: Mapping[str, float]) -> float:
        return sum(p["quantity"] * prices[s] for s, p in positions.items())

    def open_risk() -> float:
        return sum(p["quantity"] * p["stop_distance"] for p in positions.values())

    def close_position(symbol: str, index: int, raw_exit: float, reason: str) -> None:
        nonlocal cash, total_costs
        p = positions.get(symbol)
        if p is None:
            return
        fill = raw_exit * (1.0 - slip_side)
        qty = p["quantity"]
        gross = (fill - p["entry_price"]) * qty
        exit_fee = fill * qty * fee_side
        exit_slippage = abs(fill - raw_exit) * qty
        cash += fill * qty - exit_fee
        costs = p["entry_fee"] + exit_fee + p["entry_slippage"] + exit_slippage
        total_costs += exit_fee + exit_slippage
        net = gross - p["entry_fee"] - exit_fee
        trade = {
            "symbol": symbol, "asset_class": records[symbol]["asset_class"],
            "sector": p["sector"], "issuer": p["issuer"], "side": "LONG",
            "correlation_average_positive": _r(p["correlation_average_positive"], 4),
            "correlation_scale_factor": _r(p["correlation_scale_factor"], 4),
            "sector_scale_factor": _r(p["sector_scale_factor"], 4),
            "issuer_scale_factor": _r(p["issuer_scale_factor"], 4),
            "entry_timestamp": p["entry_timestamp"], "exit_timestamp": timeline[index].isoformat(),
            "entry_price": _r(p["entry_price"], 6), "exit_price": _r(fill, 6), "quantity": _r(qty, 6),
            "entry_equity": _r(p["entry_equity"], 2), "entry_notional": _r(p["entry_notional"], 2),
            "position_cap_notional": _r(p["symbol_cap"], 2), "risk_budget": _r(qty * p["stop_distance"], 2),
            "risk_distance": _r(p["stop_distance"], 6), "entry_slippage": _r(p["entry_slippage"], 2),
            "exit_slippage": _r(exit_slippage, 2), "trade_costs": _r(costs, 2),
            "gross_pnl": _r(gross, 2), "entry_fee": _r(p["entry_fee"], 2), "exit_fee": _r(exit_fee, 2),
            "net_pnl": _r(net, 2),
            "return_percent_on_entry_notional": _r(net / p["entry_notional"] * 100.0 if p["entry_notional"] else 0.0),
            "holding_bars": max(1, index - p["entry_index"] + 1), "exit_reason": reason,
        }
        trades.append(trade)
        stats = records[symbol]["stats"]
        stats["gross_pnl"] += gross
        stats["net_pnl"] += net
        stats["costs"] += costs
        stats["trades"] += 1
        if net > 0:
            stats["wins"] += 1
        elif net < 0:
            stats["losses"] += 1
        del positions[symbol]

    for index, timestamp in enumerate(timeline):
        open_prices = {s: records[s]["bars"][index]["open"] for s in symbols}
        if kill_switch_pending:
            for symbol in sorted(list(positions)):
                close_position(symbol, index, open_prices[symbol], "PORTFOLIO_DRAWDOWN_KILL_SWITCH")
            pending_exits.clear()
            kill_switch_pending = False
            kill_switch_flattened_timestamp = timestamp.isoformat()
        else:
            for symbol in sorted(pending_exits):
                close_position(symbol, index, open_prices[symbol], "STRATEGY_EXIT")
            pending_exits.clear()

        due, pending_entries = pending_entries, {}
        if kill_switch_active and due:
            blocked_entries_after_kill_switch += len(due)
            for symbol, signal in due.items():
                blocked_count += 1
                if len(blocked) < 100:
                    blocked.append({"symbol": symbol, "signal_timestamp": signal["signal_timestamp"],
                                    "execution_timestamp": timestamp.isoformat(), "side": "LONG",
                                    "reason": "PORTFOLIO_DRAWDOWN_KILL_SWITCH_ACTIVE"})
            due = {}
        candidates = []
        for symbol in symbols:
            signal = due.get(symbol)
            if signal is None:
                continue
            if signal["side"] < 0:
                blocked_shorts += 1
                blocked_count += 1
                if len(blocked) < 100:
                    blocked.append({"symbol": symbol, "signal_timestamp": signal["signal_timestamp"],
                                    "execution_timestamp": timestamp.isoformat(), "side": "SHORT",
                                    "reason": "SHORT_NOT_SUPPORTED_BY_LONG_ONLY_SHARED_CASH_ENGINE"})
                continue
            entry = open_prices[symbol] * (1.0 + slip_side)
            distance = min(2.0 * signal["atr"], entry)
            if distance > 0:
                candidates.append((symbol, signal, entry, distance))

        if candidates:
            equity_open = max(0.0, marked_equity(open_prices))
            exposure_open = gross_exposure(open_prices)
            risk_remaining = max(0.0, equity_open * risk_pct / 100.0 - open_risk())
            risk_each = risk_remaining / len(candidates)
            base_plans = []
            for symbol, signal, entry, distance in candidates:
                symbol_cap = equity_open * symbol_cap_pct / 100.0
                base_qty = min(risk_each / distance, symbol_cap / entry)
                base_plans.append({"symbol": symbol, "signal": signal, "entry": entry, "distance": distance,
                                   "symbol_cap": symbol_cap, "base_qty": base_qty,
                                   "base_notional": base_qty * entry})

            # Correlation adjustment uses only returns available at the signal
            # close before this next-open fill. Positive correlations are
            # penalized; negative correlations are not rewarded.
            plans = []
            for base in base_plans:
                symbol = base["symbol"]
                peer_weights: list[tuple[float, float]] = []
                peers = []
                for peer, position in positions.items():
                    peers.append((peer, position["quantity"] * open_prices[peer]))
                for other in base_plans:
                    if other["symbol"] != symbol:
                        peers.append((other["symbol"], other["base_notional"]))
                for peer, weight in peers:
                    correlation, _sample_count = _entry_correlation(
                        records, symbol, peer, index, correlation_lookback
                    )
                    if correlation is not None and weight > 0:
                        peer_weights.append((max(0.0, correlation), weight))
                total_peer_weight = sum(weight for _, weight in peer_weights)
                average_positive_correlation = (
                    sum(value * weight for value, weight in peer_weights) / total_peer_weight
                    if total_peer_weight > 0 else 0.0
                )
                correlation_factor = max(0.0, 1.0 - correlation_penalty * average_positive_correlation)
                adjusted_risk_budget = risk_each * correlation_factor
                desired_qty = min(adjusted_risk_budget / base["distance"], base["symbol_cap"] / base["entry"])
                plans.append({
                    **base, "qty": desired_qty, "notional": desired_qty * base["entry"],
                    "risk_budget": adjusted_risk_budget,
                    "correlation_average_positive": average_positive_correlation,
                    "correlation_scale_factor": correlation_factor,
                })

            # Group caps apply to existing marked exposure plus all same-open
            # candidate orders. Unknown sector/issuer metadata is not guessed.
            sector_current: dict[str, float] = {}
            issuer_current: dict[str, float] = {}
            for held_symbol, position in positions.items():
                held_record = records[held_symbol]
                held_value = position["quantity"] * open_prices[held_symbol]
                if held_record["sector"]:
                    sector_current[held_record["sector"]] = sector_current.get(held_record["sector"], 0.0) + held_value
                if held_record["issuer"]:
                    issuer_current[held_record["issuer"]] = issuer_current.get(held_record["issuer"], 0.0) + held_value
            sector_desired: dict[str, float] = {}
            issuer_desired: dict[str, float] = {}
            for plan in plans:
                metadata = records[plan["symbol"]]
                if metadata["sector"]:
                    key = metadata["sector"]
                    sector_desired[key] = sector_desired.get(key, 0.0) + plan["notional"]
                if metadata["issuer"]:
                    key = metadata["issuer"]
                    issuer_desired[key] = issuer_desired.get(key, 0.0) + plan["notional"]
            sector_scales = {
                key: min(1.0, max(0.0, equity_open * sector_cap_pct / 100.0 - sector_current.get(key, 0.0)) / desired)
                for key, desired in sector_desired.items() if desired > 0
            }
            issuer_scales = {
                key: min(1.0, max(0.0, equity_open * issuer_cap_pct / 100.0 - issuer_current.get(key, 0.0)) / desired)
                for key, desired in issuer_desired.items() if desired > 0
            }
            for plan in plans:
                metadata = records[plan["symbol"]]
                sector_factor = sector_scales.get(metadata["sector"], 1.0) if metadata["sector"] else 1.0
                issuer_factor = issuer_scales.get(metadata["issuer"], 1.0) if metadata["issuer"] else 1.0
                concentration_factor = min(sector_factor, issuer_factor)
                plan["sector_scale_factor"] = sector_factor
                plan["issuer_scale_factor"] = issuer_factor
                plan["concentration_scale_factor"] = concentration_factor
                plan["qty"] = _quantity(plan["qty"] * concentration_factor)
                plan["notional"] = plan["qty"] * plan["entry"]

            desired_notional = sum(p["notional"] for p in plans)
            desired_debit = sum(p["notional"] * (1.0 + fee_side) for p in plans)
            exposure_left = max(0.0, equity_open * portfolio_cap_pct / 100.0 - exposure_open)
            factors = [1.0]
            if desired_notional > 0:
                factors.append(exposure_left / desired_notional)
            if desired_debit > 0:
                factors.append(max(0.0, cash) / desired_debit)
            scale = max(0.0, min(factors))
            for plan in plans:
                symbol = plan["symbol"]
                qty = _quantity(plan["qty"] * scale)
                if qty <= 0:
                    blocked_count += 1
                    if len(blocked) < 100:
                        reason = (
                            "SECTOR_CONCENTRATION_CAP" if plan.get("sector_scale_factor", 1.0) <= 0
                            else "ISSUER_CONCENTRATION_CAP" if plan.get("issuer_scale_factor", 1.0) <= 0
                            else "RISK_BUDGET_CASH_OR_EXPOSURE_CAP"
                        )
                        blocked.append({"symbol": symbol, "signal_timestamp": plan["signal"]["signal_timestamp"],
                                        "execution_timestamp": timestamp.isoformat(), "side": "LONG",
                                        "reason": reason})
                    continue
                entry = plan["entry"]
                notional = qty * entry
                entry_fee = notional * fee_side
                entry_slippage = abs(entry - open_prices[symbol]) * qty
                debit = notional + entry_fee
                if debit > cash + 1e-7:
                    blocked_count += 1
                    if len(blocked) < 100:
                        blocked.append({"symbol": symbol, "signal_timestamp": plan["signal"]["signal_timestamp"],
                                        "execution_timestamp": timestamp.isoformat(), "side": "LONG",
                                        "reason": "INSUFFICIENT_SHARED_CASH"})
                    continue
                cash -= debit
                total_costs += entry_fee + entry_slippage
                positions[symbol] = {
                    "entry_price": entry, "quantity": qty, "stop": entry - plan["distance"],
                    "target": entry + 3.0 * plan["signal"]["atr"], "stop_distance": plan["distance"],
                    "entry_timestamp": timestamp.isoformat(), "entry_index": index, "entry_fee": entry_fee,
                    "entry_slippage": entry_slippage, "entry_equity": equity_open,
                    "entry_notional": notional, "symbol_cap": plan["symbol_cap"],
                    "risk_budget": plan["risk_budget"],
                    "sector": records[symbol]["sector"], "issuer": records[symbol]["issuer"],
                    "correlation_average_positive": plan["correlation_average_positive"],
                    "correlation_scale_factor": plan["correlation_scale_factor"],
                    "sector_scale_factor": plan["sector_scale_factor"],
                    "issuer_scale_factor": plan["issuer_scale_factor"],
                }
                records[symbol]["stats"]["peak_notional"] = max(
                    records[symbol]["stats"]["peak_notional"], notional
                )

        # Capture exposure immediately after next-open fills, before intrabar exits.
        execution_equity = marked_equity(open_prices)
        if execution_equity > 0:
            execution_sector_values: dict[str, float] = {}
            execution_issuer_values: dict[str, float] = {}
            for held_symbol, position in positions.items():
                value = position["quantity"] * open_prices[held_symbol]
                held_record = records[held_symbol]
                if held_record["sector"]:
                    group = held_record["sector"]
                    execution_sector_values[group] = execution_sector_values.get(group, 0.0) + value
                if held_record["issuer"]:
                    group = held_record["issuer"]
                    execution_issuer_values[group] = execution_issuer_values.get(group, 0.0) + value
            for group, value in execution_sector_values.items():
                max_sector_exposure_by_group[group] = max(
                    max_sector_exposure_by_group.get(group, 0.0),
                    value / execution_equity * 100.0
                )
            for group, value in execution_issuer_values.items():
                max_issuer_exposure_by_group[group] = max(
                    max_issuer_exposure_by_group.get(group, 0.0),
                    value / execution_equity * 100.0
                )
        execution_exposure = gross_exposure(open_prices)
        execution_exposure_pct = execution_exposure / execution_equity * 100.0 if execution_equity > 0 else 0.0
        intrabar_max_exposure_pct = max(intrabar_max_exposure_pct, execution_exposure_pct)
        max_open_positions = max(max_open_positions, len(positions))
        for symbol, position in positions.items():
            symbol_value = position["quantity"] * open_prices[symbol]
            stats = records[symbol]["stats"]
            stats["peak_notional"] = max(stats["peak_notional"], symbol_value)
            stats["max_exposure_pct"] = max(
                stats["max_exposure_pct"], symbol_value / execution_equity * 100.0 if execution_equity > 0 else 0.0
            )

        for symbol in sorted(list(positions)):
            bar = records[symbol]["bars"][index]
            p = positions[symbol]
            if bar["low"] <= p["stop"]:
                close_position(symbol, index, bar["open"] if bar["open"] <= p["stop"] else p["stop"], "STOP")
            elif bar["high"] >= p["target"]:
                close_position(symbol, index, p["target"], "TARGET")

        close_prices = {s: records[s]["bars"][index]["close"] for s in symbols}
        if not kill_switch_active:
            for symbol in symbols:
                if symbol in positions:
                    if _exit_signal(strategy, 1, records[symbol]["bars"], records[symbol]["closes"], index):
                        pending_exits.add(symbol)
                elif index < len(timeline) - 1:
                    side = _signal(strategy, records[symbol]["bars"], records[symbol]["closes"], index)
                    atr = _atr(records[symbol]["bars"][:index + 1])
                    if side and atr and atr > 0:
                        pending_entries[symbol] = {"side": side, "atr": atr, "signal_timestamp": timestamp.isoformat()}

        equity = marked_equity(close_prices)
        peak_equity = max(peak_equity, equity)
        drawdown_percent = (peak_equity - equity) / peak_equity * 100.0 if peak_equity > 0 else 0.0
        if drawdown_guard_pct > 0 and not kill_switch_active and drawdown_percent >= drawdown_guard_pct:
            kill_switch_active = True
            kill_switch_triggered = True
            kill_switch_trigger_timestamp = timestamp.isoformat()
            for symbol, signal in pending_entries.items():
                blocked_entries_after_kill_switch += 1
                blocked_count += 1
                if len(blocked) < 100:
                    blocked.append({"symbol": symbol, "signal_timestamp": signal["signal_timestamp"],
                                    "execution_timestamp": timestamp.isoformat(), "side": "LONG",
                                    "reason": "PORTFOLIO_DRAWDOWN_KILL_SWITCH_TRIGGERED"})
            pending_entries.clear()
            pending_exits.clear()
            if positions and index < len(timeline) - 1:
                kill_switch_pending = True
                kill_switch_flattening_method = "NEXT_AVAILABLE_BAR_OPEN"
            elif positions:
                kill_switch_flattened_timestamp = timestamp.isoformat()
                kill_switch_flattening_method = "FINAL_BAR_CLOSE"
            else:
                kill_switch_flattened_timestamp = timestamp.isoformat()
                kill_switch_flattening_method = "NO_OPEN_POSITIONS"
        exposure = gross_exposure(close_prices)
        exposure_pct = exposure / equity * 100.0 if equity > 0 else 0.0
        cash_pct = cash / equity * 100.0 if equity > 0 else 0.0
        weights = [
            positions[s]["quantity"] * close_prices[s] / exposure
            for s in positions
        ] if exposure > 0 else []
        concentration_hhi = sum(weight * weight for weight in weights) if weights else 0.0
        sector_values: dict[str, float] = {}
        issuer_values: dict[str, float] = {}
        for held_symbol, position in positions.items():
            value = position["quantity"] * close_prices[held_symbol]
            sector = records[held_symbol]["sector"]
            issuer = records[held_symbol]["issuer"]
            if sector:
                sector_values[sector] = sector_values.get(sector, 0.0) + value
            if issuer:
                issuer_values[issuer] = issuer_values.get(issuer, 0.0) + value
        sector_percentages = {key: value / equity * 100.0 for key, value in sector_values.items()} if equity > 0 else {}
        issuer_percentages = {key: value / equity * 100.0 for key, value in issuer_values.items()} if equity > 0 else {}
        max_sector_pct = max(sector_percentages.values(), default=0.0)
        max_issuer_pct = max(issuer_percentages.values(), default=0.0)
        sector_exposure_samples.append(max_sector_pct)
        issuer_exposure_samples.append(max_issuer_pct)
        for key, value in sector_percentages.items():
            max_sector_exposure_by_group[key] = max(max_sector_exposure_by_group.get(key, 0.0), value)
        for key, value in issuer_percentages.items():
            max_issuer_exposure_by_group[key] = max(max_issuer_exposure_by_group.get(key, 0.0), value)
        exposure_samples.append(exposure_pct)
        cash_samples.append(cash_pct)
        hhi_samples.append(concentration_hhi)
        max_open_positions = max(max_open_positions, len(positions))
        for symbol, position in positions.items():
            market_value = position["quantity"] * close_prices[symbol]
            stats = records[symbol]["stats"]
            stats["peak_notional"] = max(stats["peak_notional"], market_value)
            stats["max_exposure_pct"] = max(stats["max_exposure_pct"], market_value / equity * 100.0 if equity > 0 else 0.0)
        curve.append({"timestamp": timestamp.isoformat(), "equity": _r(equity, 2),
                      "cash_balance": _r(cash, 2), "gross_exposure": _r(exposure, 2),
                      "gross_exposure_percent": _r(exposure_pct), "open_positions": len(positions),
                      "open_risk_amount": _r(open_risk(), 2),
                      "risk_budget_amount": _r(max(0.0, equity * risk_pct / 100.0), 2),
                      "concentration_hhi": _r(concentration_hhi, 4),
                      "max_sector_exposure_percent": _r(max_sector_pct),
                      "max_issuer_exposure_percent": _r(max_issuer_pct),
                      "drawdown_peak_equity": _r(peak_equity, 2),
                      "drawdown_percent": _r(drawdown_percent),
                      "drawdown_guard_active": kill_switch_active})

    last_index = len(timeline) - 1
    final_exit_reason = ("PORTFOLIO_DRAWDOWN_KILL_SWITCH_END_OF_DATA"
                         if kill_switch_triggered and kill_switch_flattening_method == "FINAL_BAR_CLOSE"
                         else "END_OF_DATA")
    for symbol in sorted(list(positions)):
        close_position(symbol, last_index, records[symbol]["bars"][last_index]["close"], final_exit_reason)
    peak_equity = max(peak_equity, cash)
    final_drawdown_percent = (peak_equity - cash) / peak_equity * 100.0 if peak_equity > 0 else 0.0
    if kill_switch_triggered and kill_switch_flattened_timestamp is None:
        kill_switch_flattened_timestamp = timeline[last_index].isoformat()
    curve[-1].update({"equity": _r(cash, 2), "cash_balance": _r(cash, 2),
                      "gross_exposure": 0.0, "gross_exposure_percent": 0.0,
                      "open_positions": 0, "open_risk_amount": 0.0, "concentration_hhi": 0.0,
                      "max_sector_exposure_percent": 0.0, "max_issuer_exposure_percent": 0.0,
                      "drawdown_peak_equity": _r(peak_equity, 2),
                      "drawdown_percent": _r(final_drawdown_percent),
                      "drawdown_guard_active": kill_switch_active})

    trades.sort(key=lambda t: (t["entry_timestamp"], t["symbol"], t["exit_timestamp"]))
    net_pnl = cash - capital
    gross_profit = sum(t["gross_pnl"] for t in trades if t["gross_pnl"] > 0)
    gross_loss = sum(t["gross_pnl"] for t in trades if t["gross_pnl"] < 0)
    wins = sum(1 for t in trades if t["net_pnl"] > 0)
    losses = sum(1 for t in trades if t["net_pnl"] < 0)
    count = len(trades)
    peak = capital
    max_dd = 0.0
    for point in curve:
        peak = max(peak, point["equity"])
        if peak > 0:
            max_dd = max(max_dd, (peak - point["equity"]) / peak * 100.0)

    benchmark_end = 0.0
    for symbol in symbols:
        record = records[symbol]
        allocation = capital / len(symbols)
        entry = record["bars"][0]["open"] * (1.0 + slip_side)
        qty = _quantity(allocation / (entry * (1.0 + fee_side)))
        entry_fee = qty * entry * fee_side
        exit_price = record["bars"][-1]["close"] * (1.0 - slip_side)
        exit_fee = qty * exit_price * fee_side
        benchmark_end += allocation - qty * entry - entry_fee + qty * exit_price - exit_fee

    per_instrument = []
    for symbol in symbols:
        stats = records[symbol]["stats"]
        symbol_trades = [t for t in trades if t["symbol"] == symbol]
        gp = sum(t["gross_pnl"] for t in symbol_trades if t["gross_pnl"] > 0)
        gl = sum(t["gross_pnl"] for t in symbol_trades if t["gross_pnl"] < 0)
        per_instrument.append({
            "symbol": symbol, "asset_class": records[symbol]["asset_class"],
            "sector": records[symbol]["sector"], "issuer": records[symbol]["issuer"],
            "peak_deployed_notional": _r(stats["peak_notional"], 2),
            "max_exposure_percent": _r(stats["max_exposure_pct"]),
            "realized_net_pnl": _r(stats["net_pnl"], 2), "gross_pnl": _r(stats["gross_pnl"], 2),
            "trade_count": stats["trades"], "winning_trades": stats["wins"], "losing_trades": stats["losses"],
            "win_rate_percent": _r(stats["wins"] / stats["trades"] * 100.0 if stats["trades"] else 0.0),
            "profit_factor": _r(gp / abs(gl)) if gl < 0 else None,
            "total_costs": _r(stats["costs"], 2), "ending_position_value": 0.0,
        })

    metrics = {
        "total_trades": count, "winning_trades": wins, "losing_trades": losses,
        "win_rate_percent": _r(wins / count * 100.0 if count else 0.0),
        "net_pnl": _r(net_pnl, 2), "total_return_percent": _r(net_pnl / capital * 100.0),
        "gross_profit": _r(gross_profit, 2), "gross_loss": _r(gross_loss, 2),
        "profit_factor": _r(gross_profit / abs(gross_loss)) if gross_loss < 0 else None,
        "expectancy_per_trade": _r(net_pnl / count, 2) if count else 0.0,
        "max_drawdown_percent": _r(max_dd), "total_costs": _r(total_costs, 2),
        "average_exposure_percent": _r(mean(exposure_samples)),
        "max_exposure_percent": _r(max(max(exposure_samples), intrabar_max_exposure_pct)),
        "average_cash_percent": _r(mean(cash_samples)),
        "average_concentration_hhi": _r(mean(hhi_samples), 4),
        "max_concentration_hhi": _r(max(hhi_samples), 4),
        "max_single_symbol_exposure_percent": _r(max(
            records[s]["stats"]["max_exposure_pct"] for s in symbols
        )),
        "max_sector_exposure_percent": _r(max(max_sector_exposure_by_group.values(), default=0.0)),
        "max_issuer_exposure_percent": _r(max(max_issuer_exposure_by_group.values(), default=0.0)),
        "max_open_positions": max_open_positions, "blocked_short_signals": blocked_shorts,
        "blocked_entries_count": blocked_count,
        "drawdown_guard_triggered": kill_switch_triggered,
        "blocked_entries_after_drawdown_guard": blocked_entries_after_kill_switch,
        "configured_max_drawdown_percent": _r(drawdown_guard_pct),
        "equal_weight_buy_hold_return_percent": _r((benchmark_end - capital) / capital * 100.0),
    }
    return {
        "status": "SHARED_CASH_PORTFOLIO_BACKTEST_RESEARCH", "strategy": strategy,
        "timeframe": payload.get("timeframe", "1d"),
        "data_source": "SYNTHETIC_DEMO" if payload.get("source") == "synthetic_demo" else "USER_PROVIDED",
        "instrument_count": len(instruments), "bar_count_per_instrument": len(timeline),
        "total_input_bars": total_bars, "initial_capital": _r(capital, 2),
        "ending_equity": _r(cash, 2), "cash_balance": _r(cash, 2),
        "risk_percent": _r(risk_pct), "max_position_percent": _r(symbol_cap_pct),
        "max_portfolio_exposure_percent": _r(portfolio_cap_pct),
        "concentration_limits": {
            "max_sector_exposure_percent": _r(sector_cap_pct),
            "max_issuer_exposure_percent": _r(issuer_cap_pct),
            "observed_max_sector_exposure_percent": _r(max(max_sector_exposure_by_group.values(), default=0.0)),
            "observed_max_issuer_exposure_percent": _r(max(max_issuer_exposure_by_group.values(), default=0.0)),
            "sector_group_maxima": [
                {"sector": key, "max_exposure_percent": _r(value)}
                for key, value in sorted(max_sector_exposure_by_group.items())
            ],
            "issuer_group_maxima": [
                {"issuer": key, "max_exposure_percent": _r(value)}
                for key, value in sorted(max_issuer_exposure_by_group.items())
            ],
            "sector_metadata_coverage": sum(1 for symbol in symbols if records[symbol]["sector"]),
            "issuer_metadata_coverage": sum(1 for symbol in symbols if records[symbol]["issuer"]),
            "metadata_note": "Limits are enforced only where the corresponding sector or issuer metadata is supplied; missing metadata is not inferred.",
        },
        "correlation_allocation": {
            "enabled": correlation_penalty > 0,
            "penalty": _r(correlation_penalty, 4),
            "lookback_bars": correlation_lookback,
            "minimum_observations": 20,
            "cutoff": "PRIOR_CLOSE_ONLY",
            "method": "Candidate risk budget is reduced by penalty times weighted-average positive Pearson correlation with current holdings and simultaneous candidates. Negative correlations are not rewarded; unavailable correlations are ignored.",
        },
        "risk_controls": {
            "status": "TRIGGERED" if kill_switch_triggered else ("ARMED" if drawdown_guard_pct > 0 else "DISABLED"),
            "enabled": drawdown_guard_pct > 0,
            "max_drawdown_percent": _r(drawdown_guard_pct),
            "trigger_timestamp": kill_switch_trigger_timestamp,
            "flattened_timestamp": kill_switch_flattened_timestamp,
            "flattening_method": kill_switch_flattening_method,
            "observation_method": "CLOSE_TO_CLOSE_MARK_TO_MARKET",
            "gap_risk_note": (
                "The threshold is checked only after each candle close. If triggered with open positions, "
                "they are flattened at the next available candle open; gaps, fees and slippage can cause "
                "realized drawdown to exceed the configured threshold."
            ),
        },
        "per_instrument": per_instrument, "metrics": metrics, "trades": trades,
        "blocked_entries": blocked, "equity_curve": curve,
        "correlation_sample_bars": max(0, len(timeline) - 1),
        "correlation_matrix": correlation_matrix,
        "correlation_methodology": (
            "The displayed matrix is Pearson correlation of unadjusted close-to-close simple returns over the full supplied sample and is retrospective only. "
            "Position sizing separately uses rolling correlations from at least 20 returns available strictly before the signal close; "
            "the current entry bar close and future bars are excluded. Dividends, corporate actions and total-return adjustments are not included."
        ),
        "allocation_method": "SHARED_CASH_LONG_ONLY",
        "methodology": (
            "One shared cash balance is used across instruments. Existing open stop-distance risk is deducted from the aggregate portfolio risk budget. "
            "Simultaneous candidate risk budgets start equal and are reduced using prior-close-only positive return correlation; negative correlations are not rewarded. "
            "Sector and issuer caps are applied to existing exposure plus simultaneous candidate orders, then remaining orders are scaled pro-rata to available cash and portfolio gross exposure. "
            "A separate per-symbol notional cap is applied. No leverage or short selling is used."
        ),
        "assumptions": [
            "All instruments use the same strategy, timeframe and identical UTC-normalized timestamp grid.",
            "Signals are evaluated at candle close and entered no earlier than the next candle open.",
            "The aggregate stop-distance risk budget is shared by all open positions; simultaneous new long entries start with equal risk allowances before correlation adjustment.",
            "Correlation adjustment uses only returns available at the preceding signal close, applies a configurable penalty to positive correlations, and does not reward negative correlations.",
            "max_position_percent is a per-symbol notional cap; max_portfolio_exposure_percent caps aggregate gross long exposure.",
            "Sector and issuer exposure limits are applied only to instruments carrying explicit matching metadata; unknown classifications are not guessed.",
            "When enabled, the portfolio drawdown guard checks close-to-close marked equity, blocks later entries, and queues open-position liquidation for the next available bar open; gap risk can exceed the threshold.",
            "The account is unlevered and long-only. Short signals are blocked and counted rather than borrowing or assuming margin.",
            "Stops and targets include the entry candle; if both are touched, stop is assumed first. Gap-through stops use the open.",
            "Fees and slippage apply on both sides. Fractional quantity is floored to six decimals to avoid overspending shared cash.",
            "Stop gaps can exceed modeled risk. Borrow, margin, funding, taxes, dividends, corporate actions, liquidity and market impact are not modeled.",
            "Futures and options are excluded until contract multipliers, expiry, settlement, margin and payoff rules are implemented.",
        ],
        "disclaimer": (
            "This is a long-only shared-cash research simulation on supplied historical candles, not a live execution "
            "or margin simulator and not a validated portfolio strategy. Stop gaps, liquidity, corporate actions, "
            "data quality and omitted costs can materially change results. It is not a forecast or investment recommendation."
        ),
    }
