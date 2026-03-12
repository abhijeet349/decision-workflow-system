"""Rule Evaluation Engine.

Evaluates configurable business rules against workflow input data.
Supports multiple operators, composite rules, and produces detailed
results for decision explainability.
"""

from typing import Any

from app.core.exceptions import RuleEvaluationError
from app.core.logging_config import get_logger
from app.models.rule import (
    CompositeRule,
    RuleDefinition,
    RuleOperator,
    RuleResult,
    RuleSetResult,
)
from app.workflows.loader import ConfigLoader

logger = get_logger("engine.rules")


class RuleEngine:
    """Evaluates business rules loaded from YAML configuration."""

    def __init__(self, config_loader: ConfigLoader):
        self._config = config_loader

    # ── Public API ────────────────────────────────────────────────────────

    def evaluate_rules(
        self,
        rule_names: list[str],
        input_data: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> RuleSetResult:
        """
        Evaluate a list of rules against the provided input data.

        Args:
            rule_names: Names of rules to evaluate (from rules.yaml).
            input_data: The workflow input data to evaluate against.
            context: Optional accumulated context from previous steps.

        Returns:
            RuleSetResult with pass/fail for each rule and a summary.
        """
        merged_data = {**(context or {}), **input_data}
        results: list[RuleResult] = []

        for rule_name in rule_names:
            try:
                rule_def = self._config.get_rule(rule_name)
                result = self._evaluate_single_rule(rule_def, merged_data)
                results.append(result)
                logger.info(
                    "rule_evaluated",
                    rule=rule_name,
                    passed=result.passed,
                    field=rule_def.field,
                    severity=rule_def.severity,
                )
            except Exception as e:
                logger.error("rule_evaluation_error", rule=rule_name, error=str(e))
                results.append(
                    RuleResult(
                        rule_name=rule_name,
                        field="unknown",
                        operator="unknown",
                        expected_value=None,
                        actual_value=None,
                        passed=False,
                        message=f"Evaluation error: {str(e)}",
                        severity="error",
                    )
                )

        # Count results by status (only error-severity failures block)
        error_failures = [
            r for r in results if not r.passed and r.severity == "error"
        ]
        warnings = [r for r in results if not r.passed and r.severity == "warning"]
        passed = [r for r in results if r.passed]

        all_passed = len(error_failures) == 0
        summary = self._build_summary(passed, error_failures, warnings)

        return RuleSetResult(
            all_passed=all_passed,
            total_rules=len(results),
            passed_count=len(passed),
            failed_count=len(error_failures),
            warning_count=len(warnings),
            results=results,
            summary=summary,
        )

    def evaluate_composite_rule(
        self,
        composite_name: str,
        input_data: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> RuleSetResult:
        """Evaluate a composite rule (AND/OR combination of rules)."""
        composite = self._config.get_composite_rule(composite_name)
        result = self.evaluate_rules(composite.rules, input_data, context)

        if composite.logic == "OR":
            # For OR logic, at least one rule must pass
            any_passed = any(r.passed for r in result.results)
            result.all_passed = any_passed
            result.summary = (
                f"Composite rule '{composite_name}' (OR): "
                f"{'PASSED' if any_passed else 'FAILED'} — "
                f"{result.passed_count}/{result.total_rules} rules passed"
            )

        return result

    # ── Private helpers ───────────────────────────────────────────────────

    def _evaluate_single_rule(
        self, rule: RuleDefinition, data: dict[str, Any]
    ) -> RuleResult:
        """Evaluate a single rule against the data."""
        field_value = data.get(rule.field)

        if field_value is None:
            return RuleResult(
                rule_name=rule.name,
                field=rule.field,
                operator=rule.operator.value,
                expected_value=rule.value,
                actual_value=None,
                passed=False,
                message=f"Field '{rule.field}' is missing from input data",
                severity=rule.severity,
            )

        # Special handling for debt_to_income_ratio:
        # The rule value is a ratio, so compare loan_amount / annual_income
        if rule.name == "debt_to_income_ratio":
            annual_income = data.get("annual_income", 0)
            if annual_income > 0:
                field_value = data.get("loan_amount", 0) / annual_income
            else:
                field_value = float("inf")

        passed = self._compare(field_value, rule.operator, rule.value)

        if passed:
            message = (
                f"✓ {rule.description or rule.name}: "
                f"{rule.field}={field_value} {rule.operator.value} {rule.value}"
            )
        else:
            message = rule.error_message or (
                f"✗ {rule.name}: {rule.field}={field_value} "
                f"failed {rule.operator.value} {rule.value}"
            )

        return RuleResult(
            rule_name=rule.name,
            field=rule.field,
            operator=rule.operator.value,
            expected_value=rule.value,
            actual_value=field_value,
            passed=passed,
            message=message,
            severity=rule.severity,
        )

    @staticmethod
    def _compare(actual: Any, operator: RuleOperator, expected: Any) -> bool:
        """Perform the comparison operation."""
        try:
            match operator:
                case RuleOperator.GREATER_THAN:
                    return actual > expected
                case RuleOperator.GREATER_THAN_OR_EQUAL:
                    return actual >= expected
                case RuleOperator.LESS_THAN:
                    return actual < expected
                case RuleOperator.LESS_THAN_OR_EQUAL:
                    return actual <= expected
                case RuleOperator.EQUAL:
                    return actual == expected
                case RuleOperator.NOT_EQUAL:
                    return actual != expected
                case RuleOperator.IN:
                    return actual in expected
                case RuleOperator.NOT_IN:
                    return actual not in expected
                case RuleOperator.CONTAINS:
                    return expected in actual
                case RuleOperator.BETWEEN:
                    if isinstance(expected, list) and len(expected) == 2:
                        return expected[0] <= actual <= expected[1]
                    return False
                case _:
                    raise RuleEvaluationError(
                        "unknown", f"Unsupported operator: {operator}"
                    )
        except TypeError as e:
            raise RuleEvaluationError(
                "comparison",
                f"Type error comparing {actual} {operator.value} {expected}: {e}",
            )

    @staticmethod
    def _build_summary(
        passed: list[RuleResult],
        failed: list[RuleResult],
        warnings: list[RuleResult],
    ) -> str:
        """Build a human-readable summary of rule evaluation."""
        parts = [f"{len(passed)} passed"]
        if failed:
            parts.append(f"{len(failed)} failed")
        if warnings:
            parts.append(f"{len(warnings)} warnings")
        status = "ALL PASSED" if not failed else "BLOCKED"
        return f"Rules evaluation {status}: {', '.join(parts)}"
