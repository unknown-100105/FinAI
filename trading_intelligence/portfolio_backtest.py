"""Equal-capital multi-instrument backtests built from the single-instrument engine.

This first portfolio mode uses fixed equal-weight sleeves. It aggregates a common
capital base, but deliberately does not pool cash, rebalance between sleeves,
or model cross-asset correlation/margin. Those boundaries are returned explicitly.
"""
from __future__ import annotations

from math import isfinite
from statistics import mean
from typing import Any, Mapping

from trading_intelligence.backtest import STRATEGIES, run_backtest

MAX_INSTRUMENTS = 8
MAX_BARS_PER_INSTRUMENT = 2000
MAX_TOTAL_BARS = 8000
SUPPORTED_ASSET_CLASSES = {"EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO"}


def _round(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


def _allocate_equal_capital(total: float, count: int) -> list[float]:
    """Allocate cents deterministically and assign any rounding remainder last."""
    if total < count * 0.01:
        raise ValueError("Initial capital must allocate at least ₹0.01 to every instrument.")
    allocation = round(total / count, 2)
    result = [allocation for _ in range(count - 1)]
    result.append(round(total - sum(result), 2))
    if any(value <= 0 for value in result) or round(sum(result), 2) != round(total, 2):
        raise ValueError("Initial capital cannot be split into positive cent-denominated sleeves.")
    return result


def run_portfolio_backtest(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Aggregate synchronized single-instrument backtests into fixed equal sleeves."""
    instruments = payload.get("instruments")
    if not isinstance(instruments, list) or not 2 <= len(instruments) <= MAX_INSTRUMENTS:
        raise ValueError(f"Provide between 2 and {MAX_INSTRUMENTS} portfolio instruments.")

    strategy = str(payload.get("strategy", ""))
    if strategy not in STRATEGIES:
        raise ValueError("Unsupported strategy.")

    capital = round(float(payload.get("initial_capital", 100000)), 2)
    risk = float(payload.get("risk_percent", 1))
    cap = float(payload.get("max_position_percent", 20))
    fees = float(payload.get("transaction_cost_bps", 10))
    slippage = float(payload.get("slippage_bps", 15))
    if not all(isfinite(value) for value in (capital, risk, cap, fees, slippage)):
        raise ValueError("Portfolio backtest settings must be finite numeric values.")
    if not 0 < capital <= 1e12:
        raise ValueError("Initial capital must be between 0 and 1e12.")
    if not 0 < risk <= 2:
        raise ValueError("Risk percent must be greater than 0 and at most 2.")
    if not 0 < cap <= 100:
        raise ValueError("Maximum position percent must be between 0 and 100.")
    if not 0 <= fees <= 5000 or not 0 <= slippage <= 5000:
        raise ValueError("Fees and slippage must be between 0 and 5000 basis points.")

    normalized_symbols: set[str] = set()
    total_bars = 0
    for index, instrument in enumerate(instruments, start=1):
        if not isinstance(instrument, Mapping):
            raise ValueError(f"Instrument {index} must be an object.")
        symbol = str(instrument.get("symbol", "")).strip().upper()
        if not symbol or len(symbol) > 24:
            raise ValueError(f"Instrument {index}: symbol must contain 1–24 characters.")
        if symbol in normalized_symbols:
            raise ValueError("Portfolio instrument symbols must be unique (case-insensitive).")
        normalized_symbols.add(symbol)
        asset_class = str(instrument.get("asset_class", "EQUITY")).upper()
        if asset_class not in SUPPORTED_ASSET_CLASSES:
            raise ValueError(
                f"{symbol}: {asset_class} is not supported by the OHLC portfolio backtester; "
                "futures and options require contract-specific engines."
            )
        bars = instrument.get("bars")
        if not isinstance(bars, list) or not 50 <= len(bars) <= MAX_BARS_PER_INSTRUMENT:
            raise ValueError(
                f"{symbol}: provide between 50 and {MAX_BARS_PER_INSTRUMENT} candles."
            )
        total_bars += len(bars)

    if total_bars > MAX_TOTAL_BARS:
        raise ValueError(f"Portfolio backtest accepts at most {MAX_TOTAL_BARS} total candles.")

    allocations = _allocate_equal_capital(capital, len(instruments))
    sleeve_results: list[tuple[Mapping[str, Any], dict[str, Any], float]] = []
    for instrument, sleeve_capital in zip(instruments, allocations):
        symbol = str(instrument["symbol"]).strip().upper()
        asset_class = str(instrument.get("asset_class", "EQUITY")).upper()
        result = run_backtest({
            "symbol": symbol,
            "asset_class": asset_class,
            "timeframe": payload.get("timeframe", "1d"),
            "source": payload.get("source", "user_provided"),
            "strategy": strategy,
            "initial_capital": sleeve_capital,
            "risk_percent": risk,
            "max_position_percent": cap,
            "transaction_cost_bps": fees,
            "slippage_bps": slippage,
            "bars": instrument["bars"],
        })
        sleeve_results.append((instrument, result, sleeve_capital))

    reference_timestamps = [
        point["timestamp"] for point in sleeve_results[0][1]["equity_curve"]
    ]
    for instrument, result, _ in sleeve_results[1:]:
        timestamps = [point["timestamp"] for point in result["equity_curve"]]
        if timestamps != reference_timestamps:
            symbol = str(instrument["symbol"]).strip().upper()
            raise ValueError(
                f"{symbol}: all instruments must have identical chronological timestamps; "
                "align market sessions before portfolio backtesting."
            )

    equity_curve = []
    peak = capital
    max_drawdown = 0.0
    for index, timestamp in enumerate(reference_timestamps):
        equity = round(
            sum(result["equity_curve"][index]["equity"] for _, result, _ in sleeve_results),
            2,
        )
        peak = max(peak, equity)
        if peak > 0:
            max_drawdown = max(max_drawdown, (peak - equity) / peak * 100.0)
        equity_curve.append({"timestamp": timestamp, "equity": equity})

    trades: list[dict[str, Any]] = []
    per_instrument = []
    net_pnl = gross_profit = gross_loss = total_costs = 0.0
    trade_count = winning_trades = losing_trades = 0
    exposure_values = []
    buy_hold_returns = []
    holding_periods = []

    for instrument, result, sleeve_capital in sleeve_results:
        symbol = str(instrument["symbol"]).strip().upper()
        asset_class = str(instrument.get("asset_class", "EQUITY")).upper()
        metrics = result["metrics"]
        net_pnl += float(metrics["net_pnl"])
        gross_profit += float(metrics["gross_profit"])
        gross_loss += float(metrics["gross_loss"])
        total_costs += float(metrics["total_costs"])
        trade_count += int(metrics["total_trades"])
        exposure_values.append(float(metrics["exposure_percent"]))
        buy_hold_returns.append(float(metrics["buy_hold_return_percent"]))
        for trade in result["trades"]:
            trades.append({**trade, "symbol": symbol, "asset_class": asset_class})
            if float(trade["net_pnl"]) > 0:
                winning_trades += 1
            elif float(trade["net_pnl"]) < 0:
                losing_trades += 1
            holding_periods.append(float(trade["holding_bars"]))
        per_instrument.append({
            "symbol": symbol,
            "asset_class": asset_class,
            "allocation_percent": _round(sleeve_capital / capital * 100.0, 6),
            "allocated_capital": _round(sleeve_capital, 2),
            "ending_equity": _round(result["ending_equity"], 2),
            "metrics": metrics,
        })

    trades.sort(key=lambda trade: (trade["entry_timestamp"], trade["symbol"], trade["exit_timestamp"]))
    ending_equity = equity_curve[-1]["equity"]
    gross_profit_factor = gross_profit / abs(gross_loss) if gross_loss < 0 else None
    metrics = {
        "total_trades": trade_count,
        "winning_trades": winning_trades,
        "losing_trades": losing_trades,
        "win_rate_percent": _round(winning_trades / trade_count * 100.0 if trade_count else 0.0),
        "net_pnl": _round(net_pnl, 2),
        "total_return_percent": _round(net_pnl / capital * 100.0),
        "gross_profit": _round(gross_profit, 2),
        "gross_loss": _round(gross_loss, 2),
        "profit_factor": _round(gross_profit_factor) if gross_profit_factor is not None else None,
        "expectancy_per_trade": _round(net_pnl / trade_count, 2) if trade_count else 0.0,
        "max_drawdown_percent": _round(max_drawdown),
        "total_costs": _round(total_costs, 2),
        "average_sleeve_exposure_percent": _round(mean(exposure_values)),
        "average_holding_bars": _round(mean(holding_periods), 2) if holding_periods else 0.0,
        "equal_weight_buy_hold_return_percent": _round(mean(buy_hold_returns)),
    }

    return {
        "status": "PORTFOLIO_BACKTESTED_RESEARCH",
        "strategy": strategy,
        "timeframe": payload.get("timeframe", "1d"),
        "data_source": "SYNTHETIC_DEMO" if payload.get("source") == "synthetic_demo" else "USER_PROVIDED",
        "instrument_count": len(instruments),
        "bar_count_per_instrument": len(reference_timestamps),
        "total_input_bars": total_bars,
        "initial_capital": _round(capital, 2),
        "ending_equity": _round(ending_equity, 2),
        "per_instrument": per_instrument,
        "metrics": metrics,
        "trades": trades,
        "equity_curve": equity_curve,
        "allocation_method": "EQUAL_FIXED_CAPITAL_SLEEVES",
        "methodology": (
            "Initial capital is split into equal, fixed instrument sleeves; the final sleeve receives any "
            "cent-rounding remainder. Portfolio equity is the sum of synchronized sleeve equity curves. "
            "Sleeves are not rebalanced and cannot transfer unused cash to another instrument."
        ),
        "assumptions": [
            "All instruments use the same strategy, timeframe and identical UTC-normalized timestamp grid.",
            "Each instrument receives an equal fixed capital sleeve; per-sleeve risk and position caps are applied independently.",
            "Signals are evaluated at candle close and fills occur no earlier than the next candle open.",
            "Stop/target ambiguity, fees, slippage and end-of-sample liquidation follow the single-instrument backtest assumptions.",
            "Short trades are directional P/L simulations only; borrow, locate, collateral, margin and forced liquidation are not modeled.",
            "No cross-asset correlation, sector concentration, dynamic cash pooling, portfolio rebalancing, dividends, corporate actions, taxes or market impact are modeled.",
            "Futures and options are excluded until contract multipliers, expiry, settlement, margin and payoff rules are implemented.",
        ],
        "disclaimer": (
            "This is an equal-sleeve research aggregation of supplied historical candles, not a shared-cash execution "
            "simulator or validated portfolio strategy. Results depend on data quality and simplified execution assumptions. "
            "They are not a forecast, investment recommendation or live trading result."
        ),
    }
