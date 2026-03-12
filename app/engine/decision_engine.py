"""Decision Engine.

Produces explainable decisions by aggregating step results
and rule evaluations into a human-readable decision trace.
"""

from datetime import datetime
from typing import Any

from app.core.logging_config import get_logger
from app.models.decision import DecisionExplanation, StepTrace
from app.models.rule import RuleResult
from app.models.workflow import StepResult, WorkflowInstance

logger = get_logger("engine.decision")


class DecisionEngine:
    """Produces explainable decisions from workflow execution data."""

    def make_decision(
        self,
        instance: WorkflowInstance,
        step_results: list[StepResult],
    ) -> tuple[str, list[str]]:
        """
        Analyze all step results and produce a final decision.

        Returns:
            Tuple of (decision_string, list_of_reasons).
        """
        reasons: list[str] = []
        has_failures = False
        has_manual_review = False

        for result in step_results:
            if result.status.value == "failed":
                has_failures = True
                reasons.append(f"Step '{result.step_name}' failed: {result.error or 'unknown error'}")
                # Include rule failures
                for rule_data in result.rule_results:
                    if not rule_data.get("passed", True):
                        reasons.append(
                            f"  → Rule '{rule_data.get('rule_name', '?')}': "
                            f"{rule_data.get('message', 'failed')}"
                        )
            elif result.status.value == "passed":
                # Record passing notes
                for rule_data in result.rule_results:
                    if rule_data.get("passed", False):
                        reasons.append(
                            f"✓ Rule '{rule_data.get('rule_name', '?')}' passed"
                        )

        if has_failures:
            decision = "rejected"
            reasons.insert(0, "Application REJECTED due to rule or step failures.")
        else:
            decision = "approved"
            reasons.insert(0, "Application APPROVED — all steps and rules passed successfully.")

        logger.info(
            "decision_made",
            workflow_id=instance.id,
            decision=decision,
            reason_count=len(reasons),
        )

        return decision, reasons

    def build_explanation(
        self,
        instance: WorkflowInstance,
    ) -> DecisionExplanation:
        """
        Build a complete decision explanation from a finished workflow.

        Returns:
            DecisionExplanation with full step traces and rule details.
        """
        step_traces: list[StepTrace] = []

        for result in instance.step_results:
            # Convert rule result dicts back to models
            rules_evaluated = []
            for rd in result.rule_results:
                rules_evaluated.append(
                    RuleResult(
                        rule_name=rd.get("rule_name", "unknown"),
                        field=rd.get("field", "unknown"),
                        operator=rd.get("operator", "unknown"),
                        expected_value=rd.get("expected_value"),
                        actual_value=rd.get("actual_value"),
                        passed=rd.get("passed", False),
                        message=rd.get("message", ""),
                        severity=rd.get("severity", "error"),
                    )
                )

            duration = None
            if result.started_at and result.completed_at:
                duration = (
                    result.completed_at - result.started_at
                ).total_seconds() * 1000

            notes: list[str] = []
            if result.error:
                notes.append(f"Error: {result.error}")
            if result.retry_count > 0:
                notes.append(f"Retried {result.retry_count} time(s)")

            step_traces.append(
                StepTrace(
                    step_name=result.step_name,
                    step_type=result.step_type.value,
                    status=result.status.value,
                    duration_ms=round(duration, 2) if duration else None,
                    rules_evaluated=rules_evaluated,
                    input_snapshot=result.input_data,
                    output_snapshot=result.output_data,
                    notes=notes,
                )
            )

        # Build rules summary
        all_rules = [r for st in step_traces for r in st.rules_evaluated]
        rules_summary = {
            "total_evaluated": len(all_rules),
            "passed": sum(1 for r in all_rules if r.passed),
            "failed": sum(1 for r in all_rules if not r.passed and r.severity == "error"),
            "warnings": sum(1 for r in all_rules if not r.passed and r.severity == "warning"),
            "info": sum(1 for r in all_rules if r.severity == "info"),
        }

        # Determine confidence
        if instance.final_decision == "approved" and rules_summary["failed"] == 0:
            confidence = "high"
        elif rules_summary["warnings"] > 0:
            confidence = "medium"
        else:
            confidence = "high"

        return DecisionExplanation(
            workflow_id=instance.id,
            workflow_name=instance.workflow_name,
            final_decision=instance.final_decision or "pending",
            decision_reasons=instance.decision_reasons,
            confidence=confidence,
            input_summary=instance.input_data,
            step_traces=step_traces,
            rules_summary=rules_summary,
            timestamp=datetime.utcnow(),
        )
