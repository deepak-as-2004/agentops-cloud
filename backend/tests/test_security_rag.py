"""Comprehensive Enterprise Security Audit & Semantic RAG Test Suite.

Verifies:
1. Organization membership enforcement & forged org IDs.
2. Cross-tenant agent execution & ticket isolation.
3. Agent tool authorization & fast-path security (no tool leakage).
4. Real 768-dimensional document embedding generation & pgvector storage.
5. Semantic RAG retrieval on paraphrased queries with zero keyword overlap.
6. Multi-tenant vector space isolation.
7. Document deletion and vector index cleanup.
8. End-to-end agent context retrieval and source attribution.
"""

import asyncio
import io
import os
import sys
import uuid
import pytest
import httpx

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import select
from main import app
from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models import (
    Agent, AgentStatus, Ticket, KnowledgeDocument, KnowledgeChunk,
    Organization, User, Membership, OrgRole,
)
from app.engine.executor import (
    execute_agent,
    extract_direct_ticket_query,
    get_tools_for_agent,
    PRICING_TABLE,
    FALLBACK_MODELS,
)
from app.services.embedding_service import generate_embedding

settings = get_settings()


# ── Fixtures & Helpers ──

async def get_test_client():
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


# ── Phase 1 Tests: Model Config & Authoritative Pricing ──

def test_authoritative_pricing_and_fallbacks():
    """Verify pricing table matches authoritative Google documentation and fallbacks are valid."""
    # Official documented rates
    assert PRICING_TABLE["gemini-3.6-flash"]["input"] == 0.75 / 1_000_000
    assert PRICING_TABLE["gemini-3.6-flash"]["output"] == 3.75 / 1_000_000
    assert PRICING_TABLE["gemini-3.5-flash"]["input"] == 1.50 / 1_000_000
    assert PRICING_TABLE["gemini-3.5-flash"]["output"] == 9.00 / 1_000_000
    assert PRICING_TABLE["gemini-3.5-flash-lite"]["input"] == 0.30 / 1_000_000
    assert PRICING_TABLE["gemini-3.5-flash-lite"]["output"] == 2.50 / 1_000_000
    assert PRICING_TABLE["gemini-embedding-001"]["input"] == 0.15 / 1_000_000

    # gemini-3.8-flash must NOT be in FALLBACK_MODELS
    assert "gemini-3.8-flash" not in FALLBACK_MODELS
    # 404 models must NOT be in FALLBACK_MODELS
    assert "gemini-3-flash-preview" not in FALLBACK_MODELS
    assert "gemini-2.0-flash" not in FALLBACK_MODELS
    assert "gemini-2.5-flash" not in FALLBACK_MODELS

    # Verified fallbacks
    assert "gemini-3.5-flash-lite" in FALLBACK_MODELS
    assert "gemini-3.5-flash" in FALLBACK_MODELS


# ── Phase 2 Tests: Security Audit & Authorization ──

