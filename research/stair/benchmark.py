"""Tiny deterministic ToC retrieval ablation (title-only vs context-aware)."""
from __future__ import annotations

import argparse
import json
import time
from statistics import mean

from .retriever import retrieve_toc
from .schema import TocNode


def _fixture():
    return (
        TocNode("finance", "Personal Finance", (
            TocNode("budget", "Budgeting", (
                TocNode("emergency", "Emergency Fund", content_excerpt="liquid cash reserves for unexpected expenses"),
                TocNode("cashflow", "Monthly Cash Flow", content_excerpt="monthly income expenses savings surplus"),
            )),
            TocNode("debt", "Debt Management", (
                TocNode("repayment", "Loan Repayment", content_excerpt="principal interest payment schedule"),
            )),
            TocNode("investing", "Investing", (
                TocNode("sip", "Systematic Investment Plan", content_excerpt="mutual fund monthly contributions"),
                TocNode("diversification", "Diversification", content_excerpt="asset allocation across sectors and instruments"),
                TocNode("risk", "Risk Profile", content_excerpt="risk tolerance investment horizon"),
            )),
        )),
    )


_CASES = (
    ("unexpected expenses liquid cash reserves", "emergency"),
    ("monthly income expenses savings", "cashflow"),
    ("principal interest payment schedule", "repayment"),
    ("mutual fund monthly contributions", "sip"),
    ("asset allocation across sectors", "diversification"),
    ("risk tolerance investment horizon", "risk"),
)


def _metrics(results_by_query: list[list[dict]], gold: list[str]) -> dict[str, float]:
    recall1 = sum(bool(results) and results[0]["node_id"] == target for results, target in zip(results_by_query, gold))
    recall3 = sum(any(item["node_id"] == target for item in results[:3]) for results, target in zip(results_by_query, gold))
    reciprocal_ranks = [
        1.0 / rank
        for results, target in zip(results_by_query, gold)
        for rank, item in enumerate(results, start=1)
        if item["node_id"] == target
    ]
    return {
        "recall_at_1": round(recall1 / len(gold), 4),
        "recall_at_3": round(recall3 / len(gold), 4),
        "mrr": round(sum(reciprocal_ranks) / len(gold), 4),
    }


def run() -> dict[str, object]:
    toc = _fixture()
    gold = [target for _, target in _CASES]
    output: dict[str, object] = {"queries": len(_CASES), "modes": {}}
    for mode in ("title", "context"):
        results_by_query = []
        elapsed_ms = []
        for query, _ in _CASES:
            started = time.perf_counter()
            results = retrieve_toc(toc, query, top_k=3, mode=mode)
            elapsed_ms.append((time.perf_counter() - started) * 1000)
            results_by_query.append(results)
        output["modes"][mode] = {
            **_metrics(results_by_query, gold),
            "mean_runtime_ms": round(mean(elapsed_ms), 4),
            "runtime_measurement": "local CI runner; not a portable latency claim",
        }
    output["interpretation"] = (
        "Small hand-authored fixture only: context weighting can recover sections whose evidence is absent from titles. "
        "This does not reproduce the paper's trained generative STAIR system, SearchTome results, or constrained model decoding."
    )
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.parse_args()
    print(json.dumps(run(), indent=2))
