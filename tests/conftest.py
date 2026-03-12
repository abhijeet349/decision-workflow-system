"""Shared test fixtures for the Decision Workflow System."""

import os
import sys
from pathlib import Path

import pytest

# Ensure the project root is in the path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Set config dir before any imports
os.environ["CONFIG_DIR"] = str(Path(__file__).parent.parent / "config")
os.environ["PERSIST_STATE"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["LOG_FORMAT"] = "console"

from app.audit.audit_logger import AuditLogger
from app.core.idempotency import IdempotencyManager
from app.core.retry import RetryManager
from app.engine.decision_engine import DecisionEngine
from app.engine.rule_engine import RuleEngine
from app.engine.workflow_engine import WorkflowEngine
from app.services.external_service import ExternalServiceSimulator
from app.services.notification_service import NotificationService
from app.state.state_manager import StateManager
from app.workflows.loader import ConfigLoader


@pytest.fixture
def config_loader():
    """Fresh config loader pointing to the test config directory."""
    config_dir = str(Path(__file__).parent.parent / "config")
    loader = ConfigLoader(config_dir=config_dir)
    loader.load()
    return loader


@pytest.fixture
def state_manager():
    """Fresh in-memory state manager (no persistence)."""
    mgr = StateManager(persist=False)
    yield mgr
    mgr.clear_all()


@pytest.fixture
def audit_logger():
    """Fresh audit logger."""
    logger = AuditLogger()
    yield logger
    logger.clear()


@pytest.fixture
def rule_engine(config_loader):
    """Rule engine with loaded config."""
    return RuleEngine(config_loader)


@pytest.fixture
def decision_engine():
    """Decision engine instance."""
    return DecisionEngine()


@pytest.fixture
def idempotency_manager():
    """Fresh idempotency manager."""
    mgr = IdempotencyManager()
    yield mgr
    mgr.clear()


@pytest.fixture
def retry_manager():
    """Retry manager with fast backoff for tests."""
    return RetryManager(
        max_retries=2,
        backoff_seconds=0.01,
        backoff_multiplier=1.0,
    )


@pytest.fixture
def external_service():
    """External service simulator with no failures and minimal latency."""
    return ExternalServiceSimulator(failure_rate=0.0, latency_ms=0)


@pytest.fixture
def notification_service():
    """Notification service instance."""
    return NotificationService()


@pytest.fixture
def workflow_engine(
    config_loader,
    state_manager,
    rule_engine,
    decision_engine,
    audit_logger,
    idempotency_manager,
    retry_manager,
    external_service,
    notification_service,
):
    """Fully wired workflow engine for integration tests."""
    return WorkflowEngine(
        config_loader=config_loader,
        state_manager=state_manager,
        rule_engine=rule_engine,
        decision_engine=decision_engine,
        audit_logger=audit_logger,
        idempotency_manager=idempotency_manager,
        retry_manager=retry_manager,
        external_service=external_service,
        notification_service=notification_service,
    )


# ── Sample Input Data ─────────────────────────────────────────────────────────


@pytest.fixture
def valid_application_data():
    """Valid loan application input data."""
    return {
        "applicant_name": "John Doe",
        "credit_score": 720,
        "annual_income": 85000,
        "loan_amount": 25000,
        "employment_status": "employed",
    }


@pytest.fixture
def low_credit_application_data():
    """Application with credit score below threshold."""
    return {
        "applicant_name": "Bob Low",
        "credit_score": 450,
        "annual_income": 40000,
        "loan_amount": 10000,
        "employment_status": "employed",
    }


@pytest.fixture
def valid_claim_data():
    """Valid insurance claim data."""
    return {
        "claimant_name": "Jane Smith",
        "policy_number": "POL-2026-123",
        "claim_type": "auto_collision",
        "claim_amount": 4500,
        "incident_date": "2026-03-01",
    }


@pytest.fixture
def valid_onboarding_data():
    """Valid employee onboarding data."""
    return {
        "employee_name": "Alice Johnson",
        "email": "alice@company.com",
        "department": "engineering",
        "role": "senior",
        "start_date": "2026-04-01",
    }
