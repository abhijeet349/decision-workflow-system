"""Tests for idempotency handling.

Verifies that duplicate requests return cached results
and new requests proceed normally.
"""

import pytest

from app.models.workflow import WorkflowStatus


class TestIdempotency:
    """Test idempotency key management."""

    def test_duplicate_request_returns_same_result(
        self, workflow_engine, valid_application_data
    ):
        """Same idempotency key should return the same workflow instance."""
        key = "test-idempotency-key-001"

        result1 = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
            idempotency_key=key,
        )

        result2 = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
            idempotency_key=key,
        )

        assert result1.id == result2.id

    def test_different_keys_create_different_workflows(
        self, workflow_engine, valid_application_data
    ):
        """Different idempotency keys should create separate workflows."""
        result1 = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
            idempotency_key="key-a",
        )

        result2 = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
            idempotency_key="key-b",
        )

        assert result1.id != result2.id

    def test_no_idempotency_key_always_creates_new(
        self, workflow_engine, valid_application_data
    ):
        """No idempotency key should always create a new workflow."""
        result1 = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
        )

        result2 = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
        )

        assert result1.id != result2.id

    def test_idempotency_key_generation(self, idempotency_manager):
        """Generated keys should be deterministic for the same input."""
        key1 = idempotency_manager.generate_key(
            "test_workflow", {"field": "value"}
        )
        key2 = idempotency_manager.generate_key(
            "test_workflow", {"field": "value"}
        )
        assert key1 == key2

    def test_idempotency_key_differs_for_different_input(
        self, idempotency_manager
    ):
        """Different inputs should produce different keys."""
        key1 = idempotency_manager.generate_key("wf", {"a": 1})
        key2 = idempotency_manager.generate_key("wf", {"a": 2})
        assert key1 != key2
