"""Rolling-origin out-of-sample evaluation for fixed, rule-based strategies.

Each fold resets capital, uses the immediately preceding 50 bars as indicator warmup,
and trades only from the next out-of-sample bar. This evaluates fixed strategy
rules; it does not fit or tune parameters and is not a guarantee of future results.
"""
from __future__ import annotations

from collections.abc import Sequence
from math import isfinite
from statistics import mean, median, pstdev
from typing import Any, Mapping

from trading_intelligence.backtest import MIN_HISTORY, run_backtest

MIN_TEST_BARS_PER_FOLD = 10
MAX_FOLDS = 5
MAX_WARMUP_BARS = 500


def _parse_timestamp(value: str):
    from datetime import datetime, timezone

    parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Walk-forward timestamps must include a timezone offset.")
    return parsed.astimezone(timezone.utc)


def run_walk_forward(payload: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ValueError("Walk-forward payload must be an object.")
    raw = payload.get("bars")
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes, bytearray)):
        raise ValueError("Walk-forward bars must be a sequence of candle objects.")
    folds = payload.get("folds", 3)
    warmup = payload.get("warmup_bars", MIN_HISTORY)
    if isinstance(folds, bool) or not isinstance(folds, int) or not 2 <= folds <= MAX_FOLDS:
        raise ValueError(f"Folds must be an integer between 2 and {MAX_FOLDS}.")
    if isinstance(warmup, bool) or not isinstance(warmup, int) or not MIN_HISTORY <= warmup <= MAX_WARMUP_BARS:
        raise ValueError(f"Warmup bars must be an integer between {MIN_HISTORY} and {MAX_WARMUP_BARS}.")
    if len(raw) > 2000:
        raise ValueError("Walk-forward accepts at most 2000 candles.")

    # Rolling-origin folds only have meaning when the input is a strictly
    # chronological series. Do not silently sort: sorting can hide upstream
    # timestamp/data-integrity defects and alter the user's intended sequence.
    previous_timestamp = None
    for index, bar in enumerate(raw):
        if not isinstance(bar, Mapping):
            raise ValueError(f"Walk-forward candle at index {index} must be an object.")
        timestamp = bar.get("timestamp")
        if not isinstance(timestamp, str):
            raise ValueError(f"Walk-forward candle at index {index} needs a timestamp string.")
        try:
            parsed_timestamp = _parse_timestamp(timestamp)
        except (AttributeError, TypeError, ValueError, OverflowError):
            raise ValueError(f"Walk-forward candle at index {index} has an invalid timezone-aware timestamp.") from None
        if previous_timestamp is not None and parsed_timestamp <= previous_timestamp:
            raise ValueError("Walk-forward candle timestamps must be strictly increasing with no duplicates.")
        previous_timestamp = parsed_timestamp

    out_of_sample_count = len(raw) - warmup
    if out_of_sample_count < folds * MIN_TEST_BARS_PER_FOLD:
        raise ValueError(
            f"Need at least {folds * MIN_TEST_BARS_PER_FOLD} out-of-sample candles "
            f"after warmup; currently have {out_of_sample_count}."
        )
    fold_size = out_of_sample_count // folds
    raw_capital = payload.get("initial_capital", 100000)
    if isinstance(raw_capital, bool):
        raise ValueError("Initial capital must be numeric, not boolean.")
    try:
        capital = float(raw_capital)
    except (OverflowError, TypeError, ValueError):
        raise ValueError("Initial capital must be a representable finite number.") from None
    if not isfinite(capital) or capital <= 0 or capital > 1e12:
        raise ValueError("Initial capital must be finite, positive and at most 1e12.")

    summaries = []
    returns = []
    net_total = costs_total = gross_wins = gross_losses = 0.0
    trade_total = win_total = 0
    worst_drawdown = 0.0

    for fold_index in range(folds):
        test_start = warmup + fold_index * fold_size
        test_end = len(raw) if fold_index == folds - 1 else test_start + fold_size
        test_bars = raw[test_start:test_end]
        if len(test_bars) < MIN_TEST_BARS_PER_FOLD:
            raise ValueError("Every out-of-sample fold must contain at least 10 candles.")

        # Keep exactly enough preceding bars for the 50-bar indicator warmup.
        history_start = max(0, test_start - MIN_HISTORY)
        segment = raw[history_start:test_end]
        fold_payload = dict(payload)
        fold_payload["bars"] = segment
        fold_payload["source"] = payload.get("source", "user_provided")
        fold_result = run_backtest(fold_payload)
        metrics = fold_result["metrics"]
        # The backtest's 50th candle creates a signal; the next candle is
        # the first permissible OOS fill. Assert this boundary to prevent leakage.
        oos_start = _parse_timestamp(test_bars[0]["timestamp"])
        oos_end = _parse_timestamp(test_bars[-1]["timestamp"])
        oos_trades = [
            trade for trade in fold_result["trades"]
            if _parse_timestamp(trade["entry_timestamp"]) >= oos_start
            and _parse_timestamp(trade["exit_timestamp"]) <= oos_end
        ]
        if len(oos_trades) != metrics["total_trades"]:
            raise ValueError("Backtest trade boundary check failed; fold contained a non-OOS trade.")

        fold_return = float(metrics["total_return_percent"])
        fold_net = float(metrics["net_pnl"])
        fold_costs = float(metrics["total_costs"])
        returns.append(fold_return)
        net_total += fold_net
        costs_total += fold_costs
        trade_total += len(oos_trades)
        win_total += sum(1 for trade in oos_trades if float(trade["net_pnl"]) > 0)
        gross_wins += float(metrics["gross_profit"])
        gross_losses += float(metrics["gross_loss"])
        worst_drawdown = max(worst_drawdown, float(metrics["max_drawdown_percent"]))
        # Use the actual OOS interval for the benchmark, not the warmup.
        # Raw buy-and-hold price return is a transparent comparator, not a
        # tradable benchmark: it excludes benchmark fees, dividends and taxes.
        benchmark = (float(test_bars[-1]["close"]) / float(test_bars[0]["open"]) - 1.0) * 100.0
        excess_return = fold_return - benchmark
        exposure_bars = sum(int(trade["holding_bars"]) for trade in oos_trades)
        oos_exposure = exposure_bars / len(test_bars) * 100.0
        summaries.append({
            "fold": fold_index + 1,
            "warmup_start": segment[0]["timestamp"],
            "test_start": test_bars[0]["timestamp"],
            "test_end": test_bars[-1]["timestamp"],
            "out_of_sample_bars": len(test_bars),
            "trade_count": len(oos_trades),
            "first_trade_entry": oos_trades[0]["entry_timestamp"] if oos_trades else None,
            "last_trade_exit": oos_trades[-1]["exit_timestamp"] if oos_trades else None,
            "net_pnl": round(fold_net, 2),
            "return_percent": round(fold_return, 4),
            "win_rate_percent": metrics["win_rate_percent"],
            "profit_factor": metrics["profit_factor"],
            "max_drawdown_percent": metrics["max_drawdown_percent"],
            "exposure_percent": round(oos_exposure, 4),
            "total_costs": round(fold_costs, 2),
            "buy_hold_price_return_percent": round(benchmark, 4),
            "buy_hold_return_percent": round(benchmark, 4),  # Backward-compatible alias.
            "excess_return_vs_buy_hold_price_percent": round(excess_return, 4),
        })

    denominator = capital * folds  # Independent capital allocation per fold; not compounded.
    fold_median = median(returns)
    excess_returns = [float(fold["excess_return_vs_buy_hold_price_percent"]) for fold in summaries]
    summary = {
        "fold_count": folds,
        "total_trades": trade_total,
        "winning_trades": win_total,
        "net_pnl_sum_independent_folds": round(net_total, 2),
        "aggregate_return_percent_independent_folds": round(net_total / denominator * 100.0, 4),
        "mean_fold_return_percent": round(mean(returns), 4),
        "median_fold_return_percent": round(fold_median, 4),
        "fold_return_stddev_percent": round(pstdev(returns), 4),
        "fold_return_median_abs_deviation_percent": round(median(abs(value - fold_median) for value in returns), 4),
        "fold_downside_rms_percent": round((mean(min(0.0, value) ** 2 for value in returns) ** 0.5), 4),
        "fold_return_range_percent": round(max(returns) - min(returns), 4),
        "positive_fold_rate_percent": round(sum(1 for value in returns if value > 0) / folds * 100.0, 4),
        "negative_fold_count": sum(1 for value in returns if value < 0),
        "negative_fold_rate_percent": round(sum(1 for value in returns if value < 0) / folds * 100.0, 4),
        "worst_fold_return_percent": round(min(returns), 4),
        "mean_excess_return_vs_buy_hold_price_percent": round(mean(excess_returns), 4),
        "median_excess_return_vs_buy_hold_price_percent": round(median(excess_returns), 4),
        "positive_excess_fold_rate_percent": round(
            sum(1 for value in excess_returns if value > 0) / folds * 100.0, 4
        ),
        "worst_fold_max_drawdown_percent": round(worst_drawdown, 4),
        "total_costs_sum_independent_folds": round(costs_total, 2),
        "aggregate_gross_profit": round(gross_wins, 2),
        "aggregate_gross_loss": round(gross_losses, 2),
        "aggregate_profit_factor": round(gross_wins / abs(gross_losses), 4) if gross_losses < 0 else None,
    }
    return {
        "status": "WALK_FORWARD_RESEARCH",
        "symbol": str(payload.get("symbol", "")).strip().upper(),
        "strategy": payload.get("strategy"),
        "asset_class": payload.get("asset_class", "EQUITY"),
        "timeframe": payload.get("timeframe", "1d"),
        "data_source": "SYNTHETIC_DEMO" if payload.get("source") == "synthetic_demo" else "USER_PROVIDED",
        "bar_count": len(raw),
        "initial_capital_per_fold": round(capital, 2),
        "warmup_bars": warmup,
        "folds": summaries,
        "summary": summary,
        "methodology": "Fixed strategy rules; rolling-origin, consecutive out-of-sample folds. Initial warmup sets the first test date, and each fold has a 50-bar indicator warmup. Capital resets per fold; no parameter fitting or tuning is performed.",
        "disclaimer": "Walk-forward results are research diagnostics on supplied candles, not validated performance or forecasts. Costs, data quality, survivorship, corporate actions, liquidity and execution assumptions remain material.",
    }
