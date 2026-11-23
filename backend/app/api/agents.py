"""Agent management API routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Agent, AgentVersion, AgentStatus, Membership, OrgRole
from app.schemas import (
    AgentCreateRequest, AgentUpdateRequest, AgentResponse, AgentVersionResponse,
)
from app.dependencies import get_org_membership, require_developer

router = APIRouter(prefix="/api/orgs/{org_id}/agents", tags=["Agents"])


@router.post("", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(
    org_id: str,
    req: AgentCreateRequest,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Create a new agent in the organization."""
    agent = Agent(
        org_id=org_id,
        name=req.name,
        description=req.description,
        system_prompt=req.system_prompt,
        model_name=req.model_name,
        temperature=req.temperature,
        max_tokens=req.max_tokens,
        max_steps=req.max_steps,
        tools=req.tools,
        status=AgentStatus.DRAFT,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return AgentResponse.model_validate(agent)


@router.get("", response_model=list[AgentResponse])
async def list_agents(
    org_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """List all agents in the organization."""
    result = await db.execute(
        select(Agent)
        .where(Agent.org_id == org_id, Agent.status != AgentStatus.ARCHIVED)
        .order_by(Agent.created_at.desc())
    )
    return [AgentResponse.model_validate(a) for a in result.scalars().all()]


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(
    org_id: str,
    agent_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """Get agent details."""
    result = await db.execute(
        select(Agent).where(Agent.id == agent_id, Agent.org_id == org_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return AgentResponse.model_validate(agent)


@router.put("/{agent_id}", response_model=AgentResponse)
async def update_agent(
    org_id: str,
    agent_id: str,
    req: AgentUpdateRequest,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Update agent configuration."""
    result = await db.execute(
        select(Agent).where(Agent.id == agent_id, Agent.org_id == org_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    update_data = req.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field == "status" and value:
            setattr(agent, field, AgentStatus(value))
        else:
            setattr(agent, field, value)

    await db.commit()
    await db.refresh(agent)
    return AgentResponse.model_validate(agent)


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(
    org_id: str,
    agent_id: str,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Archive (soft delete) an agent."""
    result = await db.execute(
        select(Agent).where(Agent.id == agent_id, Agent.org_id == org_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent.status = AgentStatus.ARCHIVED
    await db.commit()


# ── Versions ──

@router.post("/{agent_id}/versions", response_model=AgentVersionResponse, status_code=status.HTTP_201_CREATED)
async def create_version(
    org_id: str,
    agent_id: str,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Create a new version snapshot of the agent's current config."""
    result = await db.execute(
        select(Agent).where(Agent.id == agent_id, Agent.org_id == org_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Get next version number
    max_version = await db.execute(
        select(func.coalesce(func.max(AgentVersion.version_number), 0))
        .where(AgentVersion.agent_id == agent_id)
    )
    next_version = max_version.scalar() + 1

    version = AgentVersion(
        agent_id=agent_id,
        version_number=next_version,
        config_snapshot={
            "name": agent.name,
            "system_prompt": agent.system_prompt,
            "model_name": agent.model_name,
            "temperature": agent.temperature,
            "max_tokens": agent.max_tokens,
            "max_steps": agent.max_steps,
            "tools": agent.tools,
        },
        created_by=membership.user_id,
    )
    db.add(version)
    await db.commit()
    await db.refresh(version)
    return AgentVersionResponse.model_validate(version)


@router.get("/{agent_id}/versions", response_model=list[AgentVersionResponse])
async def list_versions(
    org_id: str,
    agent_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """List all versions of an agent."""
    # Verify agent belongs to org
    agent_check = await db.execute(
        select(Agent.id).where(Agent.id == agent_id, Agent.org_id == org_id)
    )
    if not agent_check.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Agent not found")

    result = await db.execute(
        select(AgentVersion)
        .where(AgentVersion.agent_id == agent_id)
        .order_by(AgentVersion.version_number.desc())
    )
    return [AgentVersionResponse.model_validate(v) for v in result.scalars().all()]


@router.post("/{agent_id}/deploy")
async def deploy_agent(
    org_id: str,
    agent_id: str,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Deploy (activate) an agent."""
    result = await db.execute(
        select(Agent).where(Agent.id == agent_id, Agent.org_id == org_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent.status = AgentStatus.ACTIVE
    await db.commit()
    return {"message": "Agent deployed", "status": "active"}


@router.post("/{agent_id}/pause")
async def pause_agent(
    org_id: str,
    agent_id: str,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Pause a deployed agent."""
    result = await db.execute(
        select(Agent).where(Agent.id == agent_id, Agent.org_id == org_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent.status = AgentStatus.PAUSED
    await db.commit()
    return {"message": "Agent paused", "status": "paused"}
