"""Dependency injection for FastAPI routes.

Provides shared instances of all system components, wired together
in a single place for clean dependency management.
"""

from functools import lru_cache

from app.audit.audit_logger import AuditLogger, audit_logger
from app.core.idempotency import IdempotencyManager, idempotency_manager
from app.core.retry import RetryManager, retry_manager
from app.engine.decision_engine import DecisionEngine
from app.engine.rule_engine import RuleEngine
from app.engine.workflow_engine import WorkflowEngine
from app.services.external_service import ExternalServiceSimulator, external_service
from app.services.notification_service import NotificationService, notification_service
from app.state.state_manager import StateManager, state_manager
from app.workflows.loader import ConfigLoader, config_loader


@lru_cache()
def get_config_loader() -> ConfigLoader:
    """Get the global config loader."""
    config_loader.load()
    return config_loader


@lru_cache()
def get_state_manager() -> StateManager:
    """Get the global state manager."""
    return state_manager


@lru_cache()
def get_audit_logger() -> AuditLogger:
    """Get the global audit logger."""
    return audit_logger


@lru_cache()
def get_rule_engine() -> RuleEngine:
    """Get the rule engine with config loader."""
    return RuleEngine(get_config_loader())


@lru_cache()
def get_decision_engine() -> DecisionEngine:
    """Get the decision engine."""
    return DecisionEngine()


@lru_cache()
def get_workflow_engine() -> WorkflowEngine:
    """Get the workflow engine with all dependencies wired."""
    return WorkflowEngine(
        config_loader=get_config_loader(),
        state_manager=get_state_manager(),
        rule_engine=get_rule_engine(),
        decision_engine=get_decision_engine(),
        audit_logger=get_audit_logger(),
        idempotency_manager=idempotency_manager,
        retry_manager=retry_manager,
        external_service=external_service,
        notification_service=notification_service,
    )
