"""Workflow Orchestration Engine.

The heart of the system — orchestrates the execution of workflow steps
in sequence, coordinating rule evaluation, external service calls,
state transitions, and audit logging.
"""

import uuid
from datetime import datetime
from typing import Any

from app.audit.audit_logger import AuditLogger
from app.core.exceptions import (
    ExternalServiceError,
    RetryExhaustedError,
    StepExecutionError,
)
from app.core.idempotency import IdempotencyManager
from app.core.logging_config import get_logger
from app.core.retry import RetryManager
from app.engine.decision_engine import DecisionEngine
from app.engine.rule_engine import RuleEngine
from app.models.audit import AuditEventType
from app.models.workflow import (
    StepConfig,
    StepResult,
    StepStatus,
    StepType,
    WorkflowConfig,
    WorkflowInstance,
    WorkflowStatus,
)
from app.services.external_service import ExternalServiceSimulator
from app.services.notification_service import NotificationService
from app.state.state_manager import StateManager
from app.workflows.loader import ConfigLoader

logger = get_logger("engine.workflow")


class WorkflowEngine:
    """Orchestrates end-to-end workflow execution."""

    def __init__(
        self,
        config_loader: ConfigLoader,
        state_manager: StateManager,
        rule_engine: RuleEngine,
        decision_engine: DecisionEngine,
        audit_logger: AuditLogger,
        idempotency_manager: IdempotencyManager,
        retry_manager: RetryManager,
        external_service: ExternalServiceSimulator,
        notification_service: NotificationService,
    ):
        self._config = config_loader
        self._state = state_manager
        self._rules = rule_engine
        self._decisions = decision_engine
        self._audit = audit_logger
        self._idempotency = idempotency_manager
        self._retry = retry_manager
        self._external = external_service
        self._notifications = notification_service

    # ── Public API ────────────────────────────────────────────────────────

    def start_workflow(
        self,
        workflow_name: str,
        input_data: dict[str, Any],
        idempotency_key: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> WorkflowInstance:
        """
        Start a new workflow execution.

        1. Check idempotency
        2. Load workflow config
        3. Create instance
        4. Execute all steps
        5. Produce decision
        """
        workflow_id = str(uuid.uuid4())

        # ── Idempotency Check ─────────────────────────────────────────
        existing_id = self._idempotency.check_and_register(
            idempotency_key, workflow_id
        )
        if existing_id:
            self._audit.log_event(
                workflow_id=existing_id,
                event_type=AuditEventType.IDEMPOTENCY_HIT,
                details={"idempotency_key": idempotency_key},
            )
            return self._state.get(existing_id)

        # ── Load Config ───────────────────────────────────────────────
        config = self._config.get_workflow(workflow_name)

        # ── Create Instance ───────────────────────────────────────────
        instance = WorkflowInstance(
            id=workflow_id,
            workflow_name=workflow_name,
            status=WorkflowStatus.PENDING,
            input_data=input_data,
            idempotency_key=idempotency_key,
            metadata=metadata or {},
        )
        self._state.create(instance)

        self._audit.log_event(
            workflow_id=workflow_id,
            event_type=AuditEventType.WORKFLOW_STARTED,
            details={
                "workflow_name": workflow_name,
                "input_fields": list(input_data.keys()),
                "idempotency_key": idempotency_key,
            },
        )

        # ── Execute ──────────────────────────────────────────────────
        instance = self._execute_workflow(instance, config)

        return instance

    def retry_workflow(self, workflow_id: str) -> WorkflowInstance:
        """Retry a failed workflow from the failed step."""
        instance = self._state.get(workflow_id)

        if instance.status not in (
            WorkflowStatus.FAILED,
            WorkflowStatus.AWAITING_REVIEW,
        ):
            from app.core.exceptions import WorkflowStateError

            raise WorkflowStateError(
                workflow_id, instance.status.value, "retry"
            )

        config = self._config.get_workflow(instance.workflow_name)

        self._audit.log_event(
            workflow_id=workflow_id,
            event_type=AuditEventType.WORKFLOW_RETRY,
            details={"retry_from_step": instance.current_step},
        )

        previous_status = instance.status.value
        instance.status = WorkflowStatus.RETRYING
        instance.updated_at = datetime.utcnow()
        self._state.update(instance)

        # Re-execute from current step
        instance = self._execute_workflow(instance, config, resume=True)
        return instance

    def get_decision_explanation(self, workflow_id: str):
        """Get the full decision explanation for a workflow."""
        instance = self._state.get(workflow_id)
        return self._decisions.build_explanation(instance)

    # ── Private Execution Logic ───────────────────────────────────────────

    def _execute_workflow(
        self,
        instance: WorkflowInstance,
        config: WorkflowConfig,
        resume: bool = False,
    ) -> WorkflowInstance:
        """Execute workflow steps sequentially."""
        # Transition to RUNNING
        if instance.status in (WorkflowStatus.PENDING, WorkflowStatus.RETRYING):
            prev = instance.status.value
            instance.status = WorkflowStatus.RUNNING
            instance.updated_at = datetime.utcnow()
            self._state.update(instance)

            self._audit.log_event(
                workflow_id=instance.id,
                event_type=AuditEventType.STATE_TRANSITION,
                details={"from": prev, "to": "running"},
                previous_state=prev,
                new_state="running",
            )

        start_step = instance.current_step if resume else 0

        for step_index in range(start_step, len(config.steps)):
            step_config = config.steps[step_index]
            instance.current_step = step_index

            try:
                step_result = self._execute_step(
                    instance, step_config, step_index
                )

                # Handle step failure based on on_failure config
                if step_result.status == StepStatus.FAILED:
                    if step_config.on_failure == "skip":
                        step_result.status = StepStatus.SKIPPED
                        logger.info(
                            "step_skipped_on_failure",
                            step=step_config.name,
                            workflow_id=instance.id,
                        )
                    elif step_config.on_failure == "manual_review":
                        instance.status = WorkflowStatus.AWAITING_REVIEW
                        instance.updated_at = datetime.utcnow()

                        # Still record step result
                        if resume and step_index < len(instance.step_results):
                            instance.step_results[step_index] = step_result
                        else:
                            instance.step_results.append(step_result)

                        self._state.update(instance)
                        self._audit.log_event(
                            workflow_id=instance.id,
                            event_type=AuditEventType.MANUAL_REVIEW_REQUIRED,
                            step_name=step_config.name,
                            details={"reason": step_result.error},
                        )
                        return instance
                    else:
                        # Default: fail the workflow
                        instance.status = WorkflowStatus.FAILED
                        instance.final_decision = "rejected"
                        instance.decision_reasons = [
                            f"Workflow failed at step '{step_config.name}': "
                            f"{step_result.error}"
                        ]
                        instance.updated_at = datetime.utcnow()

                        if resume and step_index < len(instance.step_results):
                            instance.step_results[step_index] = step_result
                        else:
                            instance.step_results.append(step_result)

                        self._state.update(instance)
                        self._audit.log_event(
                            workflow_id=instance.id,
                            event_type=AuditEventType.WORKFLOW_FAILED,
                            step_name=step_config.name,
                            details={"error": step_result.error},
                            previous_state="running",
                            new_state="failed",
                        )
                        return instance

                # Record successful step result
                if resume and step_index < len(instance.step_results):
                    instance.step_results[step_index] = step_result
                else:
                    instance.step_results.append(step_result)
                self._state.update(instance)

            except Exception as e:
                logger.error(
                    "step_execution_exception",
                    step=step_config.name,
                    error=str(e),
                    workflow_id=instance.id,
                )
                instance.status = WorkflowStatus.FAILED
                instance.updated_at = datetime.utcnow()
                self._state.update(instance)
                self._audit.log_event(
                    workflow_id=instance.id,
                    event_type=AuditEventType.WORKFLOW_FAILED,
                    step_name=step_config.name,
                    details={"error": str(e)},
                )
                return instance

        # ── All steps passed → produce final decision ─────────────────
        decision, reasons = self._decisions.make_decision(
            instance, instance.step_results
        )
        instance.final_decision = decision
        instance.decision_reasons = reasons

        if decision == "approved":
            instance.status = WorkflowStatus.COMPLETED
        else:
            instance.status = WorkflowStatus.REJECTED

        instance.completed_at = datetime.utcnow()
        instance.updated_at = datetime.utcnow()
        self._state.update(instance)

        event_type = (
            AuditEventType.WORKFLOW_COMPLETED
            if decision == "approved"
            else AuditEventType.WORKFLOW_REJECTED
        )
        self._audit.log_event(
            workflow_id=instance.id,
            event_type=event_type,
            details={"decision": decision, "reasons": reasons},
            previous_state="running",
            new_state=instance.status.value,
        )
        self._audit.log_event(
            workflow_id=instance.id,
            event_type=AuditEventType.DECISION_MADE,
            details={"decision": decision, "reasons": reasons},
        )

        return instance

    def _execute_step(
        self,
        instance: WorkflowInstance,
        step_config: StepConfig,
        step_index: int,
    ) -> StepResult:
        """Execute a single workflow step."""
        started_at = datetime.utcnow()

        self._audit.log_event(
            workflow_id=instance.id,
            event_type=AuditEventType.STEP_STARTED,
            step_name=step_config.name,
            details={"step_type": step_config.type.value, "step_index": step_index},
        )

        logger.info(
            "step_executing",
            step=step_config.name,
            type=step_config.type.value,
            workflow_id=instance.id,
        )

        try:
            match step_config.type:
                case StepType.VALIDATE:
                    result = self._execute_validate(instance, step_config)
                case StepType.RULE_CHECK:
                    result = self._execute_rule_check(instance, step_config)
                case StepType.EXTERNAL_CALL:
                    result = self._execute_external_call(instance, step_config)
                case StepType.DECISION:
                    result = self._execute_decision_step(instance, step_config)
                case StepType.NOTIFICATION:
                    result = self._execute_notification(instance, step_config)
                case StepType.MANUAL_REVIEW:
                    result = self._execute_manual_review(instance, step_config)
                case _:
                    raise StepExecutionError(
                        step_config.name,
                        f"Unknown step type: {step_config.type}",
                    )

            result.started_at = started_at
            result.completed_at = datetime.utcnow()

            audit_event = (
                AuditEventType.STEP_COMPLETED
                if result.status == StepStatus.PASSED
                else AuditEventType.STEP_FAILED
            )
            self._audit.log_event(
                workflow_id=instance.id,
                event_type=audit_event,
                step_name=step_config.name,
                details={
                    "status": result.status.value,
                    "output": result.output_data,
                },
            )

            return result

        except Exception as e:
            return StepResult(
                step_name=step_config.name,
                step_type=step_config.type,
                status=StepStatus.FAILED,
                started_at=started_at,
                completed_at=datetime.utcnow(),
                error=str(e),
            )

    # ── Step Type Implementations ─────────────────────────────────────────

    def _execute_validate(
        self, instance: WorkflowInstance, step: StepConfig
    ) -> StepResult:
        """Validate required fields are present in input data."""
        missing = [
            f for f in step.required_fields if f not in instance.input_data
        ]

        if missing:
            return StepResult(
                step_name=step.name,
                step_type=step.type,
                status=StepStatus.FAILED,
                started_at=datetime.utcnow(),
                input_data={"required_fields": step.required_fields},
                output_data={"missing_fields": missing},
                error=f"Missing required fields: {', '.join(missing)}",
            )

        return StepResult(
            step_name=step.name,
            step_type=step.type,
            status=StepStatus.PASSED,
            started_at=datetime.utcnow(),
            input_data={"required_fields": step.required_fields},
            output_data={"all_fields_present": True, "field_count": len(step.required_fields)},
        )

    def _execute_rule_check(
        self, instance: WorkflowInstance, step: StepConfig
    ) -> StepResult:
        """Evaluate business rules against workflow data."""
        rule_set_result = self._rules.evaluate_rules(
            step.rules, instance.input_data, instance.context
        )

        # Log individual rule evaluations
        for r in rule_set_result.results:
            self._audit.log_event(
                workflow_id=instance.id,
                event_type=(
                    AuditEventType.RULE_PASSED
                    if r.passed
                    else AuditEventType.RULE_FAILED
                ),
                step_name=step.name,
                details={
                    "rule_name": r.rule_name,
                    "field": r.field,
                    "operator": r.operator,
                    "expected": r.expected_value,
                    "actual": r.actual_value,
                    "passed": r.passed,
                    "message": r.message,
                    "severity": r.severity,
                },
            )

        rule_results_dicts = [r.model_dump() for r in rule_set_result.results]

        if rule_set_result.all_passed:
            # Merge any rule output into context
            instance.context[f"{step.name}_result"] = "passed"
            return StepResult(
                step_name=step.name,
                step_type=step.type,
                status=StepStatus.PASSED,
                started_at=datetime.utcnow(),
                input_data=instance.input_data,
                output_data={
                    "summary": rule_set_result.summary,
                    "passed": rule_set_result.passed_count,
                    "total": rule_set_result.total_rules,
                },
                rule_results=rule_results_dicts,
            )
        else:
            failed_rules = [
                r.message
                for r in rule_set_result.results
                if not r.passed and r.severity == "error"
            ]
            return StepResult(
                step_name=step.name,
                step_type=step.type,
                status=StepStatus.FAILED,
                started_at=datetime.utcnow(),
                input_data=instance.input_data,
                output_data={
                    "summary": rule_set_result.summary,
                    "failed_rules": failed_rules,
                },
                error=f"Rule check failed: {'; '.join(failed_rules)}",
                rule_results=rule_results_dicts,
            )

    def _execute_external_call(
        self, instance: WorkflowInstance, step: StepConfig
    ) -> StepResult:
        """Execute an external service call with retry logic."""
        service_name = step.external_service or step.name

        try:
            result, retry_count = self._retry.execute_with_retry(
                self._external.call,
                service_name,
                instance.input_data,
                step_name=step.name,
                max_retries=step.max_retries,
                backoff=step.retry_backoff_seconds,
            )

            if retry_count > 0:
                self._audit.log_event(
                    workflow_id=instance.id,
                    event_type=AuditEventType.STEP_RETRYING,
                    step_name=step.name,
                    details={"retry_count": retry_count},
                )

            # Store external result in context
            instance.context[service_name] = result

            self._audit.log_event(
                workflow_id=instance.id,
                event_type=AuditEventType.EXTERNAL_CALL_COMPLETED,
                step_name=step.name,
                details={"service": service_name, "result": result},
            )

            passed = result.get("passed", True)
            return StepResult(
                step_name=step.name,
                step_type=step.type,
                status=StepStatus.PASSED if passed else StepStatus.FAILED,
                started_at=datetime.utcnow(),
                input_data={"service": service_name},
                output_data=result,
                retry_count=retry_count,
                error=None if passed else f"Service '{service_name}' returned negative result",
            )

        except (RetryExhaustedError, ExternalServiceError) as e:
            self._audit.log_event(
                workflow_id=instance.id,
                event_type=AuditEventType.EXTERNAL_CALL_FAILED,
                step_name=step.name,
                details={"service": service_name, "error": str(e)},
            )
            return StepResult(
                step_name=step.name,
                step_type=step.type,
                status=StepStatus.FAILED,
                started_at=datetime.utcnow(),
                error=str(e),
                output_data={"service": service_name, "error": str(e)},
            )

    def _execute_decision_step(
        self, instance: WorkflowInstance, step: StepConfig
    ) -> StepResult:
        """Execute any final rules and prepare for decision."""
        if step.rules:
            rule_result = self._rules.evaluate_rules(
                step.rules, instance.input_data, instance.context
            )
            rule_results_dicts = [r.model_dump() for r in rule_result.results]

            if not rule_result.all_passed:
                failed_msgs = [
                    r.message
                    for r in rule_result.results
                    if not r.passed and r.severity == "error"
                ]
                return StepResult(
                    step_name=step.name,
                    step_type=step.type,
                    status=StepStatus.FAILED,
                    started_at=datetime.utcnow(),
                    output_data={"summary": rule_result.summary},
                    error=f"Decision rules failed: {'; '.join(failed_msgs)}",
                    rule_results=rule_results_dicts,
                )

            return StepResult(
                step_name=step.name,
                step_type=step.type,
                status=StepStatus.PASSED,
                started_at=datetime.utcnow(),
                output_data={"summary": rule_result.summary, "decision_ready": True},
                rule_results=rule_results_dicts,
            )

        return StepResult(
            step_name=step.name,
            step_type=step.type,
            status=StepStatus.PASSED,
            started_at=datetime.utcnow(),
            output_data={"decision_ready": True},
        )

    def _execute_notification(
        self, instance: WorkflowInstance, step: StepConfig
    ) -> StepResult:
        """Send a notification as part of the workflow."""
        recipient = instance.input_data.get(
            "applicant_name",
            instance.input_data.get(
                "claimant_name",
                instance.input_data.get("employee_name", "Unknown"),
            ),
        )

        result = self._notifications.notify_workflow_result(
            workflow_name=instance.workflow_name,
            workflow_id=instance.id,
            decision=instance.final_decision or "pending",
            recipient_name=recipient,
        )

        return StepResult(
            step_name=step.name,
            step_type=step.type,
            status=StepStatus.PASSED,
            started_at=datetime.utcnow(),
            output_data=result,
        )

    def _execute_manual_review(
        self, instance: WorkflowInstance, step: StepConfig
    ) -> StepResult:
        """Route workflow to manual review."""
        return StepResult(
            step_name=step.name,
            step_type=step.type,
            status=StepStatus.FAILED,
            started_at=datetime.utcnow(),
            output_data={"requires_manual_review": True},
            error="Step requires manual review",
        )