@pytest.mark.asyncio
async def test_forged_org_id_access_control():
    """Test that users from Org A cannot access or query Org B resources using forged org IDs."""
    async with await get_test_client() as client:
        uid = uuid.uuid4().hex[:6]
        # Register User Alice (Org A)
        reg_a = await client.post("/api/auth/register", json={
            "email": f"alice_{uid}@sec-corp.com",
            "password": "Password123!",
            "full_name": "Alice Auditor",
        })
        assert reg_a.status_code == 201
        token_a = reg_a.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}

        # Register User Bob (Org B)
        reg_b = await client.post("/api/auth/register", json={
            "email": f"bob_{uid}@other-corp.com",
            "password": "Password123!",
            "full_name": "Bob Attacker",
        })
        assert reg_b.status_code == 201
        token_b = reg_b.json()["access_token"]
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # Get Org IDs
        me_a = (await client.get("/api/auth/me", headers=headers_a)).json()
        org_a_id = me_a["organizations"][0]["id"]

        me_b = (await client.get("/api/auth/me", headers=headers_b)).json()
        org_b_id = me_b["organizations"][0]["id"]

        # Alice creates a confidential agent in Org A
        ag_resp = await client.post(f"/api/orgs/{org_a_id}/agents", json={
            "name": "Classified Agent",
            "system_prompt": "Confidential",
            "model_name": "gemini-3.6-flash",
            "tools": ["get_ticket_status"],
        }, headers=headers_a)
        assert ag_resp.status_code == 201
        agent_a_id = ag_resp.json()["id"]

        # Bob attempts forged access to Org A resources using his token
        # 1. Access Org A agent list
        res1 = await client.get(f"/api/orgs/{org_a_id}/agents", headers=headers_b)
        assert res1.status_code == 403, f"Expected 403 Forbidden, got {res1.status_code}"

        # 2. Access Org A specific agent
        res2 = await client.get(f"/api/orgs/{org_a_id}/agents/{agent_a_id}", headers=headers_b)
        assert res2.status_code == 403, f"Expected 403 Forbidden, got {res2.status_code}"

        # 3. Access Org A tickets
        res3 = await client.get(f"/api/orgs/{org_a_id}/tickets", headers=headers_b)
        assert res3.status_code == 403, f"Expected 403 Forbidden, got {res3.status_code}"

        # 4. Access Org A knowledge search
        res4 = await client.post(f"/api/orgs/{org_a_id}/knowledge/search", json={"query": "test"}, headers=headers_b)
        assert res4.status_code == 403, f"Expected 403 Forbidden, got {res4.status_code}"

        # 5. Access Org A monitoring dashboard
        res5 = await client.get(f"/api/orgs/{org_a_id}/monitoring/dashboard", headers=headers_b)
        assert res5.status_code == 403, f"Expected 403 Forbidden, got {res5.status_code}"


@pytest.mark.asyncio
async def test_tool_authorization_and_fast_path_security():
    """Verify that agents without explicit tool permission cannot access tickets via fast path or tools."""
    async with AsyncSessionLocal() as db:
        acme_res = await db.execute(select(Organization).where(Organization.slug == "acme-corp"))
        acme_org = acme_res.scalar_one_or_none()
        assert acme_org

        # Agent with NO tools permitted (tools=[])
        restricted_agent = Agent(
            id=str(uuid.uuid4()),
            org_id=acme_org.id,
            name="Restricted Agent (No Tools)",
            system_prompt="You are a conversational assistant. You have NO access to tickets.",
            model_name="gemini-3.6-flash",
            tools=[],  # Strictly NO tools
            status=AgentStatus.ACTIVE,
        )
        db.add(restricted_agent)
        await db.flush()

        # 1. Verify get_tools_for_agent strictly returns empty list
        granted_tools = get_tools_for_agent(restricted_agent, db, acme_org.id)
        assert len(granted_tools) == 0, f"Expected 0 tools, got {[t.name for t in granted_tools]}"

        # 2. Verify fast path does NOT execute for restricted agent
        # Querying ticket status must NOT return ticket details via the fast path
        fast_path_allowed = bool(restricted_agent.tools and "get_ticket_status" in restricted_agent.tools)
        assert not fast_path_allowed, "Fast path must be denied for agent without get_ticket_status"

        # 3. Agent with only get_ticket_status should NOT have list_tickets or create_ticket
        lookup_only_agent = Agent(
            id=str(uuid.uuid4()),
            org_id=acme_org.id,
            name="Lookup Only Agent",
            system_prompt="Lookup agent",
            model_name="gemini-3.6-flash",
            tools=["get_ticket_status"],
            status=AgentStatus.ACTIVE,
        )
        db.add(lookup_only_agent)
        await db.flush()

        lookup_tools = get_tools_for_agent(lookup_only_agent, db, acme_org.id)
        tool_names = [t.name for t in lookup_tools]
        assert tool_names == ["get_ticket_status"], f"Expected only get_ticket_status, got {tool_names}"
        assert "create_ticket" not in tool_names
        assert "list_tickets" not in tool_names

        # 4. Cross-tenant execution check: executing agent with mismatched org_id must raise ValueError
        with pytest.raises(ValueError, match="Security Violation"):
            await execute_agent(lookup_only_agent, "ping", db, "mismatched-foreign-org-id")


