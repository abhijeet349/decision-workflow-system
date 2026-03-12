"""Audit trail data models.

Defines the structures for recording an immutable audit log of
all workflow events, decisions, and state transitions.
"""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class AuditEventType(str, Enum):
    """Types of auditable events."""

    WORKFLOW_STARTED = "workflow_started"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_FAILED = "workflow_failed"
    WORKFLOW_REJECTED = "workflow_rejected"
    WORKFLOW_RETRY = "workflow_retry"
    STEP_STARTED = "step_started"
    STEP_COMPLETED = "step_completed"
    STEP_FAILED = "step_failed"
    STEP_SKIPPED = "step_skipped"
    STEP_RETRYING = "step_retrying"
    RULE_EVALUATED = "rule_evaluated"
    RULE_PASSED = "rule_passed"
    RULE_FAILED = "rule_failed"
    DECISION_MADE = "decision_made"
    EXTERNAL_CALL_STARTED = "external_call_started"
    EXTERNAL_CALL_COMPLETED = "external_call_completed"
    EXTERNAL_CALL_FAILED = "external_call_failed"
    IDEMPOTENCY_HIT = "idempotency_hit"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"
    STATE_TRANSITION = "state_transition"


class AuditEntry(BaseModel):
    """A single immutable audit log entry."""

    id: str = Field(..., description="Unique audit entry ID")
    workflow_id: str = Field(..., description="Associated workflow instance ID")
    event_type: AuditEventType
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    step_name: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    previous_state: str | None = None
    new_state: str | None = None
    actor: str = Field(default="system", description="Who/what triggered this event")


class AuditTrail(BaseModel):
    """Complete audit trail for a workflow instance."""

    workflow_id: str
    entries: list[AuditEntry] = Field(default_factory=list)
    total_entries: int = 0
    created_at: datetime | None = None
    last_entry_at: datetime | None = None
