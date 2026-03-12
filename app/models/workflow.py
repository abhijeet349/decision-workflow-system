"""Workflow data models.

Defines the core data structures for workflow definitions,
workflow instances (runtime state), and API request/response models.
"""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ─── Enums ────────────────────────────────────────────────────────────────────


class WorkflowStatus(str, Enum):
    """Lifecycle states for a workflow instance."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"
    AWAITING_REVIEW = "awaiting_review"
    RETRYING = "retrying"
    CANCELLED = "cancelled"


class StepStatus(str, Enum):
    """Lifecycle states for a single workflow step."""

    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRYING = "retrying"


class StepType(str, Enum):
    """Types of workflow steps that the engine can execute."""

    VALIDATE = "validate"
    RULE_CHECK = "rule_check"
    EXTERNAL_CALL = "external_call"
    DECISION = "decision"
    NOTIFICATION = "notification"
    MANUAL_REVIEW = "manual_review"


# ─── Configuration Models (from YAML) ────────────────────────────────────────


class StepConfig(BaseModel):
    """Configuration for a single workflow step, loaded from YAML."""

    name: str = Field(..., description="Unique step identifier")
    type: StepType = Field(..., description="Type of step to execute")
    description: str = Field(default="", description="Human-readable description")
    rules: list[str] = Field(default_factory=list, description="Rule names to evaluate")
    required_fields: list[str] = Field(
        default_factory=list, description="Required input fields for validation steps"
    )
    external_service: str | None = Field(
        default=None, description="External service to call"
    )
    max_retries: int = Field(default=3, description="Max retry attempts on failure")
    retry_backoff_seconds: float = Field(default=1.0, description="Initial backoff")
    on_failure: str = Field(
        default="fail", description="Action on failure: 'fail', 'skip', 'manual_review'"
    )


class WorkflowConfig(BaseModel):
    """Configuration for a complete workflow, loaded from YAML."""

    name: str = Field(..., description="Unique workflow name")
    description: str = Field(default="", description="Human-readable description")
    version: str = Field(default="1.0", description="Configuration version")
    steps: list[StepConfig] = Field(..., description="Ordered list of steps")


# ─── Runtime Models ──────────────────────────────────────────────────────────


class StepResult(BaseModel):
    """Result of executing a single workflow step."""

    step_name: str
    step_type: StepType
    status: StepStatus
    started_at: datetime
    completed_at: datetime | None = None
    input_data: dict[str, Any] = Field(default_factory=dict)
    output_data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    retry_count: int = 0
    rule_results: list[dict[str, Any]] = Field(default_factory=list)


class WorkflowInstance(BaseModel):
    """Runtime state of a workflow instance."""

    id: str = Field(..., description="Unique workflow instance ID")
    workflow_name: str = Field(..., description="Name of the workflow config")
    status: WorkflowStatus = Field(default=WorkflowStatus.PENDING)
    current_step: int = Field(default=0, description="Index of current step")
    input_data: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(
        default_factory=dict, description="Accumulated data from step executions"
    )
    step_results: list[StepResult] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None
    idempotency_key: str | None = None
    final_decision: str | None = None
    decision_reasons: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ─── API Request / Response Models ───────────────────────────────────────────


class WorkflowStartRequest(BaseModel):
    """Request to start a new workflow."""

    workflow_name: str = Field(..., description="Name of workflow to execute")
    input_data: dict[str, Any] = Field(..., description="Input data for the workflow")
    idempotency_key: str | None = Field(
        default=None, description="Optional idempotency key to prevent duplicates"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Optional metadata"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "workflow_name": "application_approval",
                    "input_data": {
                        "applicant_name": "John Doe",
                        "credit_score": 720,
                        "annual_income": 85000,
                        "loan_amount": 25000,
                        "employment_status": "employed",
                    },
                    "idempotency_key": "app-123-v1",
                }
            ]
        }
    }


class WorkflowStatusResponse(BaseModel):
    """Response containing workflow status and details."""

    id: str
    workflow_name: str
    status: WorkflowStatus
    current_step: int
    total_steps: int
    input_data: dict[str, Any]
    step_results: list[StepResult]
    final_decision: str | None
    decision_reasons: list[str]
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class WorkflowListResponse(BaseModel):
    """Response listing available workflow definitions."""

    workflows: list[dict[str, Any]]
    total: int


class ErrorResponse(BaseModel):
    """Standard error response."""

    error: str
    detail: str
    request_id: str | None = None
