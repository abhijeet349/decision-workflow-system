"""API Integration Tests.

Tests the REST API endpoints using FastAPI's TestClient.
Covers: all endpoints, error handling, and response schemas.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    """FastAPI test client."""
    with TestClient(app) as c:
        yield c


class TestHealthEndpoint:
    """Test the health check endpoint."""

    def test_health_ok(self, client):
        """Health endpoint should return 200."""
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert data["version"] == "1.0.0"


class TestWorkflowListEndpoint:
    """Test the workflow listing endpoint."""

    def test_list_workflows(self, client):
        """Should return available workflow definitions."""
        resp = client.get("/workflows")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 3
        names = [w["name"] for w in data["workflows"]]
        assert "application_approval" in names
        assert "claim_processing" in names
        assert "employee_onboarding" in names


class TestRulesEndpoint:
    """Test the rules listing endpoint."""

    def test_list_rules(self, client):
        """Should return available rule definitions."""
        resp = client.get("/rules")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 5


class TestStartWorkflowEndpoint:
    """Test the workflow start endpoint."""

    def test_start_valid_workflow(self, client):
        """Valid request should start a workflow and return 201."""
        resp = client.post(
            "/workflow/start",
            json={
                "workflow_name": "application_approval",
                "input_data": {
                    "applicant_name": "Test User",
                    "credit_score": 720,
                    "annual_income": 85000,
                    "loan_amount": 25000,
                    "employment_status": "employed",
                },
                "idempotency_key": "api-test-001",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert "id" in data
        assert data["workflow_name"] == "application_approval"
        assert data["final_decision"] is not None

    def test_start_nonexistent_workflow(self, client):
        """Non-existent workflow should return 404."""
        resp = client.post(
            "/workflow/start",
            json={
                "workflow_name": "nonexistent",
                "input_data": {"test": True},
            },
        )
        assert resp.status_code == 404

    def test_start_workflow_missing_body(self, client):
        """Missing request body should return 422."""
        resp = client.post("/workflow/start", json={})
        assert resp.status_code == 422

    def test_idempotent_duplicate(self, client):
        """Duplicate idempotency key should return same workflow."""
        payload = {
            "workflow_name": "application_approval",
            "input_data": {
                "applicant_name": "Duplicate Test",
                "credit_score": 700,
                "annual_income": 60000,
                "loan_amount": 20000,
                "employment_status": "employed",
            },
            "idempotency_key": "api-dup-test-001",
        }
        resp1 = client.post("/workflow/start", json=payload)
        resp2 = client.post("/workflow/start", json=payload)

        assert resp1.status_code == 201
        assert resp2.status_code == 201
        assert resp1.json()["id"] == resp2.json()["id"]


class TestGetWorkflowEndpoint:
    """Test the workflow status endpoint."""

    def test_get_existing_workflow(self, client):
        """Should return workflow details for a valid ID."""
        # First create a workflow
        create_resp = client.post(
            "/workflow/start",
            json={
                "workflow_name": "application_approval",
                "input_data": {
                    "applicant_name": "Status Test",
                    "credit_score": 720,
                    "annual_income": 85000,
                    "loan_amount": 25000,
                    "employment_status": "employed",
                },
            },
        )
        workflow_id = create_resp.json()["id"]

        resp = client.get(f"/workflow/{workflow_id}")
        assert resp.status_code == 200
        assert resp.json()["id"] == workflow_id

    def test_get_nonexistent_workflow(self, client):
        """Non-existent workflow ID should return 404."""
        resp = client.get("/workflow/nonexistent-id")
        assert resp.status_code == 404


class TestAuditEndpoint:
    """Test the audit trail endpoint."""

    def test_get_audit_trail(self, client):
        """Should return audit trail for a workflow."""
        create_resp = client.post(
            "/workflow/start",
            json={
                "workflow_name": "application_approval",
                "input_data": {
                    "applicant_name": "Audit Test",
                    "credit_score": 720,
                    "annual_income": 85000,
                    "loan_amount": 25000,
                    "employment_status": "employed",
                },
            },
        )
        workflow_id = create_resp.json()["id"]

        resp = client.get(f"/workflow/{workflow_id}/audit")
        assert resp.status_code == 200
        data = resp.json()
        assert data["workflow_id"] == workflow_id
        assert data["total_entries"] > 0
        assert len(data["entries"]) > 0


class TestDecisionEndpoint:
    """Test the decision explanation endpoint."""

    def test_get_decision(self, client):
        """Should return decision explanation for a completed workflow."""
        create_resp = client.post(
            "/workflow/start",
            json={
                "workflow_name": "application_approval",
                "input_data": {
                    "applicant_name": "Decision Test",
                    "credit_score": 750,
                    "annual_income": 100000,
                    "loan_amount": 30000,
                    "employment_status": "employed",
                },
            },
        )
        workflow_id = create_resp.json()["id"]

        resp = client.get(f"/workflow/{workflow_id}/decision")
        assert resp.status_code == 200
        data = resp.json()
        assert data["workflow_id"] == workflow_id
        assert data["final_decision"] is not None
        assert len(data["step_traces"]) > 0
        assert "rules_summary" in data


class TestConfigReloadEndpoint:
    """Test the config reload endpoint."""

    def test_reload_config(self, client):
        """Config reload should return success."""
        resp = client.post("/config/reload")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "reloaded"
        assert data["workflows"] >= 3