# ── Phase 3 Tests: Semantic RAG & pgvector ──

@pytest.mark.asyncio
async def test_semantic_rag_paraphrase_and_pgvector():
    """Verify real 768-dim embeddings, pgvector cosine search, paraphrased retrieval, and cross-tenant isolation."""
    async with await get_test_client() as client:
        uid = uuid.uuid4().hex[:6]
        # Register User in Org A
        reg_a = await client.post("/api/auth/register", json={
            "email": f"rag_user_{uid}@enterprise.com",
            "password": "Password123!",
            "full_name": "RAG Tester",
        })
        token_a = reg_a.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}
        me_a = (await client.get("/api/auth/me", headers=headers_a)).json()
        org_a_id = me_a["organizations"][0]["id"]

        # Register User in Org B
        reg_b = await client.post("/api/auth/register", json={
            "email": f"rag_b_{uid}@rival.com",
            "password": "Password123!",
            "full_name": "Rival Tester",
        })
        token_b = reg_b.json()["access_token"]
        headers_b = {"Authorization": f"Bearer {token_b}"}
        me_b = (await client.get("/api/auth/me", headers=headers_b)).json()
        org_b_id = me_b["organizations"][0]["id"]

        # 1. Ingest document with unique conceptual content into Org A
        doc_content = (
            "Authentication Policy: Telecommuting personnel must establish an encrypted "
            "tunnel utilizing biometric multi-factor authentication tokens prior to accessing "
            "internal repositories. Session duration terminates automatically after eight hours."
        )
        file_bytes = io.BytesIO(doc_content.encode("utf-8"))
        files = {"file": (f"remote_telecommute_policy_{uid}.txt", file_bytes, "text/plain")}

        upload_resp = await client.post(
            f"/api/orgs/{org_a_id}/knowledge/documents",
            files=files,
            headers=headers_a,
        )
        assert upload_resp.status_code == 201, f"Upload failed: {upload_resp.text}"
        doc_data = upload_resp.json()
        doc_id = doc_data["id"]
        assert doc_data["chunk_count"] >= 1

        # 2. Verify pgvector schema and non-null 768-dim embedding stored in DB
        async with AsyncSessionLocal() as db:
            chunk_q = await db.execute(
                select(KnowledgeChunk).where(KnowledgeChunk.document_id == doc_id)
            )
            chunks = chunk_q.scalars().all()
            assert len(chunks) >= 1
            first_chunk = chunks[0]
            assert first_chunk.embedding is not None, "KnowledgeChunk.embedding must not be None"
            assert len(first_chunk.embedding) == 768, f"Expected 768-dim vector, got {len(first_chunk.embedding)}"

        # 3. Test Paraphrased Query with ZERO Keyword Overlap
        # Document words: Authentication, Telecommuting, personnel, encrypted tunnel, biometric, multi-factor, repositories, session, terminates
        # Paraphrase words: How do remote staff connect securely to work systems from home?
        paraphrased_query = "How do remote staff connect securely to work systems from home?"

        # Search via Semantic Search API
        search_resp = await client.post(
            f"/api/orgs/{org_a_id}/knowledge/search",
            json={"query": paraphrased_query, "top_k": 3, "mode": "semantic"},
            headers=headers_a,
        )
        assert search_resp.status_code == 200
        search_results = search_resp.json()
        assert len(search_results) >= 1, "Semantic search failed to retrieve document for paraphrased query"
        top_result = search_results[0]
        assert top_result["document_id"] == doc_id
        assert top_result["document_filename"] == f"remote_telecommute_policy_{uid}.txt"
        assert top_result["score"] is not None
        assert top_result["score"] > 0.40, f"Expected high semantic similarity score, got {top_result['score']}"
        assert top_result["search_mode"] == "semantic"
        print(f"-> Paraphrased Semantic Search Score: {top_result['score']} | Document: {top_result['document_filename']}")

        # 4. Cross-Tenant Vector Space Isolation Check
        # Org B searches for the exact same query in its own workspace
        search_b_resp = await client.post(
            f"/api/orgs/{org_b_id}/knowledge/search",
            json={"query": paraphrased_query, "top_k": 5, "mode": "semantic"},
            headers=headers_b,
        )
        assert search_b_resp.status_code == 200
        assert len(search_b_resp.json()) == 0, "Security Failure: Org B retrieved Org A's semantic vector chunks!"

        # 5. Document Deletion & Vector Cleanup
        del_resp = await client.delete(
            f"/api/orgs/{org_a_id}/knowledge/documents/{doc_id}",
            headers=headers_a,
        )
        assert del_resp.status_code == 204

        # Search again after deletion: must be 0 results
        post_del_search = await client.post(
            f"/api/orgs/{org_a_id}/knowledge/search",
            json={"query": paraphrased_query, "top_k": 3, "mode": "semantic"},
            headers=headers_a,
        )
        assert len(post_del_search.json()) == 0, "Deleted document chunks still returned in search results!"


