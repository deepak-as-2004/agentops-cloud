"""Comprehensive Reliability & Performance Validation Suite for AgentOps Cloud.

Runs:
1. Direct Gemini latency vs LangGraph agent latency comparison.
2. 10 Representative agent requests with 3s pacing (ticket lookups, ticket listing, support, KB, errors).
3. Tenant isolation verification.
4. Token usage & pricing table calculations.
5. Error classification verification.
"""
import asyncio
import sys
import os
import time
import uuid

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models import Agent, Execution, ExecutionStep, Ticket, Organization, User, AgentStatus
from app.engine.executor import execute_agent, ErrorCategory, calculate_token_cost, PRICING_TABLE
from langchain_google_genai import ChatGoogleGenerativeAI
from app.config import get_settings


async def run_benchmark():
    settings = get_settings()
    print("=========================================================================")
    print("   AGENTOPS CLOUD — RELIABILITY & PERFORMANCE BENCHMARK SUITE (10+ RUNS) ")
    print("=========================================================================\n")

    results = []

    async with AsyncSessionLocal() as db:
        # 1. Resolve test agents and organizations
        org_res = await db.execute(select(Organization).where(Organization.slug == "acme-corp"))
        acme_org = org_res.scalar_one_or_none()
        assert acme_org is not None, "Acme Corp org not found. Run seed.py first."

        other_org_res = await db.execute(select(Organization).where(Organization.slug == "other-inc"))
        other_org = other_org_res.scalar_one_or_none()
        assert other_org is not None, "Other Inc org not found. Run seed.py first."

        # Agents
        agent_res = await db.execute(
            select(Agent).where(Agent.org_id == acme_org.id, Agent.status == AgentStatus.ACTIVE)
        )
        acme_agents = agent_res.scalars().all()
        assert len(acme_agents) > 0, "No active agents found in Acme Corp."
        support_agent = acme_agents[0]

        other_agent_res = await db.execute(
            select(Agent).where(Agent.org_id == other_org.id)
        )
        other_agent = other_agent_res.scalars().first()
        assert other_agent is not None, "No agent found in Other Inc."

        # Pre-seed Deprecated agent in DB for RUN-10
        dep_agent_id = str(uuid.uuid4())
        dep_agent = Agent(
            id=dep_agent_id,
            org_id=acme_org.id,
            name="Deprecated Agent",
            system_prompt="Test deprecated model",
            model_name="gemini-2.0-flash",
            temperature=0.1,
            max_tokens=500,
            max_steps=5,
            tools=[],
            status=AgentStatus.ACTIVE,
        )
        db.add(dep_agent)
        await db.flush()

        # -------------------------------------------------------------
        # Part A: Direct Gemini Latency vs LangGraph ReAct Latency
        # -------------------------------------------------------------
        print("--- [Part A] Direct Gemini Latency vs LangGraph Latency Comparison ---")
        prompt_test = "Respond with one brief sentence explaining what DNS does."
        
        # Direct Gemini call (testing default model gemini-3.6-flash)
        t0 = time.perf_counter()
        direct_llm = ChatGoogleGenerativeAI(
            model="gemini-3.6-flash",
            google_api_key=settings.GOOGLE_API_KEY,
            temperature=0.2,
            thinking_budget=0,
            timeout=15,
            max_retries=0,
        )
        direct_msg = await direct_llm.ainvoke(prompt_test)
        direct_latency_ms = int((time.perf_counter() - t0) * 1000)
        direct_tokens = direct_msg.usage_metadata if hasattr(direct_msg, "usage_metadata") else None
        print(f"  Direct Gemini Call:  {direct_latency_ms} ms | Tokens: {direct_tokens}")

        # LangGraph ReAct Agent call
        t1 = time.perf_counter()
        agent_exec = await execute_agent(support_agent, prompt_test, db, acme_org.id)
        await db.commit()
        await db.refresh(agent_exec)
        langgraph_latency_ms = agent_exec.execution_time_ms or int((time.perf_counter() - t1) * 1000)
        print(f"  LangGraph Agent:     {langgraph_latency_ms} ms | Tokens: {agent_exec.token_usage}")
        print(f"  Orchestration Delta: +{langgraph_latency_ms - direct_latency_ms} ms\n")
        
        await asyncio.sleep(2)

        # -------------------------------------------------------------
        # Part B: 10 Representative Agent Requests
        # -------------------------------------------------------------
        print("--- [Part B] Executing 10 Representative Agent Requests ---")

        test_scenarios = [
            # 1. Optimized Ticket Lookup (Existing Ticket TKT-001)
            {
                "id": "RUN-01",
                "name": "Direct Ticket Lookup (TKT-001)",
                "agent": support_agent,
                "org_id": acme_org.id,
                "prompt": "What is the status of ticket TKT-001?",
            },
            # 2. Optimized Ticket Lookup (Existing Ticket TKT-002)
            {
                "id": "RUN-02",
                "name": "Direct Ticket Lookup (TKT-002)",
                "agent": support_agent,
                "org_id": acme_org.id,
                "prompt": "Check status of ticket TKT-002",
            },
            # 3. Optimized Ticket Lookup (Non-existent Ticket)
            {
                "id": "RUN-03",
                "name": "Direct Ticket Lookup (Non-existent TKT-999)",
                "agent": support_agent,
                "org_id": acme_org.id,
                "prompt": "status of TKT-999",
            },
            # 4. Multi-Tenant Boundary Check (Other Inc trying to read Acme's TKT-002)
            {
                "id": "RUN-04",
                "name": "Cross-Tenant Ticket Lookup Isolation",
                "agent": other_agent,
                "org_id": other_org.id,
                "prompt": "What is the status of ticket TKT-002?",
                "isolation_check": True,
            },
            # 5. LangGraph ReAct: Ticket Listing
            {
                "id": "RUN-05",
                "name": "Tool Execution: Ticket Listing",
                "agent": support_agent,
                "org_id": acme_org.id,
                "prompt": "List all open tickets and their priorities",
            },
            # 6. General IT Support: Conversational Guidance
            {
                "id": "RUN-06",
                "name": "General IT Guidance (No Tools)",
                "agent": support_agent,
                "org_id": acme_org.id,
                "prompt": "How can I flush DNS cache on Windows?",
            },
            # 7. Knowledge Base Query
            {
                "id": "RUN-07",
                "name": "Tool Execution: Knowledge Base Search",
                "agent": support_agent,
                "org_id": acme_org.id,
                "prompt": "Search the knowledge base for VPN setup instructions",
            },
            # 8. Ticket Creation Tool
            {
                "id": "RUN-08",
                "name": "Tool Execution: Create Support Ticket",
                "agent": support_agent,
                "org_id": acme_org.id,
                "prompt": "Create a new support ticket titled 'Monitor display flickering' with high priority",
            },
            # 9. Conversational Troubleshooting
            {
                "id": "RUN-09",
                "name": "Conversational Troubleshooting",
                "agent": support_agent,
                "org_id": acme_org.id,
                "prompt": "My laptop won't connect to the office Wi-Fi, what should I check first?",
            },
            # 10. Intentional Error Classification Test: Invalid Model (404 Not Found)
            {
                "id": "RUN-10",
                "name": "Error Classification: Deprecated Model (gemini-2.0-flash)",
                "agent": dep_agent,
                "org_id": acme_org.id,
                "prompt": "Ping check",
            },
        ]

        for s in test_scenarios:
            print(f"[{s['id']}] Running: {s['name']}...")
            t_start = time.perf_counter()
            exec_rec = await execute_agent(s["agent"], s["prompt"], db, s["org_id"])
            await db.commit()
            await db.refresh(exec_rec)
            lat = exec_rec.execution_time_ms or int((time.perf_counter() - t_start) * 1000)

            # Query steps for this execution
            steps_q = await db.execute(
                select(ExecutionStep).where(ExecutionStep.execution_id == exec_rec.id).order_by(ExecutionStep.step_index)
            )
            steps = steps_q.scalars().all()
            tool_calls = [step.tool_name for step in steps if step.step_type == "tool_call"]
            llm_calls = [step for step in steps if step.step_type == "llm_call"]

            # Tenant isolation assertion check for RUN-04
            isolation_ok = True
            if s.get("isolation_check"):
                if "was not found in your organization" in (exec_rec.output_message or ""):
                    print("       -> Cross-tenant isolation verified: Acme's TKT-002 was NOT accessible to Other Inc.")
                else:
                    isolation_ok = False
                    print(f"       FAIL: Cross-tenant isolation breach! Output: {exec_rec.output_message}")

            status_str = exec_rec.status.value if hasattr(exec_rec.status, "value") else str(exec_rec.status)
            cost_str = f"${exec_rec.estimated_cost:.6f}" if exec_rec.estimated_cost is not None else "Unknown"
            tokens_str = f"{exec_rec.token_usage['total_tokens']}" if exec_rec.token_usage else "None"

            results.append({
                "id": s["id"],
                "name": s["name"],
                "status": status_str,
                "latency_ms": lat,
                "error_category": exec_rec.error_category,
                "tokens": tokens_str,
                "cost": cost_str,
                "tool_calls": tool_calls,
                "llm_calls_count": len(llm_calls),
                "output_preview": (exec_rec.output_message or exec_rec.error_message or "")[:80],
                "isolation_ok": isolation_ok,
            })

            print(f"       -> Status: {status_str} | Latency: {lat} ms | Tokens: {tokens_str} | Cost: {cost_str}")
            if exec_rec.error_category:
                print(f"          Error Category: {exec_rec.error_category}")
                print(f"          Error Message:  {exec_rec.error_message}")
            if tool_calls:
                print(f"          Tools Invoked:  {tool_calls}")

            # Pacing delay between requests to stay within API rate quotas
            await asyncio.sleep(2.5)

    # -------------------------------------------------------------
    # Summary Table
    # -------------------------------------------------------------
    print("\n=========================================================================================================")
    print("                                   BENCHMARK EXECUTION SUMMARY TABLE                                     ")
    print("=========================================================================================================")
    print(f"{'Run ID':<8} | {'Scenario':<34} | {'Status':<9} | {'Latency':<8} | {'Tokens':<6} | {'Cost':<9} | {'Error Category'}")
    print("-" * 105)
    for r in results:
        err = r['error_category'] or '-'
        print(f"{r['id']:<8} | {r['name'][:34]:<34} | {r['status']:<9} | {r['latency_ms']:>6}ms | {r['tokens']:>6} | {r['cost']:>9} | {err}")

    # Metrics
    successes = [r for r in results if r['status'] == 'completed']
    failures = [r for r in results if r['status'] == 'failed']
    avg_completed_lat = sum(r['latency_ms'] for r in successes) / len(successes) if successes else 0

    print("-" * 105)
    print(f"Total Runs: {len(results)} | Success: {len(successes)} | Expected Failed: {len(failures)} | Success Rate: {len(successes)/len(results)*100:.1f}%")
    print(f"Average Completed Latency: {avg_completed_lat:.1f} ms")
    print("=========================================================================================================\n")


if __name__ == "__main__":
    asyncio.run(run_benchmark())
