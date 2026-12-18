"""Paninian-inspired role mapping into FinAI's financial Semantic IR.

This is a structured role adapter, not a natural-language parser or a claim to
implement Paninian grammar. It maps explicitly supplied karaka-like labels to
language-neutral semantic slots so language frontends can be tested separately.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .model import Event


class RoleMappingError(ValueError):
    """Invalid or ambiguous structured karaka-role input."""


ROLE_TARGETS = {
    "karta": "agent",
    "karma": "object",
    "karana": "instrument",
    "sampradana": "recipient",
    "apadana": "source",
    "adhikarana": "location",
}

ROLE_ALIASES = {
    "karta": "karta",
    "kartā": "karta",
    "kartṛ": "karta",
    "कर्ता": "karta",
    "कर्तृ": "karta",
    "karma": "karma",
    "कर्म": "karma",
    "karana": "karana",
    "karaṇa": "karana",
    "करण": "karana",
    "sampradana": "sampradana",
    "sampradāna": "sampradana",
    "सम्प्रदान": "sampradana",
    "संप्रदान": "sampradana",
    "apadana": "apadana",
    "apādāna": "apadana",
    "अपादान": "apadana",
    "adhikarana": "adhikarana",
    "adhikaraṇa": "adhikarana",
    "अधिकरण": "adhikarana",
}


def map_paninian_roles(roles: Mapping[str, Any]) -> dict[str, Any]:
    """Map explicitly structured role labels to Semantic IR role keys.

    Unknown roles and duplicate aliases for the same canonical role are rejected
    rather than silently discarded or overwritten. Values are preserved.
    """
    if not isinstance(roles, Mapping):
        raise RoleMappingError("roles must be a mapping")
    result: dict[str, Any] = {}
    seen: set[str] = set()
    for raw_role, value in roles.items():
        if not isinstance(raw_role, str):
            raise RoleMappingError("role labels must be strings")
        normalized = raw_role.strip().casefold()
        canonical = ROLE_ALIASES.get(normalized)
        if canonical is None:
            raise RoleMappingError(f"unsupported role label: {raw_role}")
        if canonical in seen:
            raise RoleMappingError(f"duplicate role alias: {canonical}")
        empty_value = (
            value is None
            or (isinstance(value, str) and not value.strip())
            or (isinstance(value, (list, tuple)) and not value)
        )
        if empty_value:
            raise RoleMappingError(f"value for {canonical} must not be empty")
        seen.add(canonical)
        result[ROLE_TARGETS[canonical]] = value
    return result


def event_from_paninian_roles(
    event_id: str,
    event_type: str,
    roles: Mapping[str, Any],
    *,
    attributes: Mapping[str, Any] | None = None,
) -> Event:
    """Build a Semantic IR event from an explicit role mapping."""
    if not isinstance(event_id, str) or not event_id.strip():
        raise RoleMappingError("event_id must be a non-empty string")
    if not isinstance(event_type, str) or not event_type.strip():
        raise RoleMappingError("event_type must be a non-empty string")
    if attributes is not None and not isinstance(attributes, Mapping):
        raise RoleMappingError("attributes must be a mapping")
    return Event(
        event_id=event_id.strip(),
        event_type=event_type.strip(),
        roles=map_paninian_roles(roles),
        attributes=dict(attributes or {}),
    )
