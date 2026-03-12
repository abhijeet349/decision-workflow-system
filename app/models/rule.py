"""Rule data models.

Defines the structures for configurable rules that can be loaded
from YAML and evaluated against workflow input data.
"""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class RuleOperator(str, Enum):
    """Supported comparison operators for rule evaluation."""

    GREATER_THAN = ">"
    GREATER_THAN_OR_EQUAL = ">="
    LESS_THAN = "<"
    LESS_THAN_OR_EQUAL = "<="
    EQUAL = "=="
    NOT_EQUAL = "!="
    IN = "in"
    NOT_IN = "not_in"
    CONTAINS = "contains"
    BETWEEN = "between"


class RuleDefinition(BaseModel):
    """A single rule definition loaded from configuration."""

    name: str = Field(..., description="Unique rule identifier")
    description: str = Field(default="", description="Human-readable description")
    field: str = Field(..., description="Input data field to evaluate")
    operator: RuleOperator = Field(..., description="Comparison operator")
    value: Any = Field(..., description="Threshold or comparison value")
    error_message: str = Field(
        default="", description="Message when rule fails"
    )
    severity: str = Field(
        default="error", description="Rule failure severity: 'error', 'warning', 'info'"
    )


class CompositeRule(BaseModel):
    """A composite rule combining multiple rules with AND/OR logic."""

    name: str = Field(..., description="Composite rule identifier")
    description: str = Field(default="")
    logic: str = Field(default="AND", description="Combination logic: 'AND' or 'OR'")
    rules: list[str] = Field(..., description="List of rule names to combine")


class RuleResult(BaseModel):
    """Result of evaluating a single rule."""

    rule_name: str
    field: str
    operator: str
    expected_value: Any
    actual_value: Any
    passed: bool
    message: str
    severity: str = "error"


class RuleSetResult(BaseModel):
    """Result of evaluating a set of rules."""

    all_passed: bool
    total_rules: int
    passed_count: int
    failed_count: int
    warning_count: int
    results: list[RuleResult]
    summary: str
