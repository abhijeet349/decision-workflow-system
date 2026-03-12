"""Idempotency Manager.

Prevents duplicate workflow execution by tracking idempotency keys.
Returns cached results for duplicate requests.
"""

import hashlib
import json
import threading
from typing import Any

from app.core.logging_config import get_logger

logger = get_logger("core.idempotency")


class IdempotencyManager:
    """Tracks idempotency keys to prevent duplicate workflow execution."""

    def __init__(self):
        self._keys: dict[str, str] = {}  # idempotency_key -> workflow_id
        self._lock = threading.RLock()

    def check_and_register(
        self, idempotency_key: str | None, workflow_id: str
    ) -> str | None:
        """
        Check if an idempotency key has been seen before.

        Args:
            idempotency_key: Client-provided key, or None to skip check.
            workflow_id: The workflow instance ID to associate.

        Returns:
            Existing workflow_id if duplicate, None if new request.
        """
        if not idempotency_key:
            return None

        with self._lock:
            if idempotency_key in self._keys:
                existing_id = self._keys[idempotency_key]
                logger.info(
                    "idempotency_hit",
                    key=idempotency_key,
                    existing_workflow_id=existing_id,
                )
                return existing_id

            self._keys[idempotency_key] = workflow_id
            logger.info(
                "idempotency_registered",
                key=idempotency_key,
                workflow_id=workflow_id,
            )
            return None

    def get_workflow_id(self, idempotency_key: str) -> str | None:
        """Look up the workflow ID for an idempotency key."""
        with self._lock:
            return self._keys.get(idempotency_key)

    @staticmethod
    def generate_key(workflow_name: str, input_data: dict[str, Any]) -> str:
        """Generate a deterministic idempotency key from request data."""
        payload = json.dumps(
            {"workflow": workflow_name, "data": input_data},
            sort_keys=True,
            default=str,
        )
        return hashlib.sha256(payload.encode()).hexdigest()[:16]

    def clear(self) -> None:
        """Clear all tracked keys (for testing)."""
        with self._lock:
            self._keys.clear()


# Global singleton
idempotency_manager = IdempotencyManager()
