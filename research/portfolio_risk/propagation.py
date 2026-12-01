"""Research-only directed stress propagation over user-defined exposure graphs.

This is a transparent scenario engine, not causal discovery: the user supplies
nodes, directed links, transmission coefficients, and shocks. It propagates a
bounded additive shock through a DAG in deterministic topological order.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from heapq import heappop, heappush
import argparse
import json
from pathlib import Path
from typing import Any

MAX_NODES = 100
MAX_EDGES = 500
MAX_ID_LENGTH = 80
MAX_VALUE = Decimal("1000000000000")
MAX_SHOCK = Decimal("100")


def _decimal(value: Any, label: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError, OverflowError):
        raise ValueError(f"{label} must be finite numeric input.") from None
    if not number.is_finite():
        raise ValueError(f"{label} must be finite numeric input.")
    return number


def _percent(value: Decimal) -> Decimal:
    return max(-MAX_SHOCK, min(MAX_SHOCK, value))


def run_propagation(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    direct_shocks: dict[str, Any],
    scenario_name: str = "Graph propagation",
) -> dict[str, Any]:
    """Apply direct percentage shocks and propagate them through a directed DAG.

    Each edge carries a transmission coefficient from 0 to 100%. For node v,
    its pre-cap shock equals its direct shock plus the sum of each upstream
    node's final shock multiplied by its edge coefficient. The final node shock
    is clamped to [-100%, +100%]. Node values are fixed and currency-agnostic.
    """
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= MAX_NODES:
        raise ValueError(f"nodes must contain 1 to {MAX_NODES} entries.")
    if not isinstance(edges, list) or len(edges) > MAX_EDGES:
        raise ValueError(f"edges must contain at most {MAX_EDGES} entries.")
    if not isinstance(scenario_name, str) or not scenario_name.strip() or len(scenario_name.strip()) > MAX_ID_LENGTH:
        raise ValueError(f"scenario_name must be 1 to {MAX_ID_LENGTH} characters.")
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
    outgoing: dict[str, list[str]] = {key: [] for key in normalized_nodes}
    indegree: dict[str, int] = {key: 0 for key in normalized_nodes}
    edge_pairs: set[tuple[str, str]] = set()
    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            raise ValueError(f"edges[{index}] must be an object.")
        source = edge.get("source")
        target = edge.get("target")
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
        outgoing[source_key].append(target_key)
        indegree[target_key] += 1

    # Kahn topological sort with a min-heap gives stable order independent of input.
    queue: list[str] = []
    for key, degree in indegree.items():
        if degree == 0:
            heappush(queue, key)
    order: list[str] = []
    while queue:
        key = heappop(queue)
        order.append(key)
        for target_key in sorted(outgoing[key]):
            indegree[target_key] -= 1
            if indegree[target_key] == 0:
                heappush(queue, target_key)
    if len(order) != len(normalized_nodes):
        raise ValueError("graph contains a cycle; propagation requires a directed acyclic graph.")

    final_shocks: dict[str, Decimal] = {}
    traces: dict[str, dict[str, Any]] = {}
    for key in order:
        direct = shock_map.get(key, Decimal("0"))
        contributions = []
        propagated = Decimal("0")
        for source_key, coefficient, relation in sorted(incoming[key], key=lambda item: (item[0], item[1], item[2])):
            amount = final_shocks[source_key] * coefficient / Decimal("100")
            propagated += amount
            contributions.append({
                "source": normalized_nodes[source_key]["id"],
                "source_final_shock_percent": round(float(final_shocks[source_key]), 6),
                "transmission_percent": round(float(coefficient), 6),
                "contribution_percent": round(float(amount), 6),
                "relation": relation,
            })
        uncapped = direct + propagated
        final = _percent(uncapped)
        final_shocks[key] = final
        traces[key] = {
            "direct_shock_percent": round(float(direct), 6),
            "propagated_shock_percent": round(float(propagated), 6),
            "pre_cap_shock_percent": round(float(uncapped), 6),
            "final_shock_percent": round(float(final), 6),
            "incoming_contributions": contributions,
            "cap_applied": final != uncapped,
        }

    rows: list[dict[str, Any]] = []
    baseline_total = Decimal("0")
    stressed_total = Decimal("0")
    gross_losses = Decimal("0")
    gross_gains = Decimal("0")
    for key in sorted(normalized_nodes):
        node = normalized_nodes[key]
        baseline = node["value"]
        shock = final_shocks[key]
        stressed = baseline * (Decimal("1") + shock / Decimal("100"))
        change = stressed - baseline
        baseline_total += baseline
        stressed_total += stressed
        if change < 0:
            gross_losses += -change
        else:
            gross_gains += change
        rows.append({
            "id": node["id"],
            "baseline_value": round(float(baseline), 2),
            "final_shock_percent": round(float(shock), 6),
            "stressed_value": round(float(stressed), 2),
            "change": round(float(change), 2),
            "propagation_trace": traces[key],
        })
    net_change = stressed_total - baseline_total
    net_change_percent = net_change / baseline_total * Decimal("100") if baseline_total else Decimal("0")
    for row in rows:
        loss = max(Decimal("0"), -Decimal(str(row["change"])))
        row["gross_loss_contribution_percent"] = round(float(loss / gross_losses * Decimal("100")), 4) if gross_losses else 0.0

    return {
        "scenario_name": scenario_name.strip(),
        "model": "user-defined bounded linear DAG propagation",
        "topological_order": [normalized_nodes[key]["id"] for key in order],
        "node_count": len(nodes),
        "edge_count": len(edges),
        "baseline_total_value": round(float(baseline_total), 2),
        "stressed_total_value": round(float(stressed_total), 2),
        "net_change": round(float(net_change), 2),
        "net_change_percent": round(float(net_change_percent), 6),
        "gross_losses": round(float(gross_losses), 2),
        "gross_gains": round(float(gross_gains), 2),
        "positions": rows,
        "xai": {
            "method": "deterministic bounded topological propagation",
            "formula": "node final shock = clamp(direct shock + sum(upstream final shock * edge transmission / 100), -100%, +100%)",
            "graph_source": "user-supplied dependency graph and transmission coefficients",
            "limitations": [
                "This is a scenario propagation prototype, not causal discovery or a causal effect estimate.",
                "The user-supplied graph and coefficients are assumptions, not inferred or empirically calibrated dependencies.",
                "Propagation is linear before clipping; shocks are static and one-step per DAG node.",
                "No covariance, probabilities, liquidity, defaults, time dynamics, feedback loops, behavioral response, or parameter uncertainty is modeled.",
                "Results are sensitive to graph topology and transmission coefficients.",
            ],
        },
    }

def _cli() -> int:
    parser = argparse.ArgumentParser(description="Run the isolated FinAI DAG stress-propagation research model.")
    parser.add_argument("--input", required=True, help="JSON scenario file (maximum 1 MiB)")
    args = parser.parse_args()
    try:
        path = Path(args.input)
        if path.stat().st_size > 1024 * 1024:
            raise ValueError("scenario file exceeds 1 MiB.")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("scenario JSON must be an object.")
        allowed = {"scenario_name", "nodes", "edges", "direct_shocks"}
        extra = set(payload) - allowed
        missing = {"nodes", "edges", "direct_shocks"} - set(payload)
        if extra:
            raise ValueError("unknown scenario fields: " + ", ".join(sorted(extra)))
        if missing:
            raise ValueError("missing scenario fields: " + ", ".join(sorted(missing)))
        result = run_propagation(
            payload["nodes"],
            payload["edges"],
            payload["direct_shocks"],
            payload.get("scenario_name", "Graph propagation"),
        )
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.exit(2, f"error: {exc}\\n")


if __name__ == "__main__":
    raise SystemExit(_cli())
