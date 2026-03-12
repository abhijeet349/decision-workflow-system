"""Tests for the Rule Evaluation Engine.

Covers: happy path, operator types, missing fields,
composite rules, severity levels, and edge cases.
"""

import pytest

from app.engine.rule_engine import RuleEngine
from app.models.rule import RuleDefinition, RuleOperator, RuleResult


class TestRuleEngine:
    """Test suite for rule evaluation."""

    # ── Happy Path ────────────────────────────────────────────────────

    def test_credit_score_passes(self, rule_engine):
        """Credit score above threshold should pass."""
        result = rule_engine.evaluate_rules(
            ["credit_score_minimum"],
            {"credit_score": 720},
        )
        assert result.all_passed is True
        assert result.passed_count == 1
        assert result.failed_count == 0

    def test_credit_score_fails(self, rule_engine):
        """Credit score below threshold should fail."""
        result = rule_engine.evaluate_rules(
            ["credit_score_minimum"],
            {"credit_score": 450},
        )
        assert result.all_passed is False
        assert result.failed_count == 1

    def test_multiple_rules_all_pass(self, rule_engine):
        """Multiple rules should all pass with valid data."""
        result = rule_engine.evaluate_rules(
            ["credit_score_minimum", "income_minimum", "employment_status_check"],
            {
                "credit_score": 750,
                "annual_income": 100000,
                "employment_status": "employed",
            },
        )
        assert result.all_passed is True
        assert result.passed_count == 3

    def test_multiple_rules_partial_failure(self, rule_engine):
        """One failing rule should cause overall failure."""
        result = rule_engine.evaluate_rules(
            ["credit_score_minimum", "income_minimum"],
            {"credit_score": 750, "annual_income": 20000},
        )
        assert result.all_passed is False
        assert result.passed_count == 1
        assert result.failed_count == 1

    # ── Operator Coverage ─────────────────────────────────────────────

    def test_in_operator(self, rule_engine):
        """IN operator should match against a list of values."""
        result = rule_engine.evaluate_rules(
            ["employment_status_check"],
            {"employment_status": "self_employed"},
        )
        assert result.all_passed is True

    def test_in_operator_fails(self, rule_engine):
        """IN operator should fail for non-matching values."""
        result = rule_engine.evaluate_rules(
            ["employment_status_check"],
            {"employment_status": "unemployed"},
        )
        assert result.all_passed is False

    def test_less_than_or_equal(self, rule_engine):
        """<= operator should pass when value is at threshold."""
        result = rule_engine.evaluate_rules(
            ["loan_amount_limit"],
            {"loan_amount": 500000},
        )
        assert result.all_passed is True

    def test_less_than_or_equal_fails(self, rule_engine):
        """<= operator should fail when value exceeds threshold."""
        result = rule_engine.evaluate_rules(
            ["loan_amount_limit"],
            {"loan_amount": 600000},
        )
        assert result.all_passed is False

    # ── Missing Fields ────────────────────────────────────────────────

    def test_missing_field(self, rule_engine):
        """Missing field should fail the rule."""
        result = rule_engine.evaluate_rules(
            ["credit_score_minimum"],
            {"applicant_name": "Test"},  # no credit_score
        )
        assert result.all_passed is False
        assert "missing" in result.results[0].message.lower()

    # ── Severity Levels ───────────────────────────────────────────────

    def test_info_severity_does_not_block(self, rule_engine):
        """Info-severity rule failure should not block workflow."""
        result = rule_engine.evaluate_rules(
            ["credit_score_excellent"],
            {"credit_score": 700},  # below 750 "excellent" threshold
        )
        # Info severity should not block — all_passed still True
        assert result.all_passed is True
        assert result.results[0].passed is False  # Rule itself didn't pass
        assert result.results[0].severity == "info"

    # ── Debt to Income Ratio ─────────────────────────────────────────

    def test_debt_to_income_passes(self, rule_engine):
        """Loan amount within 50% of income should pass."""
        result = rule_engine.evaluate_rules(
            ["debt_to_income_ratio"],
            {"loan_amount": 40000, "annual_income": 100000},
        )
        assert result.all_passed is True

    def test_debt_to_income_fails(self, rule_engine):
        """Loan amount exceeding 50% of income should fail."""
        result = rule_engine.evaluate_rules(
            ["debt_to_income_ratio"],
            {"loan_amount": 60000, "annual_income": 100000},
        )
        assert result.all_passed is False

    # ── Composite Rules ───────────────────────────────────────────────

    def test_composite_rule_and_passes(self, rule_engine):
        """Composite AND rule should pass when all sub-rules pass."""
        result = rule_engine.evaluate_composite_rule(
            "credit_worthiness",
            {
                "credit_score": 750,
                "annual_income": 90000,
                "loan_amount": 30000,
            },
        )
        assert result.all_passed is True

    def test_composite_rule_and_fails(self, rule_engine):
        """Composite AND rule should fail when any sub-rule fails."""
        result = rule_engine.evaluate_composite_rule(
            "credit_worthiness",
            {
                "credit_score": 400,
                "annual_income": 90000,
                "loan_amount": 30000,
            },
        )
        assert result.all_passed is False

    # ── Rule Result Details ───────────────────────────────────────────

    def test_rule_result_contains_details(self, rule_engine):
        """Rule result should include all evaluation details."""
        result = rule_engine.evaluate_rules(
            ["credit_score_minimum"],
            {"credit_score": 720},
        )
        rule_result = result.results[0]
        assert rule_result.rule_name == "credit_score_minimum"
        assert rule_result.field == "credit_score"
        assert rule_result.operator == ">="
        assert rule_result.expected_value == 600
        assert rule_result.actual_value == 720
        assert rule_result.passed is True

    def test_summary_string(self, rule_engine):
        """Summary should describe the evaluation outcome."""
        result = rule_engine.evaluate_rules(
            ["credit_score_minimum"],
            {"credit_score": 720},
        )
        assert "passed" in result.summary.lower()
