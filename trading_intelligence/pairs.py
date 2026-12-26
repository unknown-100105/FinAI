"""Leakage-aware, research-only pairs spread diagnostics.

This module deliberately does not claim cointegration, profitability or
execution readiness. OLS parameters are fitted only on the calibration window;
the later holdout window is evaluated with those frozen parameters.
"""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite, log
import warnings
from statistics import mean, stdev
from typing import Any, Mapping, Sequence

from trading_intelligence.engine import TIMEFRAMES

MIN_PAIR_BARS = 60
MIN_CALIBRATION_BARS = 40
MIN_HOLDOUT_BARS = 20
MAX_PAIR_BARS = 500
SUPPORTED_ASSET_CLASSES = {"EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO"}


def _timestamp(value: Any, label: str, index: int) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} candle {index + 1} requires a timezone-aware timestamp.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"{label} candle {index + 1} timestamp must be valid ISO-8601.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{label} candle {index + 1} timestamp must be timezone-aware and include a UTC offset.")
    return parsed.astimezone(timezone.utc)


def _leg_series(leg: Mapping[str, Any], label: str) -> tuple[str, list[datetime], list[float]]:
    symbol = str(leg.get("symbol", "")).strip().upper()
    if not symbol or len(symbol) > 24:
        raise ValueError(f"{label} symbol must contain 1–24 characters.")
    bars = leg.get("bars") or []
    if not MIN_PAIR_BARS <= len(bars) <= MAX_PAIR_BARS:
        raise ValueError(
            f"{label} requires {MIN_PAIR_BARS}–{MAX_PAIR_BARS} chronological candles."
        )
    stamps: list[datetime] = []
    closes: list[float] = []
    previous: datetime | None = None
    for index, bar in enumerate(bars):
        if not isinstance(bar, Mapping):
            raise ValueError(f"{label} candle {index + 1} must be an object.")
        values: dict[str, float] = {}
        for field in ("open", "high", "low", "close", "volume"):
            try:
                value = float(bar[field])
            except (KeyError, TypeError, ValueError):
                raise ValueError(f"{label} candle {index + 1} {field} must be numeric.") from None
            if not isfinite(value):
                raise ValueError(f"{label} candle {index + 1} {field} must be finite.")
            if field == "volume":
                if value < 0:
                    raise ValueError(f"{label} candle {index + 1} volume cannot be negative.")
            elif value <= 0:
                raise ValueError(f"{label} candle {index + 1} prices must be positive.")
            values[field] = value
        if (
            values["high"] < max(values["open"], values["close"])
            or values["low"] > min(values["open"], values["close"])
            or values["high"] < values["low"]
        ):
            raise ValueError(f"{label} candle {index + 1} has an inconsistent OHLC range.")
        stamp = _timestamp(bar.get("timestamp"), label, index)
        if previous is not None and stamp <= previous:
            raise ValueError(f"{label} timestamps must be unique and strictly chronological.")
        stamps.append(stamp)
        closes.append(values["close"])
        previous = stamp
    return symbol, stamps, closes


def _ols(x: Sequence[float], y: Sequence[float]) -> tuple[float, float]:
    if len(x) != len(y) or len(x) < 3:
        raise ValueError("OLS calibration requires paired observations.")
    x_mean, y_mean = mean(x), mean(y)
    denominator = sum((value - x_mean) ** 2 for value in x)
    if denominator <= 1e-12:
        raise ValueError("The calibration leg has insufficient price variation for OLS.")
    beta = sum((left - x_mean) * (right - y_mean) for left, right in zip(x, y)) / denominator
    alpha = y_mean - beta * x_mean
    if not isfinite(alpha) or not isfinite(beta):
        raise ValueError("OLS calibration produced a non-finite parameter.")
    return alpha, beta


