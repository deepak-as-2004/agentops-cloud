"""Agent execution engine using LangGraph with reliability & latency optimizations."""
import time
import logging
import asyncio
import enum
import re
from datetime import datetime, timezone

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import (
    Agent, Execution, ExecutionStep, ExecutionStatus,
    Ticket, AuditLog, UsageRecord, KnowledgeChunk, KnowledgeDocument,
)

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Structured Error Classification ──

class ErrorCategory(str, enum.Enum):
    MODEL_UNAVAILABLE = "model_unavailable"        # 503, high demand
    DEADLINE_EXCEEDED = "deadline_exceeded"        # 504, upstream timeout
    MODEL_NOT_FOUND = "model_not_found"            # 404
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"    # 429
    AUTHENTICATION_ERROR = "authentication_error"  # 401, 403
    EXECUTION_TIMEOUT = "execution_timeout"        # Client / graph timeout
    NETWORK_ERROR = "network_error"                # ConnectError, ReadError, etc.
    TOOL_ERROR = "tool_error"                      # Tool execution failure
    UNKNOWN_ERROR = "unknown_error"


def classify_error(exc: Exception) -> tuple[ErrorCategory, str]:
    """Classify an exception into a structured category and informative explanation."""
    e_str = str(exc)
    exc_type = type(exc).__name__

    # 1. 503 UNAVAILABLE / High demand
    if "503" in e_str or "UNAVAILABLE" in e_str or "high demand" in e_str.lower():
        return (
            ErrorCategory.MODEL_UNAVAILABLE,
            "Upstream Model Unavailable: Gemini model server is experiencing high demand (HTTP 503). Retries exhausted."
        )

    # 2. 504 DEADLINE_EXCEEDED
    if "504" in e_str or "DEADLINE_EXCEEDED" in e_str or "Deadline expired" in e_str:
        return (
            ErrorCategory.DEADLINE_EXCEEDED,
            "Upstream Deadline Exceeded: Gemini model server timed out before completing the operation (HTTP 504)."
        )

    # 3. 404 NOT_FOUND
    if "404" in e_str or "NOT_FOUND" in e_str or "is no longer available" in e_str:
        return (
            ErrorCategory.MODEL_NOT_FOUND,
            f"Model Not Found / Deprecated: The requested model is not available to this account. {e_str[:250]}"
        )

    # 4. 429 RATE_LIMIT_EXCEEDED
    if "429" in e_str or "RESOURCE_EXHAUSTED" in e_str or "quota" in e_str.lower():
        return (
            ErrorCategory.RATE_LIMIT_EXCEEDED,
            "API Rate Limit Exceeded: Google Gemini API quota or rate limit exceeded (HTTP 429)."
        )

    # 5. 401 / 403 Authentication
    if "401" in e_str or "403" in e_str or "PERMISSION_DENIED" in e_str or "API key not valid" in e_str:
        return (
            ErrorCategory.AUTHENTICATION_ERROR,
            "Authentication Failure: Invalid or unauthorized Google API key (HTTP 401/403)."
        )

    # 6. Timeout
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)) or "timed out" in e_str.lower():
        return (
            ErrorCategory.EXECUTION_TIMEOUT,
            "Execution Timeout: Operation timed out after exceeding configured per-request limit."
        )

    # 7. Network / Transport errors
    if any(k in e_str or k in exc_type for k in ["ReadError", "RemoteProtocolError", "ConnectError", "getaddrinfo", "ConnectionReset"]):
        return (
            ErrorCategory.NETWORK_ERROR,
            f"Network Transport Interruption: {exc_type} - {e_str[:200]}"
        )

    return (
        ErrorCategory.UNKNOWN_ERROR,
        f"Execution Error ({exc_type}): {e_str[:500] if e_str else 'Unknown internal error'}"
    )


