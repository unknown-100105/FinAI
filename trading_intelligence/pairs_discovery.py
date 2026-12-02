"""Research-only pair-universe screening with conservative FDR correction."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from math import isfinite
from typing import Any, Mapping

from trading_intelligence.multiple_testing import adjust_p_values
from trading_intelligence.pairs import analyze_pairs

MIN_DISCOVERY_PAIRS = 2
MAX_DISCOVERY_PAIRS = 25
DEFAULT_FALSE_DISCOVERY_RATE = 0.05


def _force_no_trade(result: dict[str, Any], reason: str) -> None:
    reasons = result.setdefault("no_trade_reasons", [])
    if reason not in reasons:
        reasons.append(reason)
    result["recommendation"] = "NO_TRADE"
    result["status"] = "NO_TRADE"
    signal = result.get("signal")
    if isinstance(signal, dict):
        signal["leg_directions"] = None


def discover_pairs(payload: Mapping[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Analyze a predefined pair family and gate candidates with BY FDR."""
    pairs = payload.get("pairs")
    if not isinstance(pairs, list) or not MIN_DISCOVERY_PAIRS <= len(pairs) <= MAX_DISCOVERY_PAIRS:
        raise ValueError(f"Pair discovery requires {MIN_DISCOVERY_PAIRS}–{MAX_DISCOVERY_PAIRS} pairs.")
    raw_q = payload.get("false_discovery_rate", DEFAULT_FALSE_DISCOVERY_RATE)
    if isinstance(raw_q, bool):
        raise ValueError("false_discovery_rate must be numeric.")
    try:
        q_level = float(raw_q)
    except (TypeError, ValueError):
        raise ValueError("false_discovery_rate must be numeric.") from None
    if not isfinite(q_level) or not 0.0 < q_level <= 0.20:
        raise ValueError("false_discovery_rate must be finite, above 0 and no greater than 0.20.")

    seen_pairs: set[tuple[str, str]] = set()
    universe_metadata: set[tuple[str, str, str, int]] = set()
    for index, pair in enumerate(pairs):
        if not isinstance(pair, Mapping):
            raise ValueError(f"Pair {index + 1} must be an object.")
        leg_a, leg_b = pair.get("leg_a"), pair.get("leg_b")
        if not isinstance(leg_a, Mapping) or not isinstance(leg_b, Mapping):
            raise ValueError(f"Pair {index + 1} requires leg_a and leg_b objects.")
        symbol_a = str(leg_a.get("symbol", "")).strip().upper()
        symbol_b = str(leg_b.get("symbol", "")).strip().upper()
        if not symbol_a or not symbol_b or symbol_a == symbol_b:
            raise ValueError(f"Pair {index + 1} requires two distinct non-empty symbols.")
        pair_key = tuple(sorted((symbol_a, symbol_b)))
        if pair_key in seen_pairs:
            raise ValueError(f"Duplicate unordered pair {pair_key[0]}/{pair_key[1]} is not allowed.")
        seen_pairs.add(pair_key)
        universe_metadata.add((
            str(pair.get("asset_class", "EQUITY")).upper(),
            str(pair.get("timeframe", "1d")),
            str(pair.get("source", "user_provided")),
            int(pair.get("calibration_bars", 80)),
        ))
    if len(universe_metadata) != 1:
        raise ValueError("All pairs in a discovery request must share asset_class, timeframe, source and calibration_bars.")
    metadata = next(iter(universe_metadata))
    analysis_clock = now or datetime.now(timezone.utc)
    if analysis_clock.tzinfo is None or analysis_clock.utcoffset() is None:
        raise ValueError("Discovery analysis clock must be timezone-aware.")
    analysis_clock = analysis_clock.astimezone(timezone.utc)
    pair_ids = [list(pair) for pair in sorted(seen_pairs)]
    membership_payload = {
        "schema": "FINAI_PAIRS_UNIVERSE_V1",
        "asset_class": metadata[0],
        "timeframe": metadata[1],
        "source": metadata[2],
        "pairs": pair_ids,
    }
    membership_bytes = json.dumps(
        membership_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    membership_sha256 = sha256(membership_bytes).hexdigest()

    # Pair-family ordering is normalized, but leg direction is retained because
    # OLS(A ~ B) and OLS(B ~ A) are different model specifications.
    canonical_pair_inputs = []
    for pair in pairs:
        canonical_pair = dict(pair)
        canonical_pair["leg_a"] = dict(pair["leg_a"])
        canonical_pair["leg_b"] = dict(pair["leg_b"])
        canonical_pair_inputs.append(canonical_pair)
    canonical_pair_inputs.sort(
        key=lambda item: tuple(sorted((
            str(item["leg_a"].get("symbol", "")).strip().upper(),
            str(item["leg_b"].get("symbol", "")).strip().upper(),
        )))
    )
    request_payload = {
        **membership_payload,
        "false_discovery_rate": q_level,
        "analysis_as_of": analysis_clock.isoformat(),
        "pair_inputs": canonical_pair_inputs,
    }
    try:
        request_bytes = json.dumps(
            request_payload, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError):
        raise ValueError("Pair discovery inputs must be finite JSON-compatible values.") from None
    request_sha256 = sha256(request_bytes).hexdigest()

    results = [analyze_pairs(pair, now=analysis_clock) for pair in pairs]
    tested_positions: list[int] = []
    raw_p_values: list[float] = []
    for index, result in enumerate(results):
        cointegration = result["model"]["cointegration"]
        raw_p = cointegration.get("p_value")
        if (
            cointegration.get("status") in {"REJECTS_NULL", "FAILS_TO_REJECT"}
            and isinstance(raw_p, (int, float))
            and not isinstance(raw_p, bool)
            and isfinite(float(raw_p))
            and 0.0 <= float(raw_p) <= 1.0
        ):
            tested_positions.append(index)
            raw_p_values.append(float(raw_p))

    tested_count = len(raw_p_values)
    # Give every item an explicit unavailable record first; valid tests below
    # replace it with the computed adjustment. This keeps the response total.
    for result in results:
        multiple_testing = {
            "status": "UNAVAILABLE",
            "method": "BENJAMINI_YEKUTIELI",
            "comparison_method": "BENJAMINI_HOCHBERG",
            "family_size": len(results),
            "false_discovery_rate": q_level,
            "raw_p_value": result["model"]["cointegration"].get("p_value"),
            "bh_adjusted_p_value": None,
            "by_adjusted_p_value": None,
            "fdr_significant": False,
            "reason": "INCOMPLETE_OR_INSUFFICIENT_VALID_HYPOTHESES_FOR_FDR",
        }
        result["multiple_testing"] = multiple_testing
        result["model"]["multiple_testing"] = multiple_testing
        result["model"]["cointegration"]["multiple_testing"] = multiple_testing

    family_complete = tested_count == len(results)
    if family_complete and tested_count >= MIN_DISCOVERY_PAIRS:
        bh_adjusted = adjust_p_values(raw_p_values, "BENJAMINI_HOCHBERG")
        by_adjusted = adjust_p_values(raw_p_values, "BENJAMINI_YEKUTIELI")
        for family_index, result_index in enumerate(tested_positions):
            result = results[result_index]
            significant = by_adjusted[family_index] < q_level
            multiple_testing = {
                "status": "APPLIED",
                "method": "BENJAMINI_YEKUTIELI",
                "comparison_method": "BENJAMINI_HOCHBERG",
                "family_size": len(results),
                "false_discovery_rate": q_level,
                "raw_p_value": raw_p_values[family_index],
                "bh_adjusted_p_value": bh_adjusted[family_index],
                "by_adjusted_p_value": by_adjusted[family_index],
                "fdr_significant": significant,
            }
            result["multiple_testing"] = multiple_testing
            result["model"]["multiple_testing"] = multiple_testing
            result["model"]["cointegration"]["multiple_testing"] = multiple_testing
            if not significant:
                _force_no_trade(result, "COINTEGRATION_FDR_NOT_SIGNIFICANT")
    else:
        for result in results:
            _force_no_trade(result, "INCOMPLETE_OR_INSUFFICIENT_VALID_HYPOTHESES_FOR_FDR")

    candidates = sum(1 for result in results if result["recommendation"] != "NO_TRADE")
    fdr_significant_count = sum(1 for result in results if result["multiple_testing"]["fdr_significant"])
    raw_significant_count = sum(1 for value in raw_p_values if value < 0.05)
    return {
        "status": "DISCOVERED" if candidates else "NO_TRADE",
        "strategy_id": "pairs_statistical_arbitrage",
        "correction_method": "BENJAMINI_YEKUTIELI",
        "comparison_method": "BENJAMINI_HOCHBERG",
        "false_discovery_rate": q_level,
        "analysis_as_of": analysis_clock.isoformat(),
        "asset_class": metadata[0],
        "timeframe": metadata[1],
        "data_source": "SYNTHETIC_DEMO" if metadata[2] == "synthetic_demo" else "USER_PROVIDED",
        "universe_manifest": {
            "schema": "FINAI_PAIRS_UNIVERSE_V1",
            "membership_sha256": membership_sha256,
            "request_sha256": request_sha256,
            "pair_ids": pair_ids,
            "pair_count": len(pair_ids),
            "selection_provenance": "USER_SUPPLIED_UNVERIFIED",
            "pre_registration_verified": False,
            "disclaimer": (
                "Digests identify normalized pair membership and the exact submitted analysis inputs. "
                "They do not prove that the universe was registered before outcomes were inspected, "
                "that historical membership is complete, or that the supplied source is authentic."
            ),
        },
        "input_pair_count": len(pairs),
        "family_complete": family_complete,
        "tested_hypothesis_count": tested_count,
        "raw_five_percent_rejections": raw_significant_count,
        "fdr_significant_count": fdr_significant_count,
        "candidate_count": candidates,
        "results": results,
        "live_market_data": False,
        "broker_execution": False,
        "orders_created": False,
        "warnings": [
            "PREDEFINE_THE_PAIR_UNIVERSE_TO_LIMIT_SELECTION_BIAS",
            "BY_IS_CONSERVATIVE_UNDER_ARBITRARY_DEPENDENCE",
            "FDR_CORRECTION_DOES_NOT_FIX_NON_STATIONARITY_OR_MODEL_MISSPECIFICATION",
        ],
        "disclaimer": (
            "Research-only pair discovery. Benjamini–Yekutieli adjusts calibration-sample "
            "p-values conservatively under arbitrary dependence. Specify the pair universe "
            "before inspecting outcomes; correction cannot remove post-hoc selection bias. "
            "A screened pair is not a profitable trade, and no orders or live market data "
            "are produced."
        ),
    }
