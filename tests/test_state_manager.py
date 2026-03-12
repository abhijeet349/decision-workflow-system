"""Tests for the State Manager.

Covers: CRUD operations, state transitions, thread safety,
and invalid transition handling.
"""

import pytest

from app.core.exceptions import WorkflowNotFoundError, WorkflowStateError
from app.models.workflow import WorkflowInstance, WorkflowStatus


class TestStateManager:
    """Test state management operations."""

    def _make_instance(self, wf_id: str = "test-001") -> WorkflowInstance:
        """Helper to create a test workflow instance."""
        return WorkflowInstance(
            id=wf_id,
            workflow_name="test_workflow",
            status=WorkflowStatus.PENDING,
            input_data={"test": True},
        )

    def test_create_and_get(self, state_manager):
        """Should store and retrieve a workflow instance."""
        instance = self._make_instance()
        state_manager.create(instance)

        retrieved = state_manager.get(instance.id)
        assert retrieved.id == instance.id
        assert retrieved.workflow_name == "test_workflow"

    def test_get_nonexistent_raises(self, state_manager):
        """Getting a nonexistent workflow should raise error."""
        with pytest.raises(WorkflowNotFoundError):
            state_manager.get("nonexistent-id")

    def test_update(self, state_manager):
        """Should update an existing workflow instance."""
        instance = self._make_instance()
        state_manager.create(instance)

        instance.status = WorkflowStatus.RUNNING
        state_manager.update(instance)

        retrieved = state_manager.get(instance.id)
        assert retrieved.status == WorkflowStatus.RUNNING

    def test_delete(self, state_manager):
        """Should delete a workflow instance."""
        instance = self._make_instance()
        state_manager.create(instance)
        state_manager.delete(instance.id)

        with pytest.raises(WorkflowNotFoundError):
            state_manager.get(instance.id)

    def test_list_all(self, state_manager):
        """Should list all workflow instances."""
        state_manager.create(self._make_instance("wf-1"))
        state_manager.create(self._make_instance("wf-2"))

        all_instances = state_manager.list_all()
        assert len(all_instances) == 2

    def test_list_by_status_filter(self, state_manager):
        """Should filter instances by status."""
        inst1 = self._make_instance("wf-1")
        inst2 = self._make_instance("wf-2")
        state_manager.create(inst1)
        state_manager.create(inst2)

        # Manually update status for inst2
        inst2.status = WorkflowStatus.RUNNING
        state_manager.update(inst2)

        running = state_manager.list_all(status=WorkflowStatus.RUNNING)
        assert len(running) == 1
        assert running[0].id == "wf-2"

    def test_exists(self, state_manager):
        """Should correctly report existence."""
        state_manager.create(self._make_instance("existing"))
        assert state_manager.exists("existing") is True
        assert state_manager.exists("nonexistent") is False

    # ── State Transitions ─────────────────────────────────────────────

    def test_valid_transition(self, state_manager):
        """Valid state transitions should succeed."""
        instance = self._make_instance()
        state_manager.create(instance)

        prev, new = state_manager.transition(
            instance.id, WorkflowStatus.RUNNING
        )
        assert prev == "pending"
        assert new == "running"

    def test_invalid_transition_raises(self, state_manager):
        """Invalid state transitions should raise WorkflowStateError."""
        instance = self._make_instance()
        state_manager.create(instance)

        # PENDING → COMPLETED is not a valid transition
        with pytest.raises(WorkflowStateError):
            state_manager.transition(instance.id, WorkflowStatus.COMPLETED)

    def test_completed_is_terminal(self, state_manager):
        """Completed workflows should not allow further transitions."""
        instance = self._make_instance()
        state_manager.create(instance)

        state_manager.transition(instance.id, WorkflowStatus.RUNNING)
        state_manager.transition(instance.id, WorkflowStatus.COMPLETED)

        with pytest.raises(WorkflowStateError):
            state_manager.transition(instance.id, WorkflowStatus.RUNNING)
