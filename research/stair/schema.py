"""Minimal ToC schema for STAIR-style leaf retrieval research."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class TocNode:
    node_id: str
    title: str
    children: tuple["TocNode", ...] = ()
    content_excerpt: str = ""


@dataclass(frozen=True)
class LeafSection:
    node_id: str
    title: str
    path: tuple[str, ...]
    content_excerpt: str = ""


def validate_toc(nodes: Iterable[TocNode]) -> None:
    seen: set[str] = set()
    active: set[int] = set()

    def walk(node: TocNode) -> None:
        if not isinstance(node, TocNode):
            raise Type TypeError("ToC entries must be TocNode instances")
        marker = id(node)
        if marker in active:
            raise ValueError("ToC contains a cycle")
        if not node.node_id.strip() or not node.title.strip():
            raise ValueError("ToC node IDs and titles must be non-empty")
        if node.node_id in seen:
            raise ValueError(f"Duplicate ToC node ID: {node.node_id}")
        seen.add(node.node_id)
        active.add(marker)
        for child in node.children:
            walk(child)
        active.remove(marker)

    for node in nodes:
        walk(node)


def flatten_leaves(nodes: Iterable[TocNode]) -> list[LeafSection]:
    roots = tuple(nodes)
    validate_toc(roots)
    leaves: list[LeafSection] = []

    def walk(node: TocNode, parents: tuple[str, ...]) -> None:
        path = parents + (node.title,)
        if node.children:
            for child in node.children:
                walk(child, path)
        else:
            leaves.append(LeafSection(node.node_id, node.title, path, node.content_excerpt))

    for root in roots:
        walk(root, ())
    return leaves
