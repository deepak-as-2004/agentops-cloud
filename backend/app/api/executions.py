"""Agent execution API routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import Agent, Execution, ExecutionStep, Membership, AgentStatus
from app.schemas import (
    ExecuteAgentRequest, ExecutionResponse, ExecutionDetailResponse,
    ExecutionStepResponse,
)
from app.dependencies import get_current_user, get_org_membership, require_developer
from app.engine.executor import execute_agent
from app.models import User
from app.services.rate_limiter import rate_limit

router = APIRouter(tags=["Executions"])


@router.post(
    "/api/orgs/{org_id}/agents/{agent_id}/execute",
    response_model=ExecutionResponse,
)
async def execute_agent_endpoint(
    org_id: str,
    agent_id: str,
    req: ExecuteAgentRequest,
    current_user: User = Depends(get_current_user),
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
    _limiter: None = Depends(rate_limit(max_requests=60, window_seconds=60, scope="org")),
):
    """Execute an agent with a user message."""
    # Get agent and verify ownership
    result = await db.execute(
        select(Agent).where(Agent.id == agent_id, Agent.org_id == org_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    if agent.status not in (AgentStatus.ACTIVE, AgentStatus.DRAFT):
        raise HTTPException(status_code=400, detail=f"Agent is {agent.status.value}, cannot execute")

    # Execute
    execution = await execute_agent(agent, req.message, db, org_id, current_user.id)
    await db.commit()
    await db.refresh(execution)

    if execution.status.value == "failed":
        raise HTTPException(
            status_code=502,
            detail={
                "message": "Agent execution failed",
                "error": execution.error_message,
                "error_category": execution.error_category,
                "execution_id": execution.id,
                "execution_time_ms": execution.execution_time_ms,
            },
        )

    return ExecutionResponse.model_validate(execution)


@router.get("/api/orgs/{org_id}/executions", response_model=list[ExecutionResponse])
async def list_executions(
    org_id: str,
    agent_id: str | None = None,
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """List execution history for the organization."""
    query = select(Execution).where(Execution.org_id == org_id)
    if agent_id:
        query = query.where(Execution.agent_id == agent_id)
    if status_filter:
        query = query.where(Execution.status == status_filter)
    query = query.order_by(Execution.created_at.desc()).limit(min(limit, 100)).offset(offset)

    result = await db.execute(query)
    return [ExecutionResponse.model_validate(e) for e in result.scalars().all()]


@router.get("/api/orgs/{org_id}/executions/{execution_id}")
async def get_execution(
    org_id: str,
    execution_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """Get detailed execution info including steps."""
    result = await db.execute(
        select(Execution)
        .where(Execution.id == execution_id, Execution.org_id == org_id)
    )
    execution = result.scalar_one_or_none()
    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found")

    # Get steps
    steps_result = await db.execute(
        select(ExecutionStep)
        .where(ExecutionStep.execution_id == execution_id)
        .order_by(ExecutionStep.step_index)
    )
    steps = [ExecutionStepResponse.model_validate(s) for s in steps_result.scalars().all()]

    # Get agent name
    agent_result = await db.execute(select(Agent.name).where(Agent.id == execution.agent_id))
    agent_name = agent_result.scalar_one_or_none()

    return {
        **ExecutionResponse.model_validate(execution).model_dump(),
        "steps": [s.model_dump() for s in steps],
        "agent_name": agent_name,
    }