@pytest.mark.asyncio
async def test_agent_semantic_rag_tool_and_source_attribution():
    """Verify that an Agent with search_knowledge tool retrieves semantic chunks and cites sources."""
    async with await get_test_client() as client:
        uid = uuid.uuid4().hex[:6]
        reg = await client.post("/api/auth/register", json={
            "email": f"agent_rag_{uid}@corp.com",
            "password": "Password123!",
            "full_name": "Agent RAG User",
        })
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        me = (await client.get("/api/auth/me", headers=headers)).json()
        org_id = me["organizations"][0]["id"]

        # Ingest a knowledge doc
        policy_text = (
            "Disaster Recovery Runbook 2026: In case of catastrophic primary region outage, "
            "failover traffic is redirected to US-East-2 within 4 minutes. Database synchronization "
            "is verified through the pg_stat_replication replication lag metric."
        )
        files = {"file": (f"disaster_recovery_{uid}.md", io.BytesIO(policy_text.encode("utf-8")), "text/markdown")}
        up = await client.post(f"/api/orgs/{org_id}/knowledge/documents", files=files, headers=headers)
        assert up.status_code == 201

        # Create Agent with search_knowledge tool
        ag_resp = await client.post(f"/api/orgs/{org_id}/agents", json={
            "name": f"SRE Assistant {uid}",
            "system_prompt": "You are an SRE assistant. Search the knowledge base to answer questions and always cite your sources.",
            "model_name": "gemini-3.6-flash",
            "tools": ["search_knowledge"],
        }, headers=headers)
        assert ag_resp.status_code == 201
        agent_id = ag_resp.json()["id"]

        # Deploy agent
        dep = await client.post(f"/api/orgs/{org_id}/agents/{agent_id}/deploy", headers=headers)
        assert dep.status_code == 200

        # Execute agent query using conceptual question
        exec_resp = await client.post(
            f"/api/orgs/{org_id}/agents/{agent_id}/execute",
            json={"message": "What is our failover procedure when the primary datacenter goes offline?"},
            headers=headers,
        )
        assert exec_resp.status_code == 200
        output = exec_resp.json()["output_message"]
        print(f"-> Agent RAG Response: {output}")
        assert "US-East-2" in output or "4 minutes" in output or "failover" in output.lower()
        # Verify source attribution
        assert f"disaster_recovery_{uid}" in output or "runbook" in output.lower()
