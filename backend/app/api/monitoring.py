"""Monitoring and dashboard API routes."""
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import (
    Agent, Execution, ExecutionStatus, AgentStatus,
    UsageRecord, AuditLog, Membership, Ticket,
)
from app.schemas import DashboardMetrics, ExecutionResponse, TicketResponse, TicketCreateRequest
from app.dependencies import get_org_membership, require_developer

router = APIRouter(prefix="/api/orgs/{org_id}", tags=["Monitoring"])


@router.get("/monitoring/dashboard", response_model=DashboardMetrics)
async def get_dashboard(
    org_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """Get dashboard metrics for the organization."""
    # Agent count
    agent_count_q = await db.execute(
        select(func.count(Agent.id)).where(
            Agent.org_id == org_id,
            Agent.status != AgentStatus.ARCHIVED,
        )
    )
    agent_count = agent_count_q.scalar() or 0

    # Active deployments
    active_q = await db.execute(
        select(func.count(Agent.id)).where(
            Agent.org_id == org_id,
            Agent.status == AgentStatus.ACTIVE,
        )
    )
    active_deployments = active_q.scalar() or 0

    # Total executions
    total_q = await db.execute(
        select(func.count(Execution.id)).where(Execution.org_id == org_id)
    )
    total_executions = total_q.scalar() or 0

    # Success rate
    success_q = await db.execute(
        select(func.count(Execution.id)).where(
            Execution.org_id == org_id,
            Execution.status == ExecutionStatus.COMPLETED,
        )
    )
    success_count = success_q.scalar() or 0
    success_rate = (success_count / total_executions * 100) if total_executions > 0 else 0

    # Average latency
    avg_latency_q = await db.execute(
        select(func.avg(Execution.execution_time_ms)).where(
            Execution.org_id == org_id,
            Execution.execution_time_ms.isnot(None),
        )
    )
    avg_latency = avg_latency_q.scalar() or 0

    # Estimated cost (returns None if unavailable / no token usage recorded)
    cost_q = await db.execute(
        select(func.sum(UsageRecord.estimated_cost))
        .where(UsageRecord.org_id == org_id)
    )
    cost_sum = cost_q.scalar()
    if cost_sum is None:
        exec_cost_q = await db.execute(
            select(func.sum(Execution.estimated_cost))
            .where(Execution.org_id == org_id, Execution.estimated_cost.isnot(None))
        )
        cost_sum = exec_cost_q.scalar()
    estimated_cost = round(float(cost_sum), 6) if cost_sum is not None else None

    # Recent executions
    recent_q = await db.execute(
        select(Execution)
        .where(Execution.org_id == org_id)
        .order_by(Execution.created_at.desc())
        .limit(10)
    )
    recent = [ExecutionResponse.model_validate(e) for e in recent_q.scalars().all()]

    # Executions by day (last 7 days)
    from datetime import datetime, timedelta, timezone
    days = []
    for i in range(6, -1, -1):
        day = datetime.now(timezone.utc).date() - timedelta(days=i)
        count_q = await db.execute(
            select(func.count(Execution.id)).where(
                Execution.org_id == org_id,
                func.date(Execution.created_at) == day,
            )
        )
        days.append({"date": day.isoformat(), "count": count_q.scalar() or 0})

    return DashboardMetrics(
        agent_count=agent_count,
        active_deployments=active_deployments,
        total_executions=total_executions,
        success_rate=round(success_rate, 1),
        avg_latency_ms=round(float(avg_latency), 1),
        estimated_total_cost=estimated_cost,
        recent_executions=recent,
        executions_by_day=days,
    )


# ── Tickets ──

@router.post("/tickets", response_model=TicketResponse, status_code=201)
async def create_ticket(
    org_id: str,
    req: TicketCreateRequest,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Create a support ticket."""
    from app.models import Ticket
    count_q = await db.execute(
        select(func.count(Ticket.id)).where(Ticket.org_id == org_id)
    )
    count = count_q.scalar() or 0
    ticket_number = f"TKT-{count + 1:03d}"

    ticket = Ticket(
        org_id=org_id,
        ticket_number=ticket_number,
        title=req.title,
        description=req.description,
        priority=req.priority,
        assigned_to=req.assigned_to,
        status="open",
        created_by=membership.user_id,
    )
    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)
    return TicketResponse.model_validate(ticket)


@router.get("/tickets", response_model=list[TicketResponse])
async def list_tickets(
    org_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """List tickets."""
    result = await db.execute(
        select(Ticket).where(Ticket.org_id == org_id).order_by(Ticket.created_at.desc())
    )
    return [TicketResponse.model_validate(t) for t in result.scalars().all()]


# ── Audit Log ──

@router.get("/audit-logs")
async def list_audit_logs(
    org_id: str,
    limit: int = 50,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """List audit logs."""
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.org_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(min(limit, 200))
    )
    logs = result.scalars().all()
    return [
        {
            "id": log.id,
            "action": log.action,
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "details": log.details,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in logs
    ]
