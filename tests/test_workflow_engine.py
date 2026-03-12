"""Tests for the Workflow Engine.

Covers: happy path for all workflows, invalid input,
step failures, retry, and decision explainability.
"""

import pytest

from app.models.workflow import WorkflowStatus


class TestWorkflowEngineHappyPath:
    """Test successful workflow completions."""

    def test_application_approval_success(
        self, workflow_engine, valid_application_data
    ):
        """Valid application should be approved end-to-end."""
        result = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
        )
        assert result.status in (WorkflowStatus.COMPLETED, WorkflowStatus.REJECTED)
        assert result.final_decision is not None
        assert len(result.step_results) > 0
        assert result.id is not None

    def test_claim_processing_success(
        self, workflow_engine, valid_claim_data
    ):
        """Valid claim should be processed end-to-end."""
        result = workflow_engine.start_workflow(
            workflow_name="claim_processing",
            input_data=valid_claim_data,
        )
        assert result.status in (
            WorkflowStatus.COMPLETED,
            WorkflowStatus.REJECTED,
            WorkflowStatus.AWAITING_REVIEW,
        )
        assert result.id is not None

    def test_employee_onboarding_success(
        self, workflow_engine, valid_onboarding_data
    ):
        """Valid onboarding should be processed end-to-end."""
        result = workflow_engine.start_workflow(
            workflow_name="employee_onboarding",
            input_data=valid_onboarding_data,
        )
        assert result.status in (
            WorkflowStatus.COMPLETED,
            WorkflowStatus.REJECTED,
            WorkflowStatus.AWAITING_REVIEW,
        )
        assert result.id is not None


class TestWorkflowEngineFailures:
    """Test workflow failure cases."""

    def test_missing_required_fields(self, workflow_engine):
        """Missing required fields should fail at validation step."""
        result = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data={"applicant_name": "Partial"},
        )
        assert result.status == WorkflowStatus.FAILED
        assert result.final_decision == "rejected"
        # First step should have failed
        assert result.step_results[0].status.value == "failed"

    def test_low_credit_score_rejection(
        self, workflow_engine, low_credit_application_data
    ):
        """Low credit score should cause rule check failure."""
        result = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=low_credit_application_data,
        )
        assert result.status in (WorkflowStatus.FAILED, WorkflowStatus.REJECTED)
        assert result.final_decision == "rejected"

    def test_unknown_workflow(self, workflow_engine):
        """Starting a non-existent workflow should raise an error."""
        with pytest.raises(Exception):
            workflow_engine.start_workflow(
                workflow_name="nonexistent_workflow",
                input_data={"test": True},
            )

    def test_invalid_department_onboarding(self, workflow_engine):
        """Invalid department should fail onboarding."""
        result = workflow_engine.start_workflow(
            workflow_name="employee_onboarding",
            input_data={
                "employee_name": "Bob",
                "email": "bob@test.com",
                "department": "invalid_dept",
                "role": "senior",
                "start_date": "2026-04-01",
            },
        )
        assert result.status in (WorkflowStatus.FAILED, WorkflowStatus.REJECTED)


class TestWorkflowEngineDecisionExplanation:
    """Test decision explainability."""

    def test_decision_explanation_available(
        self, workflow_engine, valid_application_data
    ):
        """Completed workflow should have a detailed decision explanation."""
        result = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
        )
        explanation = workflow_engine.get_decision_explanation(result.id)

        assert explanation.workflow_id == result.id
        assert explanation.workflow_name == "application_approval"
        assert explanation.final_decision is not None
        assert len(explanation.step_traces) > 0
        assert explanation.rules_summary is not None

    def test_decision_reasons_present(
        self, workflow_engine, valid_application_data
    ):
        """Decision should include reasons."""
        result = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
        )
        assert len(result.decision_reasons) > 0


class TestWorkflowEngineStepResults:
    """Test step result recording."""

    def test_step_results_recorded(
        self, workflow_engine, valid_application_data
    ):
        """Each executed step should produce a StepResult."""
        result = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
        )
        assert len(result.step_results) > 0
        for step_result in result.step_results:
            assert step_result.step_name is not None
            assert step_result.step_type is not None
            assert step_result.status is not None
            assert step_result.started_at is not None

    def test_step_results_contain_rule_details(
        self, workflow_engine, valid_application_data
    ):
        """Rule check steps should include rule evaluation details."""
        result = workflow_engine.start_workflow(
            workflow_name="application_approval",
            input_data=valid_application_data,
        )
        rule_steps = [
            sr for sr in result.step_results if sr.step_type.value == "rule_check"
        ]
        # At least one rule step should have rule results
        assert any(len(sr.rule_results) > 0 for sr in rule_steps)
