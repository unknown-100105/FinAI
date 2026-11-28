"""Structural validation for FSFR/semantic IR frames."""
from .model import SemanticFrame


class ValidationError(ValueError):
    """Raised when a semantic frame violates schema constraints."""



ALLOWED_ROLES = {
    "agent", "experiencer", "object", "instrument", "recipient", "source",
    "destination", "location", "time", "condition", "purpose", "beneficiary",
    "amount", "currency", "rate", "duration", "account", "asset", "liability",
}


def validate_frame(frame: SemanticFrame, *, strict_roles: bool = False) -> list[str]:
    """Return warnings, raising ValidationError for invalid frame structure.



    Role values may be entity IDs (prefixed with '@') or primitive values / mappings.
    The validator intentionally does not assert semantic truth or parse user text.
    """
    if not isinstance(frame, SemanticFrame):
        raise ValidationError("frame must be a SemanticFrame instance")
    warnings: list[str] = []
    if not frame.schema_version:
        raise ValidationError("schema_version is required")
    ids = [entity.entity_id for entity in frame.entities]
    if any(not item for item in ids):
        raise ValidationError("entity_id must not be empty")
    if len(ids) != len(set(ids)):
        raise ValidationError("entity IDs must be unique")
    entity_ids = set(ids)
    event_ids = [event.event_id for event in frame.events]
    if any(not item for item in event_ids):
        raise ValidationError("event_id must not be empty")
    if len(event_ids) != len(set(event_ids)):
        raise ValidationError("event IDs must be unique")
    for entity in frame.entities:
        if not entity.entity_type or not entity.canonical_name:
            raise ValidationError(f"entity {entity.entity_id!r} needs type and canonical_name")
    for event in frame.events:
        if not event.event_type:
            raise ValidationError(f"event {event.event_id!r} needs event_type")
        for role, value in event.roles.items():
            if strict_roles and role not in ALLOWED_ROLES:
                raise ValidationError(f"unsupported semantic role: {role}")
            if role not in ALLOWED_ROLES:
                warnings.append(f"unrecognized role {role!r} in event {event.event_id!r}")
            values = value if isinstance(value, list) else [value]
            for item in values:
                if isinstance(item, str) and item.startswith("@"):
                    ref = item[1:]
                    if ref not in entity_ids:
                        raise ValidationError(f"event {event.event_id!r} references missing entity {ref!r}")
    return warnings
