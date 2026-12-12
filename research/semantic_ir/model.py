"""Small, dependency-free semantic IR schema for research prototypes.

This is a structured representation, not a natural-language parser. Language-specific
frontends must produce these objects and be benchmarked separately.
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class Entity:
    entity_id: str
    entity_type: str
    canonical_name: str
    attributes: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Event:
    event_id: str
    event_type: str
    roles: Dict[str, Any] = field(default_factory=dict)
    attributes: Dict[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class SemanticFrame:
    schema_version: str = "0.1"
    language: Optional[str] = None
    source_text: Optional[str] = None
    entities: List[Entity] = field(default_factory=list)
    events: List[Event] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
