"""State Manager.

Manages workflow instance lifecycle state with thread-safe operations
and optional JSON file persistence for durability.
"""

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.exceptions import WorkflowNotFoundError, WorkflowStateError
from app.core.logging_config import get_logger
from app.models.workflow import WorkflowInstance, WorkflowStatus

logger = get_logger("state")


class StateManager:
    """Thread-safe in-memory state store with optional file persistence."""

    def __init__(self, persist: bool | None = None):
        self._instances: dict[str, WorkflowInstance] = {}
        self._lock = threading.RLock()
        self._persist = persist if persist is not None else settings.persist_state

    # ── CRUD Operations ───────────────────────────────────────────────────

    def create(self, instance: WorkflowInstance) -> WorkflowInstance:
        """Store a new workflow instance."""
        with self._lock:
            self._instances[instance.id] = instance
            if self._persist:
                self._save_to_disk()
            logger.info("state_created", workflow_id=instance.id)
            return instance

    def get(self, workflow_id: str) -> WorkflowInstance:
        """Retrieve a workflow instance by ID."""
        with self._lock:
            if workflow_id not in self._instances:
                raise WorkflowNotFoundError(workflow_id)
            return self._instances[workflow_id]

    def update(self, instance: WorkflowInstance) -> WorkflowInstance:
        """Update an existing workflow instance."""
        with self._lock:
            if instance.id not in self._instances:
                raise WorkflowNotFoundError(instance.id)
            instance.updated_at = datetime.utcnow()
            self._instances[instance.id] = instance
            if self._persist:
                self._save_to_disk()
            logger.info(
                "state_updated",
                workflow_id=instance.id,
                status=instance.status.value,
            )
            return instance

    def delete(self, workflow_id: str) -> None:
        """Delete a workflow instance."""
        with self._lock:
            if workflow_id not in self._instances:
                raise WorkflowNotFoundError(workflow_id)
            del self._instances[workflow_id]
            if self._persist:
                self._save_to_disk()
            logger.info("state_deleted", workflow_id=workflow_id)

    def list_all(
        self,
        status: WorkflowStatus | None = None,
        workflow_name: str | None = None,
    ) -> list[WorkflowInstance]:
        """List workflow instances with optional filters."""
        with self._lock:
            instances = list(self._instances.values())
            if status:
                instances = [i for i in instances if i.status == status]
            if workflow_name:
                instances = [i for i in instances if i.workflow_name == workflow_name]
            return sorted(instances, key=lambda i: i.created_at, reverse=True)

    def exists(self, workflow_id: str) -> bool:
        """Check if a workflow instance exists."""
        with self._lock:
            return workflow_id in self._instances

    # ── State Transition ──────────────────────────────────────────────────

    def transition(
        self,
        workflow_id: str,
        new_status: WorkflowStatus,
    ) -> tuple[str, str]:
        """
        Transition a workflow to a new status.

        Returns:
            Tuple of (previous_status, new_status) as strings.

        Raises:
            WorkflowStateError if the transition is invalid.
        """
        valid_transitions: dict[WorkflowStatus, set[WorkflowStatus]] = {
            WorkflowStatus.PENDING: {WorkflowStatus.RUNNING, WorkflowStatus.CANCELLED},
            WorkflowStatus.RUNNING: {
                WorkflowStatus.COMPLETED,
                WorkflowStatus.FAILED,
                WorkflowStatus.REJECTED,
                WorkflowStatus.AWAITING_REVIEW,
            },
            WorkflowStatus.FAILED: {WorkflowStatus.RETRYING, WorkflowStatus.CANCELLED},
            WorkflowStatus.RETRYING: {
                WorkflowStatus.RUNNING,
                WorkflowStatus.FAILED,
                WorkflowStatus.CANCELLED,
            },
            WorkflowStatus.AWAITING_REVIEW: {
                WorkflowStatus.RUNNING,
                WorkflowStatus.COMPLETED,
                WorkflowStatus.REJECTED,
                WorkflowStatus.CANCELLED,
            },
            WorkflowStatus.COMPLETED: set(),
            WorkflowStatus.REJECTED: set(),
            WorkflowStatus.CANCELLED: set(),
        }

        with self._lock:
            instance = self.get(workflow_id)
            current = instance.status

            if new_status not in valid_transitions.get(current, set()):
                raise WorkflowStateError(
                    workflow_id,
                    current.value,
                    f"transition to {new_status.value}",
                )

            previous = current.value
            instance.status = new_status
            if new_status in (
                WorkflowStatus.COMPLETED,
                WorkflowStatus.REJECTED,
                WorkflowStatus.CANCELLED,
            ):
                instance.completed_at = datetime.utcnow()
            instance.updated_at = datetime.utcnow()
            self._instances[workflow_id] = instance

            if self._persist:
                self._save_to_disk()

            logger.info(
                "state_transition",
                workflow_id=workflow_id,
                from_status=previous,
                to_status=new_status.value,
            )
            return previous, new_status.value

    # ── Persistence ───────────────────────────────────────────────────────

    def _save_to_disk(self) -> None:
        """Persist state to JSON file."""
        try:
            path = settings.state_file_path
            data = {
                wid: inst.model_dump(mode="json")
                for wid, inst in self._instances.items()
            }
            path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        except Exception as e:
            logger.error("state_persistence_error", error=str(e))

    def load_from_disk(self) -> None:
        """Load state from JSON file if it exists."""
        path = settings.state_file_path
        if not path.exists():
            return
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            for wid, data in raw.items():
                self._instances[wid] = WorkflowInstance(**data)
            logger.info("state_loaded_from_disk", count=len(self._instances))
        except Exception as e:
            logger.error("state_load_error", error=str(e))

    def clear_all(self) -> None:
        """Clear all state (for testing)."""
        with self._lock:
            self._instances.clear()


# Global singleton
state_manager = StateManager()
