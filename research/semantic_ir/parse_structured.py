"""Load explicitly structured semantic-frame data (not natural-language parsing)."""
from typing import Any, Mapping
from .model import Entity, Event, SemanticFrame
from .validation import validate_frame



def frame_from_mapping(data: Mapping[str, Any], *, strict_roles: bool = False) -> SemanticFrame:
    if not isinstance(data, Mapping):
        raise TypeError("input must be a mapping")
    entities = [Entity(**item) for item in data.get("entities", [])]
    events = [Event(**item) for item in data.get("events", [])]
    frame = SemanticFrame(
        schema_version=str(data.get("schema_version", "0.1")),
        language=data.get("language"),
        source_text=data.get("source_text"),
        entities=entities,
        events=events,
        metadata=dict(data.get("metadata", {})),
    )
    validate_frame(frame, strict_roles=strict_roles)
    return frame