def _beta_stability(x: Sequence[float], y: Sequence[float]) -> dict[str, Any]:
    """Compare two chronological OLS fits contained entirely in calibration.

    This split-window sensitivity check is deliberately not called a formal
    structural-break test. It is a conservative warning against fitting one
    hedge ratio across visibly different calibration subperiods.
    """
    split = len(x) // 2
    first_count, second_count = split, len(x) - split
    result: dict[str, Any] = {
        "method": "TWO_CHRONOLOGICAL_CALIBRATION_HALVES",
        "first_window_bars": first_count,
        "second_window_bars": second_count,
        "first_window_beta": None,
        "second_window_beta": None,
        "relative_drift_percent": None,
        "caution_threshold_percent": 25.0,
        "no_trade_threshold_percent": 50.0,
        "sign_changed": None,
        "status": "UNAVAILABLE",
        "formal_structural_break_test": "HAC_ROBUST_FIXED_MIDPOINT_WALD",
    }
    if first_count < 20 or second_count < 20:
        return result
    try:
        _, first_beta = _ols(x[:split], y[:split])
        _, second_beta = _ols(x[split:], y[split:])
    except ValueError:
        return result
    scale = (abs(first_beta) + abs(second_beta)) / 2.0
    drift = abs(second_beta - first_beta) / max(scale, 1e-8) * 100.0
    sign_changed = (
        first_beta == 0.0
        or second_beta == 0.0
        or (first_beta < 0) != (second_beta < 0)
    )
    status = (
        "UNSTABLE" if sign_changed or drift > 50.0
        else "CAUTION" if drift > 25.0
        else "STABLE"
    )
    result.update({
        "first_window_beta": round(first_beta, 8),
        "second_window_beta": round(second_beta, 8),
        "relative_drift_percent": round(drift, 6),
        "sign_changed": sign_changed,
        "status": status,
    })
    return result



def _fixed_split_hac_wald_test(y: Sequence[float], x: Sequence[float]) -> dict[str, Any]:
    """Test a pre-specified midpoint intercept/slope break with Newey-West HAC errors.

    This is a one-break parameter-stability diagnostic on calibration data only.
    It is not a search over break dates or a Bai-Perron/CUSUM procedure.
    """
    sample_bars = len(x)
    split = sample_bars // 2
    result: dict[str, Any] = {
        "method": "HAC_ROBUST_FIXED_MIDPOINT_WALD",
        "status": "UNAVAILABLE",
        "statistic": None,
        "p_value": None,
        "p_value_underflow": False,
        "significance_level": 0.05,
        "sample_bars": sample_bars,
        "break_index": split,
        "break_timestamp": None,
        "maxlags": None,
        "covariance": "NEWEY_WEST_HAC",
        "null_hypothesis": "INTERCEPT_AND_SLOPE_EQUAL_ACROSS_FIXED_CALIBRATION_HALVES",
        "lag_selection": "floor(4*(n/100)^(2/9)), bounded to 1..n//4",
        "implementation": "statsmodels.regression.linear_model.OLS.wald_test",
        "package_version": None,
    }
    if len(y) != sample_bars or sample_bars < MIN_CALIBRATION_BARS:
        result.update({"status": "INVALID", "error_type": "INSUFFICIENT_OR_MISMATCHED_SAMPLE"})
        return result
    try:
        import statsmodels
        from statsmodels.regression.linear_model import OLS
    except Exception as exc:
        result.update({"status": "UNAVAILABLE", "error_type": type(exc).__name__})
        return result
    result["package_version"] = getattr(statsmodels, "__version__", None)
    try:
        x_mean = mean(x)
        centered_x = [value - x_mean for value in x]
        split_indicator = [1.0 if index >= split else 0.0 for index in range(sample_bars)]
        design = [
            [1.0, centered_x[index], split_indicator[index], split_indicator[index] * centered_x[index]]
            for index in range(sample_bars)
        ]
        maxlags = min(
            sample_bars // 4,
            max(1, int(4.0 * (sample_bars / 100.0) ** (2.0 / 9.0))),
        )
        fitted = OLS(list(y), design).fit(
            cov_type="HAC",
            cov_kwds={"maxlags": maxlags},
        )
        test = fitted.wald_test(
            [[0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]],
            use_f=False,
            scalar=True,
        )
        statistic = float(test.statistic)
        p_value = float(test.pvalue)
        if (
            not isfinite(statistic)
            or statistic < 0.0
            or not isfinite(p_value)
            or not 0.0 <= p_value <= 1.0
        ):
            result.update({"status": "INVALID", "error_type": "NON_FINITE_TEST_OUTPUT"})
            return result
        result.update({
            "status": "BREAK_EVIDENCE" if p_value < 0.05 else "NO_BREAK_EVIDENCE",
            "statistic": round(statistic, 8),
            "p_value": p_value,
            "p_value_underflow": p_value == 0.0,
            "maxlags": maxlags,
        })
        return result
    except Exception as exc:
        result.update({"status": "INVALID", "error_type": type(exc).__name__})
        return result



