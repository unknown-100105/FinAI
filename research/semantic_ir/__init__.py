"""Isolated FinAI research semantic intermediate representation."""

from .model import Entity, Event, SemanticFrame
from .validation import validate_frame, ValidationError

__all__ = ["Entity", "Event", "SemanticFrame", "validate_frame", "ValidationError"]
