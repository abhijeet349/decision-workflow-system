"""YAML Configuration Loader.

Loads and validates workflow and rule definitions from YAML files.
Supports hot-reloading by re-reading configuration files on demand.
"""

from pathlib import Path
from typing import Any

import yaml

from app.core.config import settings
from app.core.exceptions import WorkflowConfigurationError, WorkflowNotFoundError
from app.core.logging_config import get_logger
from app.models.rule import CompositeRule, RuleDefinition
from app.models.workflow import StepConfig, StepType, WorkflowConfig

logger = get_logger("config.loader")


class ConfigLoader:
    """Loads and caches workflow and rule configurations from YAML files."""

    def __init__(self, config_dir: str | None = None):
        self._config_dir = Path(config_dir) if config_dir else settings.config_path
        self._workflows: dict[str, WorkflowConfig] = {}
        self._rules: dict[str, RuleDefinition] = {}
        self._composite_rules: dict[str, CompositeRule] = {}
        self._loaded = False

    # ── Public API ────────────────────────────────────────────────────────

    def load(self) -> None:
        """Load all configurations from YAML files."""
        self._load_workflows()
        self._load_rules()
        self._loaded = True
        logger.info(
            "configuration_loaded",
            workflows=len(self._workflows),
            rules=len(self._rules),
            composite_rules=len(self._composite_rules),
        )

    def reload(self) -> None:
        """Reload all configurations (hot-reload support)."""
        self._workflows.clear()
        self._rules.clear()
        self._composite_rules.clear()
        self.load()
        logger.info("configuration_reloaded")

    def get_workflow(self, name: str) -> WorkflowConfig:
        """Get a workflow configuration by name."""
        self._ensure_loaded()
        if name not in self._workflows:
            raise WorkflowNotFoundError(name)
        return self._workflows[name]

    def get_rule(self, name: str) -> RuleDefinition:
        """Get a rule definition by name."""
        self._ensure_loaded()
        if name not in self._rules:
            raise WorkflowConfigurationError("rule", f"Rule '{name}' not found")
        return self._rules[name]

    def get_composite_rule(self, name: str) -> CompositeRule:
        """Get a composite rule by name."""
        self._ensure_loaded()
        if name not in self._composite_rules:
            raise WorkflowConfigurationError(
                "composite_rule", f"Composite rule '{name}' not found"
            )
        return self._composite_rules[name]

    def get_rules_for_step(self, rule_names: list[str]) -> list[RuleDefinition]:
        """Get multiple rule definitions by name."""
        return [self.get_rule(name) for name in rule_names]

    def list_workflows(self) -> list[dict[str, Any]]:
        """List all available workflow definitions."""
        self._ensure_loaded()
        return [
            {
                "name": wf.name,
                "description": wf.description,
                "version": wf.version,
                "steps": len(wf.steps),
                "step_names": [s.name for s in wf.steps],
            }
            for wf in self._workflows.values()
        ]

    def list_rules(self) -> list[dict[str, Any]]:
        """List all available rule definitions."""
        self._ensure_loaded()
        return [
            {
                "name": r.name,
                "description": r.description,
                "field": r.field,
                "operator": r.operator.value,
                "value": r.value,
            }
            for r in self._rules.values()
        ]

    # ── Private Helpers ───────────────────────────────────────────────────

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            self.load()

    def _load_workflows(self) -> None:
        """Parse workflows.yaml into WorkflowConfig models."""
        path = self._config_dir / "workflows.yaml"
        if not path.exists():
            raise WorkflowConfigurationError(
                "workflow", f"Workflows file not found: {path}"
            )

        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not raw or "workflows" not in raw:
            raise WorkflowConfigurationError(
                "workflow", "No 'workflows' key found in configuration"
            )

        for wf_name, wf_data in raw["workflows"].items():
            steps = []
            for step_data in wf_data.get("steps", []):
                steps.append(
                    StepConfig(
                        name=step_data["name"],
                        type=StepType(step_data["type"]),
                        description=step_data.get("description", ""),
                        rules=step_data.get("rules", []),
                        required_fields=step_data.get("required_fields", []),
                        external_service=step_data.get("external_service"),
                        max_retries=step_data.get("max_retries", 3),
                        retry_backoff_seconds=step_data.get(
                            "retry_backoff_seconds", 1.0
                        ),
                        on_failure=step_data.get("on_failure", "fail"),
                    )
                )

            self._workflows[wf_name] = WorkflowConfig(
                name=wf_data.get("name", wf_name),
                description=wf_data.get("description", ""),
                version=wf_data.get("version", "1.0"),
                steps=steps,
            )

        logger.info("workflows_loaded", count=len(self._workflows))

    def _load_rules(self) -> None:
        """Parse rules.yaml into RuleDefinition and CompositeRule models."""
        path = self._config_dir / "rules.yaml"
        if not path.exists():
            raise WorkflowConfigurationError(
                "rule", f"Rules file not found: {path}"
            )

        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not raw or "rules" not in raw:
            raise WorkflowConfigurationError(
                "rule", "No 'rules' key found in configuration"
            )

        for rule_name, rule_data in raw["rules"].items():
            self._rules[rule_name] = RuleDefinition(
                name=rule_data.get("name", rule_name),
                description=rule_data.get("description", ""),
                field=rule_data["field"],
                operator=rule_data["operator"],
                value=rule_data["value"],
                error_message=rule_data.get("error_message", ""),
                severity=rule_data.get("severity", "error"),
            )

        # Load composite rules
        for comp_name, comp_data in raw.get("composite_rules", {}).items():
            self._composite_rules[comp_name] = CompositeRule(
                name=comp_data.get("name", comp_name),
                description=comp_data.get("description", ""),
                logic=comp_data.get("logic", "AND"),
                rules=comp_data.get("rules", []),
            )

        logger.info(
            "rules_loaded",
            rules=len(self._rules),
            composite_rules=len(self._composite_rules),
        )


# Global config loader singleton
config_loader = ConfigLoader()
