"""Decision explainability models.

Provides structures for producing human-readable decision traces
that explain exactly how and why a workflow reached its conclusion.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.rule import RuleResult


class StepTrace(BaseModel):
    """Trace of a single step's execution for explainability."""

    step_name: str
    step_type: str
    status: str
    duration_ms: float | None = None
    rules_evaluated: list[RuleResult] = Field(default_factory=list)
    input_snapshot: dict[str, Any] = Field(default_factory=dict)
    output_snapshot: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class DecisionExplanation(BaseModel):
    """Complete decision explanation for a workflow instance."""

    workflow_id: str
    workflow_name: str
    final_decision: str
    decision_reasons: list[str]
    confidence: str = Field(
        default="high",
        description="Confidence level: 'high', 'medium', 'low'",
    )
    input_summary: dict[str, Any] = Field(default_factory=dict)
    step_traces: list[StepTrace] = Field(default_factory=list)
    rules_summary: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @property
    def total_rules_evaluated(self) -> int:
        return sum(len(s.rules_evaluated) for s in self.step_traces)

    @property
    def total_rules_passed(self) -> int:
        return sum(
            1
            for s in self.step_traces
            for r in s.rules_evaluated
            if r.passed
        )

    @property
    def total_rules_failed(self) -> int:
        return sum(
            1
            for s in self.step_traces
            for r in s.rules_evaluated
            if not r.passed
        )
