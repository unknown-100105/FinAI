"""Leakage-aware, research-only paired spread backtest.

Signals are observed at candle close and filled at the next candle open. The
hedge ratio and spread normalization are frozen from the calibration window.
This is a simplified, simultaneous two-leg research simulation, not a broker
or margin/borrow availability model.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import isfinite, log
from statistics import mean
from typing import Any, Mapping

from trading_intelligence.engine import TIMEFRAMES
from trading_intelligence.pairs import analyze_pairs

YEAR_SECONDS = 365.0 * 24.0 * 60.0 * 60.0


def _utc(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Paired backtest timestamps must be timezone-aware ISO-8601 values.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Paired backtest timestamp must be valid ISO-8601.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Paired backtest timestamps must include a UTC offset.")
    return parsed.astimezone(timezone.utc)


def run_pairs_backtest(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Run a single-pair, fixed-calibration, next-open holdout simulation."""
    leg_a = payload.get("leg_a")
    leg_b = payload.get("leg_b")
    if not isinstance(leg_a, Mapping) or not isinstance(leg_b, Mapping):
        raise ValueError("Both leg_a and leg_b objects are required.")
    bars_a = leg_a.get("bars") or []
    bars_b = leg_b.get("bars") or []
    if not bars_a or not bars_b:
        raise ValueError("Both pair legs require OHLCV candles.")

    # Reuse strict alignment, OHLCV, chronology and calibration validation.
    last_stamp = _utc(bars_a[-1].get("timestamp") if isinstance(bars_a[-1], Mapping) else None)
    diagnostics = analyze_pairs(payload, now=last_stamp)
    quality = diagnostics["data_quality"]
    if quality["time_gap_count"]:
        raise ValueError("Paired backtest requires regular synchronized intervals without large gaps.")

    timeframe = str(payload.get("timeframe", "1d"))
    interval_seconds, _ = TIMEFRAMES[timeframe]
    interval = timedelta(seconds=interval_seconds)
    calibration_bars = int(payload.get("calibration_bars", 80))
    entry_z = float(payload.get("entry_z", 2.0))
    exit_z = float(payload.get("exit_z", 0.5))
    stop_z = float(payload.get("stop_z", 4.0))
    max_holding_bars = int(payload.get("max_holding_bars", 60))
    initial_equity = float(payload.get("initial_equity", 100000.0))
    fees_bps = float(payload.get("transaction_cost_bps", 5.0))
    slippage_bps = float(payload.get("slippage_bps", 5.0))
    borrow_bps = float(payload.get("annual_borrow_rate_bps", 0.0))
    borrow_available = payload.get("short_borrow_available", False)

    if not isfinite(stop_z) or stop_z <= entry_z or stop_z > 8.0:
        raise ValueError("stop_z must be finite, above entry_z and no greater than 8.")
    if not 1 <= max_holding_bars <= 252:
        raise ValueError("max_holding_bars must be between 1 and 252.")
    if not isfinite(initial_equity) or initial_equity <= 0:
        raise ValueError("initial_equity must be finite and positive.")
    if not isfinite(borrow_bps) or not 0 <= borrow_bps <= 50000:
        raise ValueError("annual_borrow_rate_bps must be between 0 and 50000.")
    if not isinstance(borrow_available, bool):
        raise ValueError("short_borrow_available must be a boolean.")

    calibration = diagnostics["calibration"]
    alpha = float(calibration["alpha"])
    beta = float(calibration["hedge_ratio_beta"])
    spread_mean = float(calibration["spread_mean"])
    spread_std = float(calibration["spread_standard_deviation"])
    phi = calibration["ar1_phi"]
    half_life = calibration["half_life_bars"]
    stamps = [_utc(row["timestamp"]) for row in bars_a]
    opens_a = [float(row["open"]) for row in bars_a]
    opens_b = [float(row["open"]) for row in bars_b]
    closes_a = [float(row["close"]) for row in bars_a]
    closes_b = [float(row["close"]) for row in bars_b]
    zscores = [
        (log(closes_a[index]) - alpha - beta * log(closes_b[index]) - spread_mean) / spread_std
        for index in range(calibration_bars, len(bars_a))
    ]

    no_trade_reasons: list[str] = []
    cointegration = diagnostics["model"]["cointegration"]
    if cointegration["status"] != "REJECTS_NULL":
        cointegration_reason = {
            "FAILS_TO_REJECT": "COINTEGRATION_NOT_CONFIRMED",
            "UNAVAILABLE": "COINTEGRATION_TEST_UNAVAILABLE",
            "INVALID": "COINTEGRATION_TEST_INVALID",
        }.get(str(cointegration["status"]), "COINTEGRATION_TEST_INVALID")
        no_trade_reasons.append(cointegration_reason)
    if beta <= 0:
        no_trade_reasons.append("HEDGE_RATIO_NOT_POSITIVE")
    beta_stability = calibration["beta_stability"]["status"]
    if beta_stability in {"UNSTABLE", "UNAVAILABLE"}:
        no_trade_reasons.append("HEDGE_RATIO_UNSTABLE" if beta_stability == "UNSTABLE" else "HEDGE_RATIO_STABILITY_UNAVAILABLE")
    parameter_stability_test = diagnostics["model"]["parameter_stability_test"]
    if parameter_stability_test["status"] == "BREAK_EVIDENCE":
        no_trade_reasons.append("HEDGE_RATIO_BREAK_EVIDENCE")
    elif parameter_stability_test["status"] in {"UNAVAILABLE", "INVALID"}:
        no_trade_reasons.append(
            "PARAMETER_STABILITY_TEST_UNAVAILABLE"
            if parameter_stability_test["status"] == "UNAVAILABLE"
            else "PARAMETER_STABILITY_TEST_INVALID"
        )
    if phi is None or abs(float(phi)) >= 1:
        no_trade_reasons.append("SPREAD_NOT_MEAN_REVERTING")
    elif half_life is not None and float(half_life) > len(zscores):
        no_trade_reasons.append("HALF_LIFE_EXCEEDS_HOLDOUT_WINDOW")
    if not borrow_available:
        no_trade_reasons.append("SHORT_BORROW_NOT_CONFIRMED")

    weight_a = 1.0 / (1.0 + beta) if beta > 0 else 0.0
    weight_b = beta / (1.0 + beta) if beta > 0 else 0.0
    side_fee_rate = fees_bps / 10000.0
    side_slippage_rate = slippage_bps / 10000.0
    annual_borrow_rate = borrow_bps / 10000.0
    realized_equity = initial_equity
    pending: dict[str, Any] | None = None
    position: dict[str, Any] | None = None
    trades: list[dict[str, Any]] = []
    equity_curve: list[dict[str, Any]] = []
    gate_rejections = 0
    exposure_bars = 0

    def mark_pnl(pos: Mapping[str, Any], price_a: float, price_b: float) -> float:
        raw = (
            weight_a * (price_a / float(pos["entry_price_a"]) - 1.0)
            - weight_b * (price_b / float(pos["entry_price_b"]) - 1.0)
        )
        return float(pos["direction_sign"]) * float(pos["notional"]) * raw

    def borrow_cost(pos: Mapping[str, Any], end_time: datetime) -> float:
        elapsed = max(0.0, (end_time - pos["entry_time"]).total_seconds())
        return (
            float(pos["notional"])
            * float(pos["short_weight"])
            * annual_borrow_rate
            * elapsed
            / YEAR_SECONDS
        )

    def settle(
        pos: Mapping[str, Any],
        price_a: float,
        price_b: float,
        exit_time: datetime,
        exit_signal_time: datetime,
        exit_reason: str,
        fill_method: str,
        exit_index: int,
    ) -> dict[str, Any]:
        nonlocal realized_equity
        gross = mark_pnl(pos, price_a, price_b)
        borrow = borrow_cost(pos, exit_time)
        exit_fee = float(pos["notional"]) * side_fee_rate
        exit_slippage = float(pos["notional"]) * side_slippage_rate
        entry_fee = float(pos["entry_fee"])
        entry_slippage = float(pos["entry_slippage"])
        net = gross - borrow - entry_fee - entry_slippage - exit_fee - exit_slippage
        realized_equity += net
        notional = float(pos["notional"])
        return {
            "direction": pos["direction"],
            "entry_signal_time": pos["entry_signal_time"].isoformat(),
            "entry_time": pos["entry_time"].isoformat(),
            "exit_signal_time": exit_signal_time.isoformat(),
            "exit_time": exit_time.isoformat(),
            "entry_fill_method": "NEXT_BAR_OPEN",
            "exit_fill_method": fill_method,
            "entry_zscore": round(float(pos["entry_zscore"]), 6),
            "exit_zscore": round(float(pos["exit_zscore"]), 6) if pos.get("exit_zscore") is not None else None,
            "entry_price_a": round(float(pos["entry_price_a"]), 8),
            "entry_price_b": round(float(pos["entry_price_b"]), 8),
            "exit_price_a": round(price_a, 8),
            "exit_price_b": round(price_b, 8),
            "holding_bars": max(1, exit_index - int(pos["entry_index"])),
            "gross_pnl": round(gross, 2),
            "entry_fees": round(entry_fee, 2),
            "exit_fees": round(exit_fee, 2),
            "entry_slippage": round(entry_slippage, 2),
            "exit_slippage": round(exit_slippage, 2),
            "borrow_cost": round(borrow, 2),
            "net_pnl": round(net, 2),
            "net_return_percent_on_pair_notional": round(net / notional * 100.0, 6) if notional > 0 else 0.0,
            "exit_reason": exit_reason,
        }

    base_gates = {
        "HEDGE_RATIO_NOT_POSITIVE",
        "COINTEGRATION_NOT_CONFIRMED",
        "COINTEGRATION_TEST_UNAVAILABLE",
        "COINTEGRATION_TEST_INVALID",
        "HEDGE_RATIO_UNSTABLE",
        "HEDGE_RATIO_STABILITY_UNAVAILABLE",
        "HEDGE_RATIO_BREAK_EVIDENCE",
        "PARAMETER_STABILITY_TEST_UNAVAILABLE",
        "PARAMETER_STABILITY_TEST_INVALID",
        "SPREAD_NOT_MEAN_REVERTING",
        "HALF_LIFE_EXCEEDS_HOLDOUT_WINDOW",
        "SHORT_BORROW_NOT_CONFIRMED",
    }
    blocked_by_model = bool(base_gates.intersection(no_trade_reasons))

    for index in range(calibration_bars, len(bars_a)):
        stamp = stamps[index]
        closed_this_bar = False

        # Signals from the prior close are filled at this candle's open.
        if pending is not None:
            if pending["kind"] == "ENTRY" and position is None and not blocked_by_model and realized_equity > 0:
                direction = str(pending["direction"])
                short_weight = weight_b if direction == "LONG_SPREAD" else weight_a
                notional = realized_equity
                position = {
                    "direction": direction,
                    "direction_sign": 1.0 if direction == "LONG_SPREAD" else -1.0,
                    "entry_index": index,
                    "entry_time": stamp,
                    "entry_signal_time": pending["signal_time"],
                    "entry_zscore": pending["zscore"],
                    "entry_price_a": opens_a[index],
                    "entry_price_b": opens_b[index],
                    "notional": notional,
                    "short_weight": short_weight,
                    "entry_fee": notional * side_fee_rate,
                    "entry_slippage": notional * side_slippage_rate,
                    "exit_zscore": None,
                }
            elif pending["kind"] == "EXIT" and position is not None:
                position["exit_zscore"] = pending["zscore"]
                trades.append(settle(
                    position, opens_a[index], opens_b[index], stamp,
                    pending["signal_time"], pending["reason"], "NEXT_BAR_OPEN", index,
                ))
                position = None
                closed_this_bar = True
            pending = None

        zscore = zscores[index - calibration_bars]
        close_time = stamp + interval
        if position is not None:
            exposure_bars += 1
            gross_mark = mark_pnl(position, closes_a[index], closes_b[index])
            borrow_mark = borrow_cost(position, close_time)
            marked_equity = (
                realized_equity + gross_mark
                - float(position["entry_fee"])
                - float(position["entry_slippage"])
                - borrow_mark
            )
            holding_bars = index - int(position["entry_index"])
            exit_reason = None
            if abs(zscore) <= exit_z:
                exit_reason = "MEAN_REVERSION_EXIT"
            elif abs(zscore) >= stop_z:
                exit_reason = "SPREAD_STOP_Z"
            elif holding_bars >= max_holding_bars:
                exit_reason = "MAX_HOLDING_PERIOD"

            if index == len(bars_a) - 1:
                position["exit_zscore"] = zscore
                trades.append(settle(
                    position, closes_a[index], closes_b[index], close_time,
                    stamp, "END_OF_SAMPLE_CLOSE", "FINAL_BAR_CLOSE", index,
                ))
                position = None
                marked_equity = realized_equity
            elif exit_reason is not None:
                pending = {
                    "kind": "EXIT",
                    "signal_time": stamp,
                    "zscore": zscore,
                    "reason": exit_reason,
                }
            equity_curve.append({
                "timestamp": close_time.isoformat(),
                "equity": round(marked_equity, 2),
                "zscore": round(zscore, 6),
                "position": position["direction"] if position is not None else "FLAT",
            })
        else:
            equity_curve.append({
                "timestamp": close_time.isoformat(),
                "equity": round(realized_equity, 2),
                "zscore": round(zscore, 6),
                "position": "FLAT",
            })
            if not closed_this_bar and index < len(bars_a) - 1 and not blocked_by_model:
                direction = (
                    "LONG_SPREAD" if zscore <= -entry_z
                    else "SHORT_SPREAD" if zscore >= entry_z
                    else None
                )
                if direction is not None:
                    convergence_proxy_bps = (
                        abs(zscore) * spread_std / (1.0 + abs(beta)) * 10000.0
                    )
                    round_trip_cost_bps = 2.0 * (fees_bps + slippage_bps)
                    if convergence_proxy_bps <= round_trip_cost_bps * 1.25:
                        gate_rejections += 1
                        no_trade_reasons.append("COSTS_OVERWHELM_CONVERGENCE_PROXY")
                    else:
                        pending = {
                            "kind": "ENTRY",
                            "direction": direction,
                            "signal_time": stamp,
                            "zscore": zscore,
                        }

    if not trades and not no_trade_reasons:
        no_trade_reasons.append("NO_ENTRY_SIGNALS")
    final_equity = realized_equity
    equity_values = [float(point["equity"]) for point in equity_curve]
    peak = initial_equity
    max_drawdown = 0.0
    for value in equity_values:
        peak = max(peak, value)
        if peak > 0:
            max_drawdown = max(max_drawdown, (peak - value) / peak * 100.0)

    gross_profit = sum(max(0.0, float(trade["net_pnl"])) for trade in trades)
    gross_loss = sum(min(0.0, float(trade["net_pnl"])) for trade in trades)
    total_fees = sum(float(t["entry_fees"]) + float(t["exit_fees"]) for t in trades)
    total_slippage = sum(float(t["entry_slippage"]) + float(t["exit_slippage"]) for t in trades)
    total_borrow = sum(float(t["borrow_cost"]) for t in trades)
    metrics = {
        "initial_equity": round(initial_equity, 2),
        "final_equity": round(final_equity, 2),
        "net_pnl": round(final_equity - initial_equity, 2),
        "total_return_percent": round((final_equity / initial_equity - 1.0) * 100.0, 6),
        "trade_count": len(trades),
        "win_rate_percent": round(sum(1 for t in trades if float(t["net_pnl"]) > 0) / len(trades) * 100.0, 4) if trades else 0.0,
        "net_profit_factor": round(gross_profit / abs(gross_loss), 6) if gross_loss < 0 else None,
        "max_mark_to_market_drawdown_percent": round(max_drawdown, 6),
        "total_fees": round(total_fees, 2),
        "total_slippage": round(total_slippage, 2),
        "total_borrow_cost": round(total_borrow, 2),
        "average_holding_bars": round(mean([int(t["holding_bars"]) for t in trades]), 4) if trades else 0.0,
        "exposure_percent_of_holdout_bars": round(exposure_bars / len(zscores) * 100.0, 4) if zscores else 0.0,
        "cost_gate_rejections": gate_rejections,
    }
    return {
        "status": "RESEARCH_BACKTEST" if trades else "NO_TRADES",
        "strategy_id": "pairs_statistical_arbitrage",
        "symbols": diagnostics["symbols"],
        "asset_class": diagnostics["asset_class"],
        "timeframe": timeframe,
        "data_source": diagnostics["data_source"],
        "live_market_data": False,
        "broker_execution": False,
        "orders_created": False,
        "model": {
            "id": "OLS_LOG_PRICE_SPREAD_AR1_ENGLE_GRANGER_FIXED_HOLDOUT_V1",
            "family": "CLASSICAL_STATISTICAL_REGRESSION",
            "parameters_fitted_on": "CALIBRATION_WINDOW_ONLY",
            "parameters_refit_during_holdout": False,
            "formal_cointegration_test": diagnostics["model"]["formal_cointegration_test"],
            "cointegration": cointegration,
            "p_value": cointegration["p_value"],
            "parameter_stability_test": parameter_stability_test,
            "multivariate_johansen_test": "NOT_PERFORMED",
        },
        "assumptions": {
            "signal_timing": "CANDLE_CLOSE",
            "entry_and_signal_exits": "NEXT_BAR_OPEN",
            "end_of_sample_liquidation": "FINAL_BAR_CLOSE",
            "intrabar_execution": False,
            "simultaneous_two_leg_fills_assumed": True,
            "short_borrow_available_assumed": borrow_available,
            "annual_short_borrow_rate_bps": borrow_bps,
            "costs_per_side_bps_of_gross_pair_notional": {
                "fees": fees_bps,
                "slippage": slippage_bps,
            },
            "gross_pair_notional_per_entry": "Current research equity; one pair at a time",
            "margin_and_collateral_modeled": False,
            "market_impact_and_legging_risk_modeled": False,
        },
        "calibration": {
            "bars": calibration_bars,
            "alpha": round(alpha, 10),
            "hedge_ratio_beta": round(beta, 8),
            "beta_stability": calibration["beta_stability"],
            "parameter_stability_test": parameter_stability_test,
            "spread_mean": round(spread_mean, 10),
            "spread_standard_deviation": round(spread_std, 10),
            "ar1_phi": round(float(phi), 8) if phi is not None else None,
            "half_life_bars": round(float(half_life), 4) if half_life is not None else None,
        },
        "holdout": {
            "bars": len(zscores),
            "start": stamps[calibration_bars].isoformat(),
            "end": stamps[-1].isoformat(),
            "parameters_refit": False,
        },
        "metrics": metrics,
        "trades": trades,
        "equity_curve": equity_curve,
        "no_trade_reasons": list(dict.fromkeys(no_trade_reasons)),
        "disclaimer": (
            "Research-only fixed-hedge-ratio paired simulation on caller-supplied candles. "
            "Signals use close data and fill at the next open; final open positions are "
            "liquidated at the final close. Both legs are assumed to fill simultaneously. "
            "Short borrow availability is a user assumption, not a locate. The fixed-midpoint HAC Wald "
            "parameter-stability test is approximate and does not search unknown break dates. Margin, collateral, "
            "financing beyond the supplied borrow rate, taxes, dividends, corporate actions, "
            "market impact, venue rules and legging risk are not modeled. No orders are created."
        ),
    }
