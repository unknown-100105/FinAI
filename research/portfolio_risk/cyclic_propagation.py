"""Bounded fixed-point stress propagation on user-defined cyclic networks.

Research-only sensitivity analysis. Graph structure and coefficients are assumed,
not discovered or calibrated. Convergence is guaranteed by a conservative inbound
weight bound (the infinity-norm contraction condition).
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any
import argparse
import json
from pathlib import Path

MAX_NODES = 100
MAX_EDGES = 500
MAX_ID_LENGTH = 80
MAX_VALUE = Decimal("1000000000000")
MAX_SHOCK = Decimal("100")
MAX_INBOUND_PERCENT = Decimal("90")
DEFAULT_TOLERANCE = Decimal("0.000001")


def _decimal(value: Any, label: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError, OverflowError):
        raise ValueError(f"{label} must be finite numeric input.") from None
    if not number.is_finite():
        raise ValueError(f"{label} must be finite numeric input.")
    return number


def _clamp(value: Decimal) -> Decimal:
    return max(-MAX_SHOCK, min(MAX_SHOCK, value))


def run_cyclic_propagation(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    direct_shocks: dict[str, Any],
    scenario_name: str = "Cyclic graph propagation",
    max_iterations: int = 500,
    tolerance_percent: Any = DEFAULT_TOLERANCE,
) -> dict[str, Any]:
    """Solve bounded additive shocks for a directed graph that may contain cycles.

    Iteration is synchronous (each update uses the previous iteration's values).
    To guarantee a contraction under the infinity norm, each node's total incoming
    coefficient must be <= 90%. The clipping function is non-expansive. The
    solver returns only after the maximum absolute change falls within tolerance.
    """
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= MAX_NODES:
        raise ValueError(f"nodes must contain 1 to {MAX_NODES} entries.")
    if not isinstance(edges, list) or len(edges) > MAX_EDGES:
        raise ValueError(f"edges must contain at most {MAX_EDGES} entries.")
    if not isinstance(scenario_name, str) or not scenario_name.strip() or len(scenario_name.strip()) > MAX_ID_LENGTH:
        raise ValueError(f"scenario_name must be 1 to {MAX_ID_LENGTH} characters.")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or not 1 <= max_iterations <= 1000:
        raise ValueError("max_iterations must be an integer between 1 and 1000.")
    tolerance = _decimal(tolerance_percent, "tolerance_percent")
    if tolerance < Decimal("0.000000001") or tolerance > Decimal("0.001"):
        raise ValueError("tolerance_percent must be between 1e-9 and 0.001.")
    if not isinstance(direct_shocks, dict):
        raise ValueError("direct_shocks must be an object.")

    normalized_nodes: dict[str, dict[str, Any]] = {}
    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            raise ValueError(f"nodes[{index}] must be an object.")
        raw_id = node.get("id")
        if not isinstance(raw_id, str) or not raw_id.strip() or len(raw_id.strip()) > MAX_ID_LENGTH:
            raise ValueError(f"nodes[{index}].id must be 1 to {MAX_ID_LENGTH} characters.")
        node_id = raw_id.strip()
        key = node_id.casefold()
        if key in normalized_nodes:
            raise ValueError(f"duplicate node id: {node_id}")
        value = _decimal(node.get("value"), f"nodes[{index}].value")
        if value < 0 or value > MAX_VALUE:
            raise ValueError(f"nodes[{index}].value must be between 0 and {MAX_VALUE}.")
        normalized_nodes[key] = {"id": node_id, "value": value}

    shock_map: dict[str, Decimal] = {}
    for raw_key, raw_value in direct_shocks.items():
        if not isinstance(raw_key, str) or not raw_key.strip() or len(raw_key.strip()) > MAX_ID_LENGTH:
            raise ValueError("direct_shocks keys must be non-empty strings within the id limit.")
        key = raw_key.strip().casefold()
        if key in shock_map:
            raise ValueError(f"duplicate direct shock key ignoring case: {raw_key}")
        value = _decimal(raw_value, f"direct_shocks[{raw_key}]")
        if value < -MAX_SHOCK or value > MAX_SHOCK:
            raise ValueError(f"direct_shocks[{raw_key}] must be between -100 and 100.")
        shock_map[key] = value
    unknown_shocks = set(shock_map) - set(normalized_nodes)
    if unknown_shocks:
        raise ValueError("direct_shocks references unknown node(s): " + ", ".join(sorted(unknown_shocks)))

    incoming: dict[str, list[tuple[str, Decimal, str]]] = {key: [] for key in normalized_nodes}
    edge_pairs: set[tuple[str, str]] = set()
    incoming_sum: dict[str, Decimal] = {key: Decimal("0") for key in normalized_nodes}
    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            raise ValueError(f"edges[{index}] must be an object.")
        source, target = edge.get("source"), edge.get("target")
        if not isinstance(source, str) or not isinstance(target, str):
            raise ValueError(f"edges[{index}] source and target must be strings.")
        source_key, target_key = source.strip().casefold(), target.strip().casefold()
        if source_key not in normalized_nodes or target_key not in normalized_nodes:
            raise ValueError(f"edges[{index}] references an unknown node.")
        if source_key == target_key:
            raise ValueError("self-edges are not allowed.")
        pair = (source_key, target_key)
        if pair in edge_pairs:
            raise ValueError(f"duplicate edge: {source} -> {target}")
        edge_pairs.add(pair)
        coefficient = _decimal(edge.get("transmission_percent"), f"edges[{index}].transmission_percent")
        if coefficient < 0 or coefficient > MAX_SHOCK:
            raise ValueError(f"edges[{index}].transmission_percent must be between 0 and 100.")
        relation = edge.get("relation", "exposure")
        if not isinstance(relation, str) or not relation.strip() or len(relation.strip()) > MAX_ID_LENGTH:
            raise ValueError(f"edges[{index}].relation must be a non-empty string within the id limit.")
        incoming[target_key].append((source_key, coefficient, relation.strip()))
        incoming_sum[target_key] += coefficient
    over_limit = [normalized_nodes[key]["id"] for key, total in incoming_sum.items() if total > MAX_INBOUND_PERCENT]
    if over_limit:
        raise ValueError(
            "total incoming transmission must be at most 90% to guarantee convergence; node(s): "
            + ", ".join(sorted(over_limit, key=str.casefold))
        )

    ordered_keys = sorted(normalized_nodes)
    current = {key: shock_map.get(key, Decimal("0")) for key in ordered_keys}
    converged = False
    delta = Decimal("Infinity")
    iteration_count = 0
    for iteration in range(1, max_iterations + 1):
        updated: dict[str, Decimal] = {}
        for key in ordered_keys:
            propagated = sum(
                (current[source] * coefficient / Decimal("100")
                 for source, coefficient, _relation in incoming[key]),
                Decimal("0"),
            )
            updated[key] = _clamp(shock_map.get(key, Decimal("0")) + propagated)
        delta = max((abs(updated[key] - current[key]) for key in ordered_keys), default=Decimal("0"))
        current = updated
        iteration_count = iteration
        if delta <= tolerance:
            converged = True
            break
    if not converged:
        raise ValueError(
            f"cyclic stress did not converge within {max_iterations} iterations; "
            f"final maximum change was {delta} percentage points."
        )

    rows: list[dict[str, Any]] = []
    baseline_total = Decimal("0")
    stressed_total = Decimal("0")
    gross_losses = Decimal("0")
    gross_gains = Decimal("0")
    for key in ordered_keys:
        direct = shock_map.get(key, Decimal("0"))
        contributions = []
        propagated = Decimal("0")
        for source, coefficient, relation in sorted(incoming[key], key=lambda item: (item[0], item[1], item[2])):
            amount = current[source] * coefficient / Decimal("100")
            propagated += amount
            contributions.append({
                "source": normalized_nodes[source]["id"],
                "source_final_shock_percent": round(float(current[source]), 8),
                "transmission_percent": round(float(coefficient), 8),
                "contribution_percent": round(float(amount), 8),
                "relation": relation,
            })
        pre_cap = direct + propagated
        baseline = normalized_nodes[key]["value"]
        stressed = baseline * (Decimal("1") + current[key] / Decimal("100"))
        change = stressed - baseline
        baseline_total += baseline
        stressed_total += stressed
        if change < 0:
            gross_losses += -change
        elif change > 0:
            gross_gains += change
        rows.append({
            "id": normalized_nodes[key]["id"],
            "baseline_value": round(float(baseline), 2),
            "final_shock_percent": round(float(current[key]), 8),
            "stressed_value": round(float(stressed), 2),
            "change": round(float(change), 2),
            "propagation_trace": {
                "direct_shock_percent": round(float(direct), 8),
                "propagated_shock_percent": round(float(propagated), 8),
                "pre_cap_shock_percent": round(float(pre_cap), 8),
                "final_shock_percent": round(float(current[key]), 8),
                "incoming_contributions": contributions,
                "cap_applied": current[key] != pre_cap,
            },
        })
    net = stressed_total - baseline_total
    net_percent = net / baseline_total * Decimal("100") if baseline_total else Decimal("0")
    for row in rows:
        loss = max(Decimal("0"), -Decimal(str(row["change"])))
        row["gross_loss_contribution_percent"] = round(float(loss / gross_losses * Decimal("100")), 6) if gross_losses else 0.0
    return {
        "scenario_name": scenario_name.strip(),
        "status": "CONVERGED",
        "iterations": iteration_count,
        "tolerance_percent": float(tolerance),
        "final_max_delta_percent": float(delta),
        "inbound_weight_limit_percent": float(MAX_INBOUND_PERCENT),
        "baseline_total_value": round(float(baseline_total), 2),
        "stressed_total_value": round(float(stressed_total), 2),
        "net_change": round(float(net), 2),
        "net_change_percent": round(float(net_percent), 8),
        "gross_losses": round(float(gross_losses), 2),
        "gross_gains": round(float(gross_gains), 2),
        "positions": rows,
        "xai": {
            "method": "synchronous fixed-point iteration of a bounded additive shock system",
            "convergence_condition": "each node's incoming transmission sum is at most 90%, giving a contraction in the infinity norm",
            "calculation": "direct shock + sum(previous-iteration upstream shock × transmission); clip to -100%/+100%",
            "source": "user-supplied node values, graph topology, transmission coefficients and direct shocks",
            "limitations": [
                "Research-only scenario sensitivity; not causal discovery, calibrated inference, a forecast, or a probability estimate.",
                "Graph topology and coefficients are hypothetical user assumptions.",
                "No time dimension, liquidity, covariance, defaults, market impact, endogenous graph changes, or agent behavior is modeled.",
                "Cycles represent instantaneous algebraic feedback, not a temporal contagion simulation.",
                "Incoming coefficient limit is conservative and may exclude plausible network models.",
            ],
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run research-only cyclic graph stress propagation.")
    parser.add_argument("--input", required=True, help="JSON scenario file")
    args = parser.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("input must be a JSON object.")
    result = run_cyclic_propagation(
        nodes=payload.get("nodes"),
        edges=payload.get("edges"),
        direct_shocks=payload.get("direct_shocks", {}),
        scenario_name=payload.get("scenario_name", "Cyclic graph propagation"),
        max_iterations=payload.get("max_iterations", 500),
        tolerance_percent=payload.get("tolerance_percent", DEFAULT_TOLERANCE),
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
