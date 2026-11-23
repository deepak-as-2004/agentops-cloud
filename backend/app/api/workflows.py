"""Workflow API routes."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Workflow, WorkflowRun, WorkflowStatus, ExecutionStatus, Membership
from app.schemas import (
    WorkflowCreateRequest, WorkflowUpdateRequest,
    WorkflowResponse, WorkflowRunResponse,
)
from app.dependencies import get_org_membership, require_developer

router = APIRouter(prefix="/api/orgs/{org_id}/workflows", tags=["Workflows"])


@router.post("", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    org_id: str,
    req: WorkflowCreateRequest,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Create a new workflow."""
    workflow = Workflow(
        org_id=org_id,
        name=req.name,
        description=req.description,
        definition=req.definition,
    )
    db.add(workflow)
    await db.commit()
    await db.refresh(workflow)
    return WorkflowResponse.model_validate(workflow)


@router.get("", response_model=list[WorkflowResponse])
async def list_workflows(
    org_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """List workflows."""
    result = await db.execute(
        select(Workflow).where(Workflow.org_id == org_id).order_by(Workflow.created_at.desc())
    )
    return [WorkflowResponse.model_validate(w) for w in result.scalars().all()]


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    org_id: str,
    workflow_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """Get workflow details."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.org_id == org_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return WorkflowResponse.model_validate(workflow)


@router.put("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    org_id: str,
    workflow_id: str,
    req: WorkflowUpdateRequest,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Update a workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.org_id == org_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    update_data = req.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field == "status" and value:
            setattr(workflow, field, WorkflowStatus(value))
        else:
            setattr(workflow, field, value)

    await db.commit()
    await db.refresh(workflow)
    return WorkflowResponse.model_validate(workflow)


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(
    org_id: str,
    workflow_id: str,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Delete a workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.org_id == org_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    await db.delete(workflow)
    await db.commit()


@router.post("/{workflow_id}/run", response_model=WorkflowRunResponse)
async def run_workflow(
    org_id: str,
    workflow_id: str,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Execute a workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.org_id == org_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    run = WorkflowRun(
        workflow_id=workflow_id,
        org_id=org_id,
        status=ExecutionStatus.RUNNING,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    await db.flush()

    # Simple workflow execution — traverse nodes
    try:
        definition = workflow.definition or {}
        nodes = definition.get("nodes", [])
        edges = definition.get("edges", [])
        run_result = {"nodes_executed": [], "output": "Workflow completed"}

        for node in nodes:
            run_result["nodes_executed"].append(node.get("id", "unknown"))

        run.status = ExecutionStatus.COMPLETED
        run.completed_at = datetime.now(timezone.utc)
        run.result = run_result

    except Exception as e:
        run.status = ExecutionStatus.FAILED
        run.completed_at = datetime.now(timezone.utc)
        run.error_message = str(e)[:1000]

    await db.commit()
    await db.refresh(run)
    return WorkflowRunResponse.model_validate(run)


@router.get("/{workflow_id}/runs", response_model=list[WorkflowRunResponse])
async def list_runs(
    org_id: str,
    workflow_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """List workflow runs."""
    result = await db.execute(
        select(WorkflowRun)
        .where(WorkflowRun.workflow_id == workflow_id, WorkflowRun.org_id == org_id)
        .order_by(WorkflowRun.started_at.desc())
    )
    return [WorkflowRunResponse.model_validate(r) for r in result.scalars().all()]
