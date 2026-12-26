"""Seeded offline benchmark for evidence provenance scoring."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
import argparse
import json
import random
from statistics import mean

from .provenance import EvidenceRecord, rank_evidence

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def run_benchmark(cases: int = 200, seed: int = 20261201) -> dict:
    if isinstance(cases, bool) or not isinstance(cases, int) or not 1 <= cases <= 5000:
        raise ValueError("cases must be an integer between 1 and 5000.")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer.")
    rng = random.Random(seed)
    items = []
    for index in range(cases):
        age = rng.randint(0, 365)
        reliability = round(rng.uniform(0.25, 1.0), 4)
        items.append(EvidenceRecord.create(
            content=f"Benchmark evidence item {index} with age {age} and reliability {reliability}",
            source_uri=f"https://example.org/evidence/{index}",
            source_title=f"Benchmark item {index}",
            retrieved_at=NOW - timedelta(days=age),
            reliability=reliability,
            now=NOW,
        ))
    ranked = rank_evidence(items, now=NOW)
    scores = [score for _, score in ranked]
    fresh_top = sum(1 for record, _ in ranked[: min(10, cases)] if (NOW - datetime.fromisoformat(record.retrieved_at.replace("Z", "+00:00"))).days <= 30)
    return {
        "cases": cases,
        "seed": seed,
        "mean_score": round(mean(scores), 8),
        "min_score": round(min(scores), 8),
        "max_score": round(max(scores), 8),
        "top_k_fresh_within_30_days": fresh_top,
        "top_k": min(10, cases),
        "ranking_is_monotonic": all(scores[i] >= scores[i + 1] for i in range(len(scores) - 1)),
        "disclaimer": "Synthetic records test deterministic ranking only; reliability values are assumptions, not source truth.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a seeded offline evidence-provenance benchmark.")
    parser.add_argument("--cases", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261201)
    args = parser.parse_args()
    print(json.dumps(run_benchmark(args.cases, args.seed), indent=2))


if __name__ == "__main__":
    main()
