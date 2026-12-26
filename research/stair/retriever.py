"""ToC-aware lexical retrieval baseline for STAIR experiments (not the STAIR model)."""
from __future__ import annotations

from collections import Counter
from math import log
import re
from typing import Any

from .schema import TocNode, flatten_leaves

MAX_QUERY_LENGTH = 512
MAX_TOP_K = 10
TITLE_WEIGHT = 2.0
ANCESTOR_WEIGHT = 1.0
EXCERPT_WEIGHT = 0.35
BM25_K1 = 1.2
BM25_B = 0.75


def _tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold(), flags=re.UNICODE)


def retrieve_toc(
    toc: tuple[TocNode, ...] | list[TocNode],
    query: str,
    top_k: int = 3,
    mode: str = "context",
) -> list[dict[str, Any]]:
    """Rank only validated leaf sections using a local BM25-style scorer.

    The title mode scores the leaf heading only. The context mode adds ancestor
    titles and the leaf content excerpt as weighted fields. Scores are ranking
    signals—not probabilities or confidence.
    """
    if not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY_LENGTH:
        raise ValueError(f"query must be 1 to {MAX_QUERY_LENGTH} characters.")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= MAX_TOP_K:
        raise ValueError(f"top_k must be an integer between 1 and {MAX_TOP_K}.")
    if mode not in {"title", "context"}:
        raise ValueError("mode must be 'title' or 'context'.")

    leaves = flatten_leaves(toc)
    query_tokens = _tokens(query)
    if not leaves or not query_tokens:
        return []

    docs: list[dict[str, Any]] = []
    for leaf in leaves:
        title_tokens = _tokens(leaf.title)
        ancestor_tokens = _tokens(" ".join(leaf.path[:-1])) if mode == "context" else []
        excerpt_tokens = _tokens(leaf.content_excerpt) if mode == "context" else []
        weighted_tf: Counter[str] = Counter()
        for token in title_tokens:
            weighted_tf[token] += TITLE_WEIGHT
        for token in ancestor_tokens:
            weighted_tf[token] += ANCESTOR_WEIGHT
        for token in excerpt_tokens:
            weighted_tf[token] += EXCERPT_WEIGHT
        weighted_length = (
            len(title_tokens) * TITLE_WEIGHT
            + len(ancestor_tokens) * ANCESTOR_WEIGHT
            + len(excerpt_tokens) * EXCERPT_WEIGHT
        )
        docs.append({
            "leaf": leaf,
            "tf": weighted_tf,
            "length": weighted_length,
        })

    document_count = len(docs)
    average_length = sum(doc["length"] for doc in docs) / document_count or 1.0
    document_frequency = Counter(
        token for doc in docs for token in set(doc["tf"])
    )
    scored = []
    for doc in docs:
        score = 0.0
        for token in sorted(set(query_tokens)):
            frequency = doc["tf"].get(token, 0.0)
            if frequency <= 0:
                continue
            df = document_frequency[token]
            inverse = log(1.0 + (document_count - df + 0.5) / (df + 0.5))
            norm = BM25_K1 * (1.0 - BM25_B + BM25_B * doc["length"] / average_length)
            score += inverse * (frequency * (BM25_K1 + 1.0)) / (frequency + norm)
        leaf = doc["leaf"]
        if score > 0:
            scored.append({
                "node_id": leaf.node_id,
                "title": leaf.title,
                "path": list(leaf.path),
                "content_excerpt": leaf.content_excerpt,
                "score": round(score, 8),
                "valid_leaf_target": True,
                "mode": mode,
            })

    scored.sort(key=lambda item: (-item["score"], tuple(item["path"]), item["node_id"]))
    return [
        {"rank": index + 1, **item}
        for index, item in enumerate(scored[:top_k])
    ]