def _engle_granger_test(y: Sequence[float], x: Sequence[float]) -> dict[str, Any]:
    """Run the two-step Engle-Granger residual ADF test on calibration data only.

    statsmodels supplies MacKinnon response-surface p-values/critical values for
    the residual-based test. Missing or numerically invalid inference fails closed.
    """
    base: dict[str, Any] = {
        "method": "ENGLE_GRANGER_TWO_STEP_RESIDUAL_ADF",
        "status": "UNAVAILABLE",
        "statistic": None,
        "p_value": None,
        "critical_values": None,
        "significance_level": 0.05,
        "sample_bars": len(y),
        "deterministic_terms": "CONSTANT_IN_FIRST_STAGE",
        "lag_selection": "AIC",
        "implementation": "statsmodels.tsa.stattools.coint",
        "package_version": None,
        "warnings": [],
        "null_hypothesis": "NO_COINTEGRATION",
    }
    if len(y) != len(x) or len(y) < MIN_CALIBRATION_BARS:
        base["status"] = "INVALID"
        base["error_type"] = "INSUFFICIENT_OR_MISMATCHED_SAMPLE"
        return base
    try:
        import statsmodels
        from statsmodels.tsa.stattools import coint
    except Exception as exc:
        base["status"] = "UNAVAILABLE"
        base["error_type"] = type(exc).__name__
        return base
    base["package_version"] = getattr(statsmodels, "__version__", None)
    try:
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            statistic, p_value, critical = coint(
                y0=list(y),
                y1=list(x),
                trend="c",
                autolag="aic",
            )
        warning_names = [item.category.__name__ for item in captured]
        base["warnings"] = warning_names
        if any("CollinearityWarning" in name for name in warning_names):
            base["status"] = "INVALID"
            base["error_type"] = "NEAR_PERFECT_COLLINEARITY"
            return base
        statistic_value = float(statistic)
        p_value_float = float(p_value)
        critical_values = [float(value) for value in critical]
        if (
            not isfinite(statistic_value)
            or not isfinite(p_value_float)
            or not 0.0 <= p_value_float <= 1.0
            or len(critical_values) != 3
            or not all(isfinite(value) for value in critical_values)
        ):
            base["status"] = "INVALID"
            base["error_type"] = "NON_FINITE_TEST_OUTPUT"
            return base
        base.update({
            "status": "REJECTS_NULL" if p_value_float < 0.05 else "FAILS_TO_REJECT",
            "statistic": round(statistic_value, 8),
            "p_value": round(p_value_float, 8),
            "critical_values": {
                "one_percent": round(critical_values[0], 8),
                "five_percent": round(critical_values[1], 8),
                "ten_percent": round(critical_values[2], 8),
            },
        })
        return base
    except Exception as exc:
        # Numerical/library failures abstain rather than creating a tradable signal.
        base["status"] = "INVALID"
        base["error_type"] = type(exc).__name__
        return base


def _ar1_half_life(residuals: Sequence[float]) -> tuple[float | None, float | None]:
    """Estimate AR(1) persistence with an intercept; return phi and half-life."""
    if len(residuals) < 4:
        return None, None
    lag = list(residuals[:-1])
    following = list(residuals[1:])
    lag_mean, next_mean = mean(lag), mean(following)
    denominator = sum((value - lag_mean) ** 2 for value in lag)
    if denominator <= 1e-12:
        return None, None
    phi = sum(
        (left - lag_mean) * (right - next_mean)
        for left, right in zip(lag, following)
    ) / denominator
    if not isfinite(phi) or abs(phi) >= 1:
        return phi if isfinite(phi) else None, None
    if abs(phi) <= 1e-9:
        return phi, 0.0
    return phi, -log(2.0) / log(abs(phi))