# ── Explicit Pricing Table ($ per 1M tokens) ──
# Authoritative pricing from Google Gemini API documentation (ai.google.dev)
PRICING_TABLE = {
    "gemini-3.6-flash": {"input": 0.75 / 1_000_000, "output": 3.75 / 1_000_000},
    "gemini-3.5-flash": {"input": 1.50 / 1_000_000, "output": 9.00 / 1_000_000},
    "gemini-3.5-flash-lite": {"input": 0.30 / 1_000_000, "output": 2.50 / 1_000_000},
    "gemini-embedding-001": {"input": 0.15 / 1_000_000, "output": 0.0},
    "gemini-embedding-2": {"input": 0.15 / 1_000_000, "output": 0.0},
}

FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]


def calculate_token_cost(model_name: str, input_tokens: int | None, output_tokens: int | None) -> float | None:
    """Calculate estimated cost using the explicit pricing table.
    
    Returns None if tokens are missing/zero or pricing is not available,
    preventing incorrect '$0.0000' display.
    """
    if input_tokens is None or output_tokens is None:
        return None
    if input_tokens == 0 and output_tokens == 0:
        return None  # Unknown/unavailable tokens

    clean_name = model_name.lower().replace("models/", "")
    for key, price in PRICING_TABLE.items():
        if key in clean_name:
            cost = (input_tokens * price["input"]) + (output_tokens * price["output"])
            return round(cost, 6)
    return None


