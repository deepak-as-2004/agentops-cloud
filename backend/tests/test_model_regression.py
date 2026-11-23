"""Regression tests for Gemini model configuration, tool calling, timeouts, fallbacks, and multi-tenant authorization."""

import asyncio
import os
import sys
import time
import uuid
import pytest
from unittest.mock import patch, AsyncMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import select
from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models import Agent, AgentStatus, Execution, ExecutionStatus, Organization, Ticket
from app.engine.executor import (
    execute_agent,
    calculate_token_cost,
    extract_direct_ticket_query,
    PRICING_TABLE,
    FALLBACK_MODELS,
    classify_error,
    ErrorCategory,
)

settings = get_settings()


@pytest.mark.asyncio
async def test_pricing_table_and_token_cost():
    """Verify that pricing table includes gemini-3.6-flash with exact rates and returns correct costs."""
    assert "gemini-3.6-flash" in PRICING_TABLE, "gemini-3.6-flash must be present in PRICING_TABLE"
    assert PRICING_TABLE["gemini-3.6-flash"]["input"] == 0.75 / 1_000_000
    assert PRICING_TABLE["gemini-3.6-flash"]["output"] == 3.75 / 1_000_000

    # gemini-3.8-flash must NOT be in FALLBACK_MODELS
    assert "gemini-3.8-flash" not in FALLBACK_MODELS, "gemini-3.8-flash must not be in FALLBACK_MODELS"

    # Test calculation
    # 1000 in, 500 out -> (1000 * 0.00000075) + (500 * 0.00000375) = 0.00075 + 0.001875 = 0.002625
    cost = calculate_token_cost("gemini-3.6-flash", 1000, 500)
    assert cost == 0.002625

    # Test unknown/missing tokens returns None rather than $0.0000
    assert calculate_token_cost("gemini-3.6-flash", None, None) is None
    assert calculate_token_cost("gemini-3.6-flash", 0, 0) is None
    assert calculate_token_cost("unknown-model-xyz", 100, 100) is None


@pytest.mark.asyncio
async def test_direct_ticket_lookup_optimization_and_authorization():
    """Verify direct ticket lookup pattern extraction and strict cross-tenant isolation."""
    # Pattern matching
    assert extract_direct_ticket_query("What is the status of ticket TKT-001?") == "TKT-001"
    assert extract_direct_ticket_query("status of TKT-102") == "TKT-102"
    assert extract_direct_ticket_query("check ticket TKT-003") == "TKT-003"
    assert extract_direct_ticket_query("TKT-001") == "TKT-001"
    assert extract_direct_ticket_query("How do I fix my screen?") is None

    async with AsyncSessionLocal() as db:
        # Load Acme Corp and Other Inc
        acme_res = await db.execute(select(Organization).where(Organization.slug == "acme-corp"))
        acme_org = acme_res.scalar_one_or_none()
        other_res = await db.execute(select(Organization).where(Organization.slug == "other-inc"))
        other_org = other_res.scalar_one_or_none()
        assert acme_org and other_org

        # Create temporary agent in Acme
        test_agent = Agent(
            id=str(uuid.uuid4()),
            org_id=acme_org.id,
            name="Auth Test Support Agent",
            system_prompt="IT Agent",
            model_name="gemini-3.6-flash",
            tools=["get_ticket_status"],
            status=AgentStatus.ACTIVE,
        )
        db.add(test_agent)
        await db.flush()

        # 1. Acme agent looking up Acme's TKT-001 -> Success
        exec_acme = await execute_agent(test_agent, "What is the status of ticket TKT-001?", db, acme_org.id)
        assert exec_acme.status == ExecutionStatus.COMPLETED
        assert "VPN not connecting" in exec_acme.output_message
        assert exec_acme.token_usage is None  # Direct lookup skips LLM

        # 2. Other Inc trying to look up Acme's TKT-001 -> Denied / Not Found in Other Inc
        other_agent = Agent(
            id=str(uuid.uuid4()),
            org_id=other_org.id,
            name="Other Inc Agent",
            system_prompt="Other Agent",
            model_name="gemini-3.6-flash",
            tools=["get_ticket_status"],
            status=AgentStatus.ACTIVE,
        )
        db.add(other_agent)
        await db.flush()

        exec_other = await execute_agent(other_agent, "What is the status of ticket TKT-001?", db, other_org.id)
        assert exec_other.status == ExecutionStatus.COMPLETED
        # Must NOT leak Acme's VPN ticket
        assert "VPN not connecting" not in exec_other.output_message
        # Should inform that ticket was not found in their organization or show other org's ticket if any
        assert "Other Corp internal ticket" in exec_other.output_message or "was not found in your organization" in exec_other.output_message


