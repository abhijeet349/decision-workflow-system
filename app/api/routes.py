"""REST API Routes.

Defines all HTTP endpoints for the Decision Workflow System.
Each endpoint delegates to the appropriate engine/service via
dependency injection.
"""

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.api.dependencies import (
    get_audit_logger,
    get_config_loader,
    get_state_manager,
    get_workflow_engine,
)
from app.core.exceptions import (
    IdempotencyConflictError,
    WorkflowNotFoundError,
    WorkflowStateError,
    WorkflowSystemError,
)
from app.models.workflow import (
    WorkflowListResponse,
    WorkflowStartRequest,
    WorkflowStatusResponse,
    WorkflowStatus,
)

router = APIRouter()


# ── Workflow Lifecycle ────────────────────────────────────────────────────────


@router.post("/workflow/start", response_model=WorkflowStatusResponse, status_code=201)
async def start_workflow(request: WorkflowStartRequest):
    """
    Start a new workflow execution.

    Accepts workflow name, input data, and optional idempotency key.
    Returns the workflow instance with status and step results.
    """
    engine = get_workflow_engine()

    try:
        instance = engine.start_workflow(
            workflow_name=request.workflow_name,
            input_data=request.input_data,
            idempotency_key=request.idempotency_key,
            metadata=request.metadata,
        )

        config = get_config_loader().get_workflow(request.workflow_name)

        return WorkflowStatusResponse(
            id=instance.id,
            workflow_name=instance.workflow_name,
            status=instance.status,
            current_step=instance.current_step,
            total_steps=len(config.steps),
            input_data=instance.input_data,
            step_results=instance.step_results,
            final_decision=instance.final_decision,
            decision_reasons=instance.decision_reasons,
            created_at=instance.created_at,
            updated_at=instance.updated_at,
            completed_at=instance.completed_at,
        )
    except WorkflowNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.message)
    except IdempotencyConflictError as e:
        raise HTTPException(status_code=409, detail=e.message)
    except WorkflowSystemError as e:
        raise HTTPException(status_code=400, detail=e.message)


@router.get("/workflow/{workflow_id}", response_model=WorkflowStatusResponse)
async def get_workflow_status(workflow_id: str):
    """Get the current status of a workflow instance."""
    try:
        state = get_state_manager()
        instance = state.get(workflow_id)
        config = get_config_loader().get_workflow(instance.workflow_name)

        return WorkflowStatusResponse(
            id=instance.id,
            workflow_name=instance.workflow_name,
            status=instance.status,
            current_step=instance.current_step,
            total_steps=len(config.steps),
            input_data=instance.input_data,
            step_results=instance.step_results,
            final_decision=instance.final_decision,
            decision_reasons=instance.decision_reasons,
            created_at=instance.created_at,
            updated_at=instance.updated_at,
            completed_at=instance.completed_at,
        )
    except WorkflowNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.message)


@router.post("/workflow/{workflow_id}/retry", response_model=WorkflowStatusResponse)
async def retry_workflow(workflow_id: str):
    """
    Retry a failed or awaiting-review workflow from its last failed step.
    """
    try:
        engine = get_workflow_engine()
        instance = engine.retry_workflow(workflow_id)
        config = get_config_loader().get_workflow(instance.workflow_name)

        return WorkflowStatusResponse(
            id=instance.id,
            workflow_name=instance.workflow_name,
            status=instance.status,
            current_step=instance.current_step,
            total_steps=len(config.steps),
            input_data=instance.input_data,
            step_results=instance.step_results,
            final_decision=instance.final_decision,
            decision_reasons=instance.decision_reasons,
            created_at=instance.created_at,
            updated_at=instance.updated_at,
            completed_at=instance.completed_at,
        )
    except WorkflowNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.message)
    except WorkflowStateError as e:
        raise HTTPException(status_code=409, detail=e.message)
    except WorkflowSystemError as e:
        raise HTTPException(status_code=400, detail=e.message)


# ── Audit ─────────────────────────────────────────────────────────────────────


@router.get("/workflow/{workflow_id}/audit")
async def get_audit_trail(workflow_id: str):
    """Get the complete audit trail for a workflow instance."""
    try:
        # Verify workflow exists
        get_state_manager().get(workflow_id)
        trail = get_audit_logger().get_trail(workflow_id)
        return trail.model_dump(mode="json")
    except WorkflowNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.message)


# ── Decision Explainability ───────────────────────────────────────────────────


@router.get("/workflow/{workflow_id}/decision")
async def get_decision_explanation(workflow_id: str):
    """
    Get a detailed decision explanation showing the full trace:
    input → rules evaluated → rules passed/failed → final decision.
    """
    try:
        engine = get_workflow_engine()
        explanation = engine.get_decision_explanation(workflow_id)
        return explanation.model_dump(mode="json")
    except WorkflowNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.message)


# ── Configuration ─────────────────────────────────────────────────────────────


@router.get("/workflows", response_model=WorkflowListResponse)
async def list_workflows():
    """List all available workflow definitions."""
    loader = get_config_loader()
    workflows = loader.list_workflows()
    return WorkflowListResponse(workflows=workflows, total=len(workflows))


@router.get("/rules")
async def list_rules():
    """List all available rule definitions."""
    loader = get_config_loader()
    return {"rules": loader.list_rules(), "total": len(loader.list_rules())}


@router.post("/config/reload")
async def reload_config():
    """Hot-reload workflow and rule configurations from YAML files."""
    loader = get_config_loader()
    loader.reload()
    return {
        "status": "reloaded",
        "workflows": len(loader.list_workflows()),
        "rules": len(loader.list_rules()),
    }


# ── Health ────────────────────────────────────────────────────────────────────


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "decision-workflow-system",
        "version": "1.0.0",
    }