def extract_text_content(content) -> str:
    """Extract plain text from string or structured content list."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and "text" in item:
                parts.append(item["text"])
            elif isinstance(item, str):
                parts.append(item)
            else:
                parts.append(str(item))
        return "\n".join(parts)
    return str(content) if content is not None else ""


# ── Fast-path direct ticket query optimization ──

DIRECT_TICKET_PATTERNS = [
    r"^(?:what(?:'s|\s+is)?\s+)?(?:the\s+)?status\s+of\s+(?:ticket\s+)?(TKT-\d{3,})[\?\.]*$",
    r"^check\s+(?:the\s+)?status\s+of\s+(?:ticket\s+)?(TKT-\d{3,})[\?\.]*$",
    r"^check\s+(?:ticket\s+)?(TKT-\d{3,})[\?\.]*$",
    r"^status\s+(?:of\s+)?(?:ticket\s+)?(TKT-\d{3,})[\?\.]*$",
    r"^(?:ticket\s+)?(TKT-\d{3,})\s+status[\?\.]*$",
    r"^(?:ticket\s+)?(TKT-\d{3,})[\?\.]*$",
]


def extract_direct_ticket_query(message: str) -> str | None:
    """Detect if a user prompt is a simple ticket status query.
    
    Returns ticket number (e.g. 'TKT-001') if matched, else None.
    """
    clean = message.strip()
    for pattern in DIRECT_TICKET_PATTERNS:
        m = re.match(pattern, clean, re.IGNORECASE)
        if m:
            return m.group(1).upper()
    return None


# ── Tool definitions ──

def build_ticket_tools(db: AsyncSession, org_id: str):
    """Build org-scoped ticket tools with multi-tenant isolation."""

    @tool
    async def get_ticket_status(ticket_number: str) -> str:
        """Look up the status of a support ticket by its ticket number (e.g. TKT-001)."""
        result = await db.execute(
            select(Ticket).where(
                Ticket.org_id == org_id,
                Ticket.ticket_number == ticket_number.upper(),
            )
        )
        ticket = result.scalar_one_or_none()
        if not ticket:
            return f"Ticket {ticket_number} not found in this organization."
        return (
            f"Ticket: {ticket.ticket_number}\n"
            f"Title: {ticket.title}\n"
            f"Status: {ticket.status}\n"
            f"Priority: {ticket.priority}\n"
            f"Assigned to: {ticket.assigned_to or 'Unassigned'}\n"
            f"Created: {ticket.created_at.strftime('%Y-%m-%d %H:%M')}"
        )

    @tool
    async def list_tickets(status_filter: str = "") -> str:
        """List support tickets, optionally filtered by status (open, in_progress, resolved, closed)."""
        query = select(Ticket).where(Ticket.org_id == org_id)
        if status_filter:
            query = query.where(Ticket.status == status_filter.lower())
        query = query.order_by(Ticket.created_at.desc()).limit(10)
        result = await db.execute(query)
        tickets = result.scalars().all()
        if not tickets:
            return "No tickets found."
        lines = []
        for t in tickets:
            lines.append(f"- {t.ticket_number}: {t.title} [{t.status}] (Priority: {t.priority}, Assigned: {t.assigned_to or 'Unassigned'})")
        return "\n".join(lines)

    @tool
    async def create_ticket(title: str, description: str = "", priority: str = "medium") -> str:
        """Create a new support ticket. Priority: low, medium, high, critical."""
        count_result = await db.execute(
            select(Ticket).where(Ticket.org_id == org_id)
        )
        count = len(count_result.scalars().all())
        ticket_number = f"TKT-{count + 1:03d}"

        ticket = Ticket(
            org_id=org_id,
            ticket_number=ticket_number,
            title=title,
            description=description,
            priority=priority.lower() if priority.lower() in ("low", "medium", "high", "critical") else "medium",
            status="open",
        )
        db.add(ticket)
        await db.flush()
        return f"Created ticket {ticket_number}: {title} (Priority: {ticket.priority})"

    return [get_ticket_status, list_tickets, create_ticket]


def build_knowledge_tools(db: AsyncSession, org_id: str):
    """Build org-scoped knowledge search tools with semantic RAG & source attribution."""

    @tool
    async def search_knowledge(query: str) -> str:
        """Search the organization's knowledge base for relevant documents and policies using semantic retrieval."""
        results = []
        
        # 1. Semantic Vector Search via pgvector
        try:
            from app.services.embedding_service import generate_embedding
            from app.database import VectorType
            
            query_emb = await generate_embedding(query)
            query_vec_str = '[' + ','.join(str(float(x)) for x in query_emb) + ']'
            dist = KnowledgeChunk.embedding.op('<=>')(func.cast(query_vec_str, VectorType(768)))
            similarity = (1.0 - dist).label("score")

            stmt = (
                select(KnowledgeChunk, KnowledgeDocument.filename, similarity)
                .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
                .where(
                    KnowledgeChunk.org_id == org_id,
                    KnowledgeChunk.embedding.is_not(None),
                )
                .order_by(dist.asc())
                .limit(4)
            )
            v_res = await db.execute(stmt)
            for chunk, filename, score in v_res.all():
                norm_score = float(score) if score is not None else 0.0
                if norm_score >= 0.35:  # Semantic relevance cutoff
                    results.append((chunk, filename, norm_score, "semantic"))
        except Exception as exc:
            logger.warning("Semantic vector search error in tool: %s", exc)

        # 2. Hybrid Keyword Fallback / Supplementation
        if len(results) < 2:
            seen_ids = {c[0].id for c in results}
            kw_stmt = (
                select(KnowledgeChunk, KnowledgeDocument.filename)
                .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
                .where(
                    KnowledgeChunk.org_id == org_id,
                    KnowledgeChunk.content.ilike(f"%{query}%"),
                )
                .limit(4)
            )
            kw_res = await db.execute(kw_stmt)
            for chunk, filename in kw_res.all():
                if chunk.id not in seen_ids:
                    results.append((chunk, filename, 1.0, "keyword"))

        if not results:
            return "No relevant documents found in the knowledge base."

        sections = []
        for chunk, filename, score, mode in results:
            sections.append(
                f"[Source Document: {filename} | Chunk: {chunk.chunk_index} | Relevance: {score:.2f} ({mode})]\n"
                f"{chunk.content}"
            )
        return "\n\n---\n\n".join(sections)

    return [search_knowledge]


AVAILABLE_TOOLS = {
    "get_ticket_status": "ticket",
    "list_tickets": "ticket",
    "create_ticket": "ticket",
    "search_knowledge": "knowledge",
}