def analyze_pairs(payload: Mapping[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Fit log-price OLS on a calibration window and score a frozen holdout."""
    leg_a = payload.get("leg_a")
    leg_b = payload.get("leg_b")
    if not isinstance(leg_a, Mapping) or not isinstance(leg_b, Mapping):
        raise ValueError("Both leg_a and leg_b objects are required.")
    symbol_a, stamps_a, closes_a = _leg_series(leg_a, "leg_a")
    symbol_b, stamps_b, closes_b = _leg_series(leg_b, "leg_b")
    if symbol_a == symbol_b:
        raise ValueError("Pairs research requires two different symbols.")
    if len(stamps_a) != len(stamps_b) or stamps_a != stamps_b:
        raise ValueError("Pair candles must have identical UTC timestamps and bar counts.")

    timeframe = str(payload.get("timeframe", "1d"))
    if timeframe not in TIMEFRAMES:
        raise ValueError("Unsupported timeframe.")
    interval_seconds, stale_limit_seconds = TIMEFRAMES[timeframe]
    asset_class = str(payload.get("asset_class", "EQUITY")).upper()
    if asset_class not in SUPPORTED_ASSET_CLASSES:
        raise ValueError("Pairs research currently supports cash-like asset classes only.")
    source = str(payload.get("source", "user_provided"))
    if source not in {"user_provided", "synthetic_demo"}:
        raise ValueError("Unsupported data source label.")

    calibration_bars = int(payload.get("calibration_bars", 80))
    entry_z = float(payload.get("entry_z", 2.0))
    exit_z = float(payload.get("exit_z", 0.5))
    fees_bps = float(payload.get("transaction_cost_bps", 5.0))
    slippage_bps = float(payload.get("slippage_bps", 5.0))
    if not MIN_CALIBRATION_BARS <= calibration_bars <= 400:
        raise ValueError("calibration_bars must be between 40 and 400.")
    if len(closes_a) - calibration_bars < MIN_HOLDOUT_BARS:
        raise ValueError("At least 20 holdout candles must remain after calibration.")
    if not 1.5 <= entry_z <= 4.0:
        raise ValueError("entry_z must be between 1.5 and 4.0.")
    if not 0 <= exit_z <= 1.5 or exit_z >= entry_z:
        raise ValueError("exit_z must be between 0 and 1.5 and below entry_z.")
    if not all(isfinite(value) and 0 <= value <= 5000 for value in (fees_bps, slippage_bps)):
        raise ValueError("Per-leg round-trip fees and slippage must be finite and between 0 and 5000 bps.")

    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None or clock.utcoffset() is None:
        raise ValueError("Analysis clock must be timezone-aware.")
    clock = clock.astimezone(timezone.utc)
    last_stamp = stamps_a[-1]
    age_seconds = (clock - last_stamp).total_seconds()
    freshness = "FRESH"
    reasons: list[str] = []
    warnings: list[str] = []
    if age_seconds < -60:
        freshness = "FUTURE"
        reasons.append("FUTURE_DATA")
    elif age_seconds > stale_limit_seconds:
        freshness = "STALE"
        reasons.append("STALE_DATA")

    gaps = sum(
        1 for previous, current in zip(stamps_a, stamps_a[1:])
        if (current - previous).total_seconds() > interval_seconds * 4
    )
    if gaps:
        warnings.append("SYNCHRONIZED_SERIES_CONTAINS_TIME_GAPS")
        reasons.append("IRREGULAR_TIME_INTERVALS")
    if source == "synthetic_demo":
        warnings.append("SYNTHETIC_DATA_IS_NOT_MARKET_EVIDENCE")

    log_a = [log(value) for value in closes_a]
    log_b = [log(value) for value in closes_b]
    train_a = log_a[:calibration_bars]
    train_b = log_b[:calibration_bars]
    alpha, beta = _ols(train_b, train_a)
    beta_stability = _beta_stability(train_b, train_a)
    cointegration = _engle_granger_test(train_a, train_b)
    parameter_stability_test = _fixed_split_hac_wald_test(train_a, train_b)
    parameter_stability_test["break_timestamp"] = stamps_a[calibration_bars // 2].isoformat()
    calibration_residuals = [
        value_a - alpha - beta * value_b
        for value_a, value_b in zip(train_a, train_b)
    ]
    spread_mean = mean(calibration_residuals)
    spread_std = stdev(calibration_residuals)
    if not isfinite(spread_std) or spread_std <= 1e-8:
        raise ValueError("Calibration spread variance is too small for a stable z-score.")
    phi, half_life = _ar1_half_life(calibration_residuals)

    holdout_residuals = [
        value_a - alpha - beta * value_b
        for value_a, value_b in zip(log_a[calibration_bars:], log_b[calibration_bars:])
    ]
    holdout_z = [(value - spread_mean) / spread_std for value in holdout_residuals]
    current_z = holdout_z[-1]
    candidate_direction = (
        "LONG_SPREAD" if current_z <= -entry_z
        else "SHORT_SPREAD" if current_z >= entry_z
        else None
    )

    if beta <= 0:
        reasons.append("HEDGE_RATIO_NOT_POSITIVE")
    if cointegration["status"] != "REJECTS_NULL":
        cointegration_reason = {
            "FAILS_TO_REJECT": "COINTEGRATION_NOT_CONFIRMED",
            "UNAVAILABLE": "COINTEGRATION_TEST_UNAVAILABLE",
            "INVALID": "COINTEGRATION_TEST_INVALID",
        }.get(str(cointegration["status"]), "COINTEGRATION_TEST_INVALID")
        reasons.append(cointegration_reason)
    if beta_stability["status"] in {"UNSTABLE", "UNAVAILABLE"}:
        reasons.append("HEDGE_RATIO_UNSTABLE" if beta_stability["status"] == "UNSTABLE" else "HEDGE_RATIO_STABILITY_UNAVAILABLE")
    elif beta_stability["status"] == "CAUTION":
        warnings.append("HEDGE_RATIO_DRIFT_CAUTION")
    if parameter_stability_test["status"] == "BREAK_EVIDENCE":
        reasons.append("HEDGE_RATIO_BREAK_EVIDENCE")
    elif parameter_stability_test["status"] in {"UNAVAILABLE", "INVALID"}:
        stability_reason = (
            "PARAMETER_STABILITY_TEST_UNAVAILABLE"
            if parameter_stability_test["status"] == "UNAVAILABLE"
            else "PARAMETER_STABILITY_TEST_INVALID"
        )
        reasons.append(stability_reason)
    if phi is None or abs(phi) >= 1:
        reasons.append("SPREAD_NOT_MEAN_REVERTING")
    elif half_life is not None and half_life > len(holdout_z):
        reasons.append("HALF_LIFE_EXCEEDS_HOLDOUT_WINDOW")
    if candidate_direction is None:
        reasons.append("SPREAD_ZSCORE_BELOW_ENTRY")
    if phi is not None and phi < 0 and abs(phi) < 1:
        warnings.append("OSCILLATORY_AR1_RESIDUAL_DYNAMICS")

    # This is a first-order log-spread convergence proxy per gross pair notional,
    # not a forward-return estimate. Both legs incur their own round-trip costs.
    expected_convergence_bps = (
        abs(current_z) * spread_std / (1.0 + abs(beta)) * 10000.0
    )
    pair_round_trip_cost_bps = 2.0 * (fees_bps + slippage_bps)
    if candidate_direction and expected_convergence_bps <= pair_round_trip_cost_bps * 1.25:
        reasons.append("COSTS_OVERWHELM_CONVERGENCE_PROXY")

    recommendation = candidate_direction if not reasons else "NO_TRADE"
    leg_directions = None
    if recommendation == "LONG_SPREAD":
        leg_directions = {"leg_a": "LONG", "leg_b": "SHORT"}
    elif recommendation == "SHORT_SPREAD":
        leg_directions = {"leg_a": "SHORT", "leg_b": "LONG"}

    warnings.append("HAC_WALD_IS_A_SINGLE_PRE_SPECIFIED_MIDPOINT_TEST")
    if parameter_stability_test["status"] == "NO_BREAK_EVIDENCE":
        warnings.append("NO_BREAK_EVIDENCE_DOES_NOT_PROVE_PARAMETER_STABILITY")
    z_changes = [abs(right - left) for left, right in zip(holdout_z, holdout_z[1:])]
    holdout_mean = mean(holdout_z)
    holdout_std = stdev(holdout_z) if len(holdout_z) > 1 else 0.0
    quantity_ratio = beta * closes_a[-1] / closes_b[-1] if beta > 0 else None

    return {
        "status": "RESEARCH_DIAGNOSTIC" if recommendation != "NO_TRADE" else "NO_TRADE",
        "strategy_id": "pairs_statistical_arbitrage",
        "recommendation": recommendation,
        "candidate_direction": candidate_direction,
        "symbols": {"leg_a": symbol_a, "leg_b": symbol_b},
        "asset_class": asset_class,
        "timeframe": timeframe,
        "data_source": "SYNTHETIC_DEMO" if source == "synthetic_demo" else "USER_PROVIDED",
        "live_market_data": False,
        "broker_execution": False,
        "orders_created": False,
        "model": {
            "id": "OLS_LOG_PRICE_SPREAD_AR1_ENGLE_GRANGER_V1",
            "family": "CLASSICAL_STATISTICAL_REGRESSION",
            "parameters_fitted_on": "CALIBRATION_WINDOW_ONLY",
            "formal_cointegration_test": "ENGLE_GRANGER_RESIDUAL_ADF",
            "cointegration": cointegration,
            "p_value": cointegration["p_value"],
            "parameter_stability_test": parameter_stability_test,
            "multivariate_johansen_test": "NOT_PERFORMED",
        },
        "calibration": {
            "bars": calibration_bars,
            "start": stamps_a[0].isoformat(),
            "end": stamps_a[calibration_bars - 1].isoformat(),
            "alpha": round(alpha, 10),
            "hedge_ratio_beta": round(beta, 8),
            "beta_stability": beta_stability,
            "spread_mean": round(spread_mean, 10),
            "spread_standard_deviation": round(spread_std, 10),
            "ar1_phi": round(phi, 8) if phi is not None else None,
            "half_life_bars": round(half_life, 4) if half_life is not None else None,
        },
        "holdout": {
            "bars": len(holdout_z),
            "start": stamps_a[calibration_bars].isoformat(),
            "end": stamps_a[-1].isoformat(),
            "parameters_refit": False,
            "current_spread_zscore": round(current_z, 6),
            "mean_spread_zscore": round(holdout_mean, 6),
            "spread_zscore_standard_deviation": round(holdout_std, 6),
            "threshold_excursions": sum(1 for value in holdout_z if abs(value) >= entry_z),
            "mean_absolute_zscore_change_per_bar": round(mean(z_changes), 6) if z_changes else 0.0,
        },
        "data_quality": {
            "status": freshness,
            "timestamps_aligned": True,
            "bar_count": len(stamps_a),
            "age_seconds": round(age_seconds, 1),
            "freshness_threshold_seconds": stale_limit_seconds,
            "time_gap_count": gaps,
            "warnings": warnings,
        },
        "signal": {
            "entry_z_threshold": entry_z,
            "exit_z_threshold": exit_z,
            "exit_zone_reached": abs(current_z) <= exit_z,
            "candidate_direction": candidate_direction,
            "leg_directions": leg_directions,
            "notional_hedge_ratio_leg_b_to_leg_a": round(beta, 8) if beta > 0 else None,
            "share_quantity_ratio_leg_b_to_leg_a": round(quantity_ratio, 8) if quantity_ratio is not None else None,
            "signal_semantics": "Residual z-score threshold screen; not a probability, forecast or order instruction.",
        },
        "cost_assumptions": {
            "transaction_cost_bps_per_leg_round_trip": fees_bps,
            "slippage_bps_per_leg_round_trip": slippage_bps,
            "estimated_pair_round_trip_cost_bps": round(pair_round_trip_cost_bps, 6),
            "convergence_proxy_bps_per_gross_pair_notional": round(expected_convergence_bps, 6),
            "proxy_is_forward_forecast": False,
            "requires_cost_buffer_multiple": 1.25,
        },
        "no_trade_reasons": list(dict.fromkeys(reasons)),
        "warnings": warnings,
        "disclaimer": (
            "Research-only OLS residual diagnostic with a calibration-only Engle-Granger "
            "residual ADF gate. A p-value below 0.05 is sample evidence against the no-cointegration "
            "null, not proof of a stable or profitable economic relationship. The test is bivariate, "
            "single-pair and unadjusted for pair-universe multiple testing; Johansen is not performed. "
            "The fixed-midpoint HAC Wald test is an approximate one-break parameter-stability test, not a search over unknown break dates; "
            "a p-value above 0.05 does not prove stability. The split-window beta drift remains a separate sensitivity check. "
            "The AR(1) half-life and convergence proxy are sample-dependent diagnostics, not expected returns. Borrow, locate, margin, funding, taxes, market impact, legging risk, "
            "venue rules and execution are not modeled. No orders are created."
        ),
    }