@pytest.mark.asyncio
async def test_unavailable_model_handling():
    """Verify that an unavailable/deprecated model fails immediately and classifies error as MODEL_UNAVAILABLE."""
    async with AsyncSessionLocal() as db:
        acme_res = await db.execute(select(Organization).where(Organization.slug == "acme-corp"))
        acme_org = acme_res.scalar_one_or_none()

        dep_agent = Agent(
            id=str(uuid.uuid4()),
            org_id=acme_org.id,
            name="Deprecated Model Agent",
            system_prompt="You are a deprecated test agent.",
            model_name="gemini-2.5-flash",  # Returns 404 NOT_FOUND
            temperature=0.2,
            max_tokens=256,
            tools=[],
            status=AgentStatus.ACTIVE,
        )
        db.add(dep_agent)
        await db.flush()

        exec_res = await execute_agent(dep_agent, "Hello, can you hear me?", db, acme_org.id)
        assert exec_res.status == ExecutionStatus.FAILED
        assert exec_res.error_category in (ErrorCategory.MODEL_UNAVAILABLE.value, ErrorCategory.MODEL_NOT_FOUND.value)
        assert "404" in exec_res.error_message or "not found" in exec_res.error_message.lower()


@pytest.mark.asyncio
async def test_timeout_and_fallback_mechanism():
    """Verify timeout classification and automatic failover mechanism."""
    # 1. Error classification for Timeout
    timeout_err = asyncio.TimeoutError()
    cat, msg = classify_error(timeout_err)
    assert cat == ErrorCategory.EXECUTION_TIMEOUT

    # 2. Test failover when primary model has a transient 504 / timeout
    async with AsyncSessionLocal() as db:
        acme_res = await db.execute(select(Organization).where(Organization.slug == "acme-corp"))
        acme_org = acme_res.scalar_one_or_none()

        failover_agent = Agent(
            id=str(uuid.uuid4()),
            org_id=acme_org.id,
            name="Failover Test Agent",
            system_prompt="Test agent for failover.",
            model_name="simulated-failing-model",
            temperature=0.2,
            max_tokens=256,
            tools=[],
            status=AgentStatus.ACTIVE,
        )
        db.add(failover_agent)
        await db.flush()

        # Mock create_react_agent so the first attempt raises a 504 DEADLINE_EXCEEDED, and second succeeds
        call_count = 0

        from langchain_core.messages import AIMessage

        class MockGraph:
            async def ainvoke(self, *args, **kwargs):
                nonlocal call_count
                call_count += 1
                if call_count == 1:
                    raise Exception("504 DEADLINE_EXCEEDED: Deadline of 15s reached")
                return {
                    "messages": [
                        AIMessage(content="Fallback model answered successfully.")
                    ]
                }

        with patch("app.engine.executor.create_react_agent", return_value=MockGraph()):
            exec_failover = await execute_agent(
                failover_agent, "Test failover query", db, acme_org.id
            )
            assert exec_failover.status == ExecutionStatus.COMPLETED
            assert "Fallback model answered successfully" in exec_failover.output_message
            # Verify fallback model was one of the approved FALLBACK_MODELS (and NOT gemini-3.8-flash)
            assert any(m in exec_failover.model_name for m in FALLBACK_MODELS)
            assert "gemini-3.8-flash" not in exec_failover.model_name
            assert "failover" in exec_failover.model_name


@pytest.mark.asyncio
async def test_live_primary_model_tool_calling():
    """Verify live LangGraph tool calling with gemini-3.6-flash using list_tickets and get_ticket_status."""
    async with AsyncSessionLocal() as db:
        acme_res = await db.execute(select(Organization).where(Organization.slug == "acme-corp"))
        acme_org = acme_res.scalar_one_or_none()

        primary_agent = Agent(
            id=str(uuid.uuid4()),
            org_id=acme_org.id,
            name="Primary Gemini 3.6 Flash Agent",
            system_prompt="""You are an enterprise IT agent. Use list_tickets to see open tickets or get_ticket_status to check details. Never guess.""",
            model_name="gemini-3.6-flash",
            temperature=0.2,
            max_tokens=1024,
            max_steps=8,
            tools=["list_tickets", "get_ticket_status"],
            status=AgentStatus.ACTIVE,
        )
        db.add(primary_agent)
        await db.flush()

        # Test LangGraph agent listing tickets
        prompt = "Please list all the open tickets in this organization."
        exec_list = await execute_agent(primary_agent, prompt, db, acme_org.id)

        assert exec_list.status == ExecutionStatus.COMPLETED, f"Agent execution failed: {exec_list.error_message}"
        assert exec_list.output_message is not None and len(exec_list.output_message) > 10
        assert "gemini-3.6-flash" in exec_list.model_name

        # Check token usage & cost
        if exec_list.token_usage:
            assert exec_list.token_usage["total_tokens"] > 0
            assert exec_list.estimated_cost is not None
            assert exec_list.estimated_cost > 0.0
            print(f"gemini-3.6-flash Token Usage: {exec_list.token_usage} | Cost: ${exec_list.estimated_cost:.6f}")


if __name__ == "__main__":
    asyncio.run(test_pricing_table_and_token_cost())
    print("test_pricing_table_and_token_cost PASSED")
    asyncio.run(test_direct_ticket_lookup_optimization_and_authorization())
    print("test_direct_ticket_lookup_optimization_and_authorization PASSED")
    asyncio.run(test_unavailable_model_handling())
    print("test_unavailable_model_handling PASSED")
    asyncio.run(test_timeout_and_fallback_mechanism())
    print("test_timeout_and_fallback_mechanism PASSED")
    asyncio.run(test_live_primary_model_tool_calling())
    print("test_live_primary_model_tool_calling PASSED")