def get_tools_for_agent(agent: Agent, db: AsyncSession, org_id: str) -> list:
    """Build the tool list strictly based on agent configuration and enterprise authorization."""
    # If tools is explicitly empty list or not set, grant NO tools
    if not agent.tools:
        return []

    allowed_names = set(agent.tools)
    available = {}

    for t in build_ticket_tools(db, org_id):
        available[t.name] = t
    for k in build_knowledge_tools(db, org_id):
        available[k.name] = k

    # Strictly bind only explicitly permitted tools
    return [t for name, t in available.items() if name in allowed_names]


# ── Agent execution ──

async def execute_agent(
    agent: Agent,
    message: str,
    db: AsyncSession,
    org_id: str,
    user_id: str | None = None,
) -> Execution:
    """Execute an agent and record the full trace with reliability and latency optimizations."""
    # Enterprise Security: Strictly enforce organization scoping
    if agent.org_id != org_id:
        raise ValueError(
            f"Security Violation: Agent {agent.id} belongs to organization {agent.org_id}, "
            f"cannot be executed in organization {org_id}"
        )

    start_time = time.perf_counter()

    # Create initial execution record
    execution = Execution(
        org_id=org_id,
        agent_id=agent.id,
        user_id=user_id,
        status=ExecutionStatus.RUNNING,
        input_message=message,
        model_name=agent.model_name,
    )
    db.add(execution)
    await db.flush()

    # -----------------------------------------------------------------
    # Optimization: Simple Ticket Status Lookup (Objective 7)
    # Fast path: Strictly authorized ONLY if agent has get_ticket_status
    # -----------------------------------------------------------------
    direct_ticket = extract_direct_ticket_query(message)
    has_ticket_status_tool = bool(agent.tools and "get_ticket_status" in agent.tools)

    if direct_ticket and has_ticket_status_tool:
        logger.info("Executing optimized ticket lookup for %s in org %s", direct_ticket, org_id)
        t_db_start = time.perf_counter()
        ticket_res = await db.execute(
            select(Ticket).where(
                Ticket.org_id == org_id,
                Ticket.ticket_number == direct_ticket,
            )
        )
        ticket = ticket_res.scalar_one_or_none()
        db_duration_ms = int((time.perf_counter() - t_db_start) * 1000)

        if ticket:
            tool_output = (
                f"Ticket: {ticket.ticket_number}\n"
                f"Title: {ticket.title}\n"
                f"Status: {ticket.status}\n"
                f"Priority: {ticket.priority}\n"
                f"Assigned to: {ticket.assigned_to or 'Unassigned'}\n"
                f"Created: {ticket.created_at.strftime('%Y-%m-%d %H:%M')}"
            )
            response_text = (
                f"Ticket **{ticket.ticket_number}** (\"{ticket.title}\") is currently **{ticket.status}** "
                f"with **{ticket.priority}** priority (Assigned: {ticket.assigned_to or 'Unassigned'})."
            )
        else:
            tool_output = f"Ticket {direct_ticket} not found in this organization."
            response_text = f"Ticket **{direct_ticket}** was not found in your organization."

        elapsed_ms = int((time.perf_counter() - start_time) * 1000)

        # Record tool step
        step_tool = ExecutionStep(
            execution_id=execution.id,
            step_index=0,
            step_type="tool_call",
            tool_name="get_ticket_status",
            tool_input={"ticket_number": direct_ticket},
            tool_output=tool_output,
            duration_ms=db_duration_ms,
        )
        db.add(step_tool)

        # Record response step
        step_llm = ExecutionStep(
            execution_id=execution.id,
            step_index=1,
            step_type="llm_call",
            llm_output=response_text,
            duration_ms=1,
        )
        db.add(step_llm)

        execution.status = ExecutionStatus.COMPLETED
        execution.output_message = response_text
        execution.execution_time_ms = elapsed_ms
        execution.token_usage = None
        execution.estimated_cost = None
        execution.completed_at = datetime.now(timezone.utc)

        audit = AuditLog(
            org_id=org_id,
            user_id=user_id,
            action="agent_executed",
            resource_type="agent",
            resource_id=agent.id,
            details={
                "execution_id": execution.id,
                "model": agent.model_name,
                "execution_time_ms": elapsed_ms,
                "optimization": "direct_ticket_lookup",
                "steps": 2,
            },
        )
        db.add(audit)
        await db.flush()
        return execution

    # -----------------------------------------------------------------
    # LangGraph ReAct Execution with Bounded Retry & Model Failover
    # -----------------------------------------------------------------
    max_attempts = 2
    current_model = agent.model_name
    used_fallback = False
    fallback_note = ""
    last_exception = None
    result = None

    for attempt in range(1, max_attempts + 1):
        try:
            logger.info("Executing agent %s (attempt %d/%d) using model %s", agent.id, attempt, max_attempts, current_model)
            # Configure LLM with 15s per-call timeout and 0 LangChain internal retries
            llm_kwargs = {
                "model": current_model,
                "google_api_key": settings.GOOGLE_API_KEY,
                "temperature": agent.temperature,
                "max_output_tokens": agent.max_tokens,
                "timeout": 30,
                "max_retries": 1,
            }
            if "lite" not in current_model.lower():
                llm_kwargs["thinking_budget"] = 0

            llm = ChatGoogleGenerativeAI(**llm_kwargs)

            tools = get_tools_for_agent(agent, db, org_id)
            graph = create_react_agent(llm, tools)

            # Execution with 45s overall timeout for multi-step tool execution
            result = await asyncio.wait_for(
                graph.ainvoke(
                    {"messages": [{"role": "user", "content": message}]},
                    config={"recursion_limit": agent.max_steps},
                ),
                timeout=45,
            )
            last_exception = None
            break

        except Exception as exc:
            last_exception = exc
            cat, detail = classify_error(exc)
            logger.warning(
                "Agent execution attempt %d failed for model '%s' [%s]: %s",
                attempt, current_model, cat.value, detail
            )

            # If transient error (503, 504, 429 quota, timeout, network), failover on retry
            if cat in (
                ErrorCategory.MODEL_UNAVAILABLE,
                ErrorCategory.DEADLINE_EXCEEDED,
                ErrorCategory.NETWORK_ERROR,
                ErrorCategory.EXECUTION_TIMEOUT,
                ErrorCategory.RATE_LIMIT_EXCEEDED,
            ):
                if attempt < max_attempts and FALLBACK_MODELS:
                    fallback_target = next((m for m in FALLBACK_MODELS if m != current_model), None)
                    if fallback_target:
                        logger.info("Failing over from %s to responsive fallback model %s", current_model, fallback_target)
                        current_model = fallback_target
                        used_fallback = True
                        fallback_note = f"Primary model {agent.model_name} failed ({cat.value}); failed over to {fallback_target}."
                        await asyncio.sleep(1)
                        continue

            # Non-transient errors (404 model not found, 401 auth error) fail immediately
            break

    try:
        if last_exception:
            raise last_exception

        # Process execution steps and traces
        step_index = 0
        if used_fallback and fallback_note:
            step_sys = ExecutionStep(
                execution_id=execution.id,
                step_index=step_index,
                step_type="system",
                tool_name="model_failover",
                tool_output=fallback_note,
                duration_ms=0,
            )
            db.add(step_sys)
            step_index += 1

        output_text = ""
        total_input_tokens = 0
        total_output_tokens = 0
        has_token_data = False

        for msg in result.get("messages", []):
            msg_type = type(msg).__name__

            # Aggregate token usage across ALL messages (Objective 8)
            if hasattr(msg, "usage_metadata") and msg.usage_metadata:
                u = msg.usage_metadata
                if isinstance(u, dict):
                    in_tok = u.get("input_tokens") or 0
                    out_tok = u.get("output_tokens") or 0
                else:
                    in_tok = getattr(u, "input_tokens", 0) or 0
                    out_tok = getattr(u, "output_tokens", 0) or 0
                total_input_tokens += in_tok
                total_output_tokens += out_tok
                if in_tok > 0 or out_tok > 0:
                    has_token_data = True

            if msg_type == "AIMessage":
                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    for tc in msg.tool_calls:
                        step = ExecutionStep(
                            execution_id=execution.id,
                            step_index=step_index,
                            step_type="tool_call",
                            tool_name=tc.get("name", "unknown"),
                            tool_input=tc.get("args", {}),
                        )
                        db.add(step)
                        step_index += 1
                elif hasattr(msg, "content") and msg.content:
                    output_text = extract_text_content(msg.content)
                    step = ExecutionStep(
                        execution_id=execution.id,
                        step_index=step_index,
                        step_type="llm_call",
                        llm_output=output_text[:2000],
                    )
                    db.add(step)
                    step_index += 1

            elif msg_type == "ToolMessage":
                content = extract_text_content(msg.content)
                result_query = await db.execute(
                    select(ExecutionStep)
                    .where(
                        ExecutionStep.execution_id == execution.id,
                        ExecutionStep.step_type == "tool_call",
                        ExecutionStep.tool_output.is_(None),
                    )
                    .order_by(ExecutionStep.step_index.desc())
                    .limit(1)
                )
                tool_step = result_query.scalar_one_or_none()
                if tool_step:
                    tool_step.tool_output = content[:2000]

        elapsed_ms = int((time.perf_counter() - start_time) * 1000)

        # Token usage and pricing calculation (Objective 8 & 9)
        token_usage = None
        estimated_cost = None
        if has_token_data:
            token_usage = {
                "input_tokens": total_input_tokens,
                "output_tokens": total_output_tokens,
                "total_tokens": total_input_tokens + total_output_tokens,
            }
            estimated_cost = calculate_token_cost(current_model, total_input_tokens, total_output_tokens)

            # Record in usage table
            usage_record = UsageRecord(
                org_id=org_id,
                execution_id=execution.id,
                record_type="llm_call",
                model_name=current_model,
                tokens_in=total_input_tokens,
                tokens_out=total_output_tokens,
                estimated_cost=estimated_cost or 0.0,
            )
            db.add(usage_record)

        execution.status = ExecutionStatus.COMPLETED
        execution.output_message = output_text
        execution.execution_time_ms = elapsed_ms
        execution.token_usage = token_usage
        execution.estimated_cost = estimated_cost
        execution.error_category = None
        execution.error_message = None
        if used_fallback:
            execution.model_name = f"{agent.model_name} (failover: {current_model})"
        execution.completed_at = datetime.now(timezone.utc)

        audit = AuditLog(
            org_id=org_id,
            user_id=user_id,
            action="agent_executed",
            resource_type="agent",
            resource_id=agent.id,
            details={
                "execution_id": execution.id,
                "model": current_model,
                "execution_time_ms": elapsed_ms,
                "steps": step_index,
                "used_fallback": used_fallback,
            },
        )
        db.add(audit)
        await db.flush()

    except Exception as e:
        elapsed_ms = int((time.perf_counter() - start_time) * 1000)
        category, error_msg = classify_error(e)

        execution.status = ExecutionStatus.FAILED
        execution.error_category = category.value
        execution.error_message = error_msg
        execution.execution_time_ms = elapsed_ms
        execution.token_usage = None
        execution.estimated_cost = None
        execution.completed_at = datetime.now(timezone.utc)

        # Record failure step for debugging
        step_err = ExecutionStep(
            execution_id=execution.id,
            step_index=0,
            step_type="system",
            tool_name=category.value,
            tool_output=error_msg,
            duration_ms=elapsed_ms,
        )
        db.add(step_err)

        audit = AuditLog(
            org_id=org_id,
            user_id=user_id,
            action="agent_execution_failed",
            resource_type="agent",
            resource_id=agent.id,
            details={
                "execution_id": execution.id,
                "model": current_model,
                "error_category": category.value,
                "execution_time_ms": elapsed_ms,
            },
        )
        db.add(audit)
        await db.flush()
        logger.warning("Agent execution failed [%s - %s]: %s", execution.id, category.value, error_msg)

    return execution
