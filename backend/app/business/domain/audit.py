"""Pure-Python AuditLog domain entity with exact entity target matching."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class AuditLog:
    """Immutable audit trail entry verifying exact (entity_type, entity_id) ownership."""

    id: int | None
    actor_id: int | None
    actor_role: str
    action: str
    entity_type: str
    entity_id: str
    detail: dict[str, Any] = field(default_factory=dict)
    created_at: datetime | None = None

    def describes(self, entity_type: str, entity_id: str) -> bool:
        target_type = (entity_type or "").strip().lower()
        target_id = str(entity_id if entity_id is not None else "").strip()
        if not target_type or not target_id:
            return False
        return (
            (self.entity_type or "").strip().lower() == target_type
            and str(self.entity_id if self.entity_id is not None else "").strip() == target_id
        )
