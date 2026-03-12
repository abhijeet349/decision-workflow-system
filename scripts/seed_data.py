"""Seed Data Script.

Demonstrates the system by running example workflows
programmatically and printing the results.
"""

import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.api.dependencies import (
    get_audit_logger,
    get_workflow_engine,
)


def main():
    """Run example workflows and display results."""
    engine = get_workflow_engine()
    audit = get_audit_logger()

    examples_dir = Path(__file__).parent.parent / "examples"

    print("=" * 60)
    print("  Decision Workflow System — Seed Data Demo")
    print("=" * 60)

    for example_file in sorted(examples_dir.glob("*.json")):
        print(f"\n{'─' * 60}")
        print(f"  Running: {example_file.stem}")
        print(f"{'─' * 60}")

        payload = json.loads(example_file.read_text())

        result = engine.start_workflow(
            workflow_name=payload["workflow_name"],
            input_data=payload["input_data"],
            idempotency_key=payload.get("idempotency_key"),
            metadata=payload.get("metadata"),
        )

        print(f"\n  Workflow ID:  {result.id}")
        print(f"  Status:       {result.status.value}")
        print(f"  Decision:     {result.final_decision or 'N/A'}")
        print(f"  Steps Run:    {len(result.step_results)}")

        if result.decision_reasons:
            print(f"\n  Decision Reasons:")
            for reason in result.decision_reasons[:5]:
                print(f"    • {reason}")

        # Show audit trail summary
        trail = audit.get_trail(result.id)
        print(f"\n  Audit Entries: {trail.total_entries}")

    print(f"\n{'=' * 60}")
    print("  Demo complete!")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
