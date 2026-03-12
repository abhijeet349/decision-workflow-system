"""Custom exceptions for the Decision Workflow System.

Provides a hierarchy of domain-specific exceptions for clear error handling
across the workflow engine, rule engine, and API layers.
"""


class WorkflowSystemError(Exception):
    """Base exception for all workflow system errors."""

    def __init__(self, message: str, details: dict | None = None):
        self.message = message
        self.details = details or {}
        super().__init__(self.message)


class WorkflowNotFoundError(WorkflowSystemError):
    """Raised when a workflow definition or instance is not found."""

    def __init__(self, workflow_id: str):
        super().__init__(
            message=f"Workflow not found: {workflow_id}",
            details={"workflow_id": workflow_id},
        )


class WorkflowAlreadyExistsError(WorkflowSystemError):
    """Raised when attempting to create a duplicate workflow instance."""

    def __init__(self, workflow_id: str):
        super().__init__(
            message=f"Workflow instance already exists: {workflow_id}",
            details={"workflow_id": workflow_id},
        )


class WorkflowConfigurationError(WorkflowSystemError):
    """Raised when workflow or rule configuration is invalid."""

    def __init__(self, config_type: str, detail: str):
        super().__init__(
            message=f"Invalid {config_type} configuration: {detail}",
            details={"config_type": config_type, "detail": detail},
        )


class RuleEvaluationError(WorkflowSystemError):
    """Raised when a rule fails to evaluate."""

    def __init__(self, rule_name: str, reason: str):
        super().__init__(
            message=f"Rule evaluation failed for '{rule_name}': {reason}",
            details={"rule_name": rule_name, "reason": reason},
        )


class StepExecutionError(WorkflowSystemError):
    """Raised when a workflow step fails during execution."""

    def __init__(self, step_name: str, reason: str):
        super().__init__(
            message=f"Step execution failed for '{step_name}': {reason}",
            details={"step_name": step_name, "reason": reason},
        )


class ExternalServiceError(WorkflowSystemError):
    """Raised when an external service call fails."""

    def __init__(self, service_name: str, reason: str):
        super().__init__(
            message=f"External service '{service_name}' failed: {reason}",
            details={"service_name": service_name, "reason": reason},
        )


class IdempotencyConflictError(WorkflowSystemError):
    """Raised when a duplicate request is detected via idempotency key."""

    def __init__(self, idempotency_key: str, existing_workflow_id: str):
        super().__init__(
            message=f"Duplicate request detected for idempotency key: {idempotency_key}",
            details={
                "idempotency_key": idempotency_key,
                "existing_workflow_id": existing_workflow_id,
            },
        )


class RetryExhaustedError(WorkflowSystemError):
    """Raised when all retry attempts have been exhausted."""

    def __init__(self, step_name: str, max_retries: int):
        super().__init__(
            message=f"Retry exhausted for step '{step_name}' after {max_retries} attempts",
            details={"step_name": step_name, "max_retries": max_retries},
        )


class WorkflowStateError(WorkflowSystemError):
    """Raised when a workflow is in an invalid state for the requested operation."""

    def __init__(self, workflow_id: str, current_state: str, operation: str):
        super().__init__(
            message=f"Cannot {operation} workflow '{workflow_id}' in state '{current_state}'",
            details={
                "workflow_id": workflow_id,
                "current_state": current_state,
                "operation": operation,
            },
        )
