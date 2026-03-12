"""Audit Trail Logger.

Records an immutable, timestamped log of all workflow events,
state transitions, rule evaluations, and decisions.
"""

import uuid
from datetime import datetime
from typing import Any

from app.core.logging_config import get_logger
from app.models.audit import AuditEntry, AuditEventType, AuditTrail

logger = get_logger("audit")


class AuditLogger:
    """In-memory audit log store with structured event recording."""

    def __init__(self):
        self._entries: dict[str, list[AuditEntry]] = {}

    # ── Public API ────────────────────────────────────────────────────────

    def log_event(
        self,
        workflow_id: str,
        event_type: AuditEventType,
        step_name: str | None = None,
        details: dict[str, Any] | None = None,
        previous_state: str | None = None,
        new_state: str | None = None,
        actor: str = "system",
    ) -> AuditEntry:
        """Record an audit event."""
        entry = AuditEntry(
            id=str(uuid.uuid4()),
            workflow_id=workflow_id,
            event_type=event_type,
            timestamp=datetime.utcnow(),
            step_name=step_name,
            details=details or {},
            previous_state=previous_state,
            new_state=new_state,
            actor=actor,
        )

        if workflow_id not in self._entries:
            self._entries[workflow_id] = []
        self._entries[workflow_id].append(entry)

        logger.info(
            "audit_event_recorded",
            workflow_id=workflow_id,
            event_type=event_type.value,
            step_name=step_name,
        )

        return entry

    def get_trail(self, workflow_id: str) -> AuditTrail:
        """Get the complete audit trail for a workflow instance."""
        entries = self._entries.get(workflow_id, [])
        return AuditTrail(
            workflow_id=workflow_id,
            entries=entries,
            total_entries=len(entries),
            created_at=entries[0].timestamp if entries else None,
            last_entry_at=entries[-1].timestamp if entries else None,
        )

    def get_entries_by_type(
        self, workflow_id: str, event_type: AuditEventType
    ) -> list[AuditEntry]:
        """Get audit entries filtered by event type."""
        return [
            e
            for e in self._entries.get(workflow_id, [])
            if e.event_type == event_type
        ]

    def clear(self, workflow_id: str | None = None) -> None:
        """Clear audit entries. If workflow_id is None, clears all."""
        if workflow_id:
            self._entries.pop(workflow_id, None)
        else:
            self._entries.clear()


# Global singleton
audit_logger = AuditLogger()
