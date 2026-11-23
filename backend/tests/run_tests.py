import asyncio
import sys
import os
import uuid
from httpx import AsyncClient, ASGITransport

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app


async def run_all_tests():
    print("=================================================================")
    print("      AGENTOPS CLOUD ENTERPRISE TEST SUITE & VERIFICATION       ")
    print("=================================================================\n")
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # -------------------------------------------------------------
        # Test 1: Root & Health Check
        # -------------------------------------------------------------
        print("[1/9] Testing Root and Health endpoints...")
        r = await client.get("/")
        assert r.status_code == 200, f"Root failed: {r.status_code}"
        assert r.json()["project"] == "AgentOps Cloud"
        assert r.json()["status"] == "running"

        h = await client.get("/health")
        assert h.status_code == 200, f"Health failed: {h.status_code}"
        assert h.json()["status"] == "healthy"
        print("   -> PASS: Root and Health endpoints verified (HTTP 200)")

        # -------------------------------------------------------------
        # Test 2: User Registration & Personal Org Provisioning
        # -------------------------------------------------------------
        print("[2/9] Testing User Registration & Organization creation...")
        uid = uuid.uuid4().hex[:6]
        email_a = f"alice_{uid}@acme.com"
        reg_a = await client.post("/api/auth/register", json={
            "email": email_a,
            "password": "Password123!",
            "full_name": f"Alice Tester {uid}",
        })
        assert reg_a.status_code == 201, f"Reg A failed: {reg_a.text}"
        data_a = reg_a.json()
        token_a = data_a["access_token"]
        assert token_a is not None and len(token_a) > 20
        print(f"   -> PASS: User {email_a} registered successfully with JWT")

        # -------------------------------------------------------------
        # Test 3: Duplicate Registration prevention (409 Conflict)
        # -------------------------------------------------------------
        print("[3/9] Testing Duplicate Email rejection (409 Conflict)...")
        reg_dup = await client.post("/api/auth/register", json={
            "email": email_a,
            "password": "AnotherPassword!",
            "full_name": "Imposter",
        })
        assert reg_dup.status_code == 409, f"Expected 409, got {reg_dup.status_code}"
        print("   -> PASS: Duplicate email rejected cleanly with 409 Conflict")

        # -------------------------------------------------------------
        # Test 4: Authentication & Login
        # -------------------------------------------------------------
        print("[4/9] Testing Login & Profile retrieval...")
        login_resp = await client.post("/api/auth/login", json={
            "email": email_a,
            "password": "Password123!",
        })
        assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
        
        me_resp = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_a}"})
        assert me_resp.status_code == 200
        org_a = me_resp.json()["organizations"][0]
        org_a_id = org_a["id"]
        assert org_a["role"] in ("owner", "admin")
        print(f"   -> PASS: Login verified, user belongs to workspace '{org_a['name']}' ({org_a_id})")

        # -------------------------------------------------------------
        # Test 5: Multi-Tenant Data Isolation
        # -------------------------------------------------------------
        print("[5/9] Testing Multi-Tenant Agent Data Isolation...")
        email_b = f"bob_{uid}@othercorp.com"
        reg_b = await client.post("/api/auth/register", json={
            "email": email_b,
            "password": "Password123!",
            "full_name": f"Bob Other {uid}",
        })
        assert reg_b.status_code == 201
        token_b = reg_b.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # Resolve Bob's org
        me_b = await client.get("/api/auth/me", headers=headers_b)
        org_b_id = me_b.json()["organizations"][0]["id"]

        # Alice creates an Agent in Org A
        agent_a = await client.post(f"/api/orgs/{org_a_id}/agents", json={
            "name": f"Confidential IT Agent {uid}",
            "description": "Internal agent for Org A only",
            "system_prompt": "Help IT users",
            "model_name": "gemini-3.6-flash",
            "temperature": 0.2,
        }, headers=headers_a)
        assert agent_a.status_code == 201
        agent_id = agent_a.json()["id"]

        # Bob tries to access Org A's agent list
        cross_resp = await client.get(f"/api/orgs/{org_a_id}/agents", headers=headers_b)
        assert cross_resp.status_code == 403, f"Expected 403 Forbidden, got {cross_resp.status_code}"
        print("   -> PASS: Tenant isolation verified (cross-tenant access rejected with 403 Forbidden)")

        # -------------------------------------------------------------
        # Test 6: Agent Management CRUD, Versioning, Deployment & DB Persistence
        # -------------------------------------------------------------
        print("[6/9] Testing Agent Lifecycle, Versioning, Deployment & Persistence...")
        # Get agent and verify properties
        get_ag = await client.get(f"/api/orgs/{org_a_id}/agents/{agent_id}", headers=headers_a)
        assert get_ag.status_code == 200
        assert get_ag.json()["name"] == f"Confidential IT Agent {uid}"
        assert get_ag.json()["status"] == "draft"

        # Update
        up_ag = await client.put(f"/api/orgs/{org_a_id}/agents/{agent_id}", json={
            "name": f"Updated IT Agent {uid}",
            "temperature": 0.7,
        }, headers=headers_a)
        assert up_ag.status_code == 200
        assert up_ag.json()["temperature"] == 0.7

        # Create Version snapshot
        v_resp = await client.post(f"/api/orgs/{org_a_id}/agents/{agent_id}/versions", headers=headers_a)
        assert v_resp.status_code == 201
        version_data = v_resp.json()
        assert version_data["version_number"] == 1
        version_id = version_data["id"]

        # Deploy Agent
        dep_resp = await client.post(f"/api/orgs/{org_a_id}/agents/{agent_id}/deploy", headers=headers_a)
        assert dep_resp.status_code == 200
        assert dep_resp.json()["status"] == "active"

        # Verify real database persistence by refetching
        verify_ag = await client.get(f"/api/orgs/{org_a_id}/agents/{agent_id}", headers=headers_a)
        assert verify_ag.status_code == 200
        assert verify_ag.json()["status"] == "active"
        assert verify_ag.json()["name"] == f"Updated IT Agent {uid}"
        print("   -> PASS: Agent created, updated, versioned, deployed and verified in database")

        # -------------------------------------------------------------
        # Test 7: Enterprise Support Tickets & DB Persistence
        # -------------------------------------------------------------
        print("[7/9] Testing Enterprise Tickets creation, retrieval & persistence...")
        tkt = await client.post(f"/api/orgs/{org_a_id}/tickets", json={
            "title": f"VPN Gateway Connectivity Failure {uid}",
            "priority": "critical",
            "description": "Gateway unreachable from US-East data center",
        }, headers=headers_a)
        assert tkt.status_code == 201
        ticket_data = tkt.json()
        ticket_num = ticket_data["ticket_number"]
        ticket_id = ticket_data["id"]
        assert ticket_num.startswith("TKT-")

        # Query ticket list from database
        tkt_list = await client.get(f"/api/orgs/{org_a_id}/tickets", headers=headers_a)
        assert tkt_list.status_code == 200
        tickets = tkt_list.json()
        matching_tickets = [t for t in tickets if t["id"] == ticket_id]
        assert len(matching_tickets) == 1, "Persisted ticket not found in database ticket list"
        assert matching_tickets[0]["status"] == "open"
        assert matching_tickets[0]["priority"] == "critical"
        print(f"   -> PASS: Ticket {ticket_num} created and verified in persistent database")

        # -------------------------------------------------------------
        # Test 8: Enterprise Workflows & Execution
        # -------------------------------------------------------------
        print("[8/9] Testing Enterprise Workflows execution & execution history...")
        wf = await client.post(f"/api/orgs/{org_a_id}/workflows", json={
            "name": f"Incident Auto-Escalation {uid}",
            "description": "Escalate critical tickets to tier-3 on-call",
            "definition": {
                "nodes": [
                    {"id": "node-trigger", "type": "trigger", "label": "On Critical Ticket"},
                    {"id": "node-classify", "type": "agent", "label": "Triage Agent"},
                    {"id": "node-notify", "type": "output", "label": "Notify PagerDuty"}
                ],
                "edges": [
                    {"source": "node-trigger", "target": "node-classify"},
                    {"source": "node-classify", "target": "node-notify"}
                ]
            }
        }, headers=headers_a)
        assert wf.status_code == 201
        wf_id = wf.json()["id"]

        # Execute Workflow Run
        wf_run = await client.post(f"/api/orgs/{org_a_id}/workflows/{wf_id}/run", headers=headers_a)
        assert wf_run.status_code == 200
        run_data = wf_run.json()
        run_id = run_data["id"]
        assert run_data["status"] == "completed"
        assert "nodes_executed" in run_data["result"]
        assert len(run_data["result"]["nodes_executed"]) == 3

        # Verify Workflow Run history persistence
        runs_list = await client.get(f"/api/orgs/{org_a_id}/workflows/{wf_id}/runs", headers=headers_a)
        assert runs_list.status_code == 200
        persisted_runs = runs_list.json()
        assert any(r["id"] == run_id and r["status"] == "completed" for r in persisted_runs)
        print(f"   -> PASS: Workflow {wf_id} executed and run history persisted")

        # -------------------------------------------------------------
        # Test 9: Knowledge Base End-to-End Lifecycle & Multi-Tenant Isolation
        # (Resolves false-positive: uploads real doc, indexes, searches unique token,
        # verifies org ownership, verifies cross-tenant isolation, deletes doc, and verifies removal)
        # -------------------------------------------------------------
        print("[9/9] Testing Knowledge Base Full Lifecycle & Multi-Tenant Isolation...")
        unique_token = f"TOKEN-INFRA-RESILIENCE-{uid.upper()}"
        doc_filename = f"runbook_resilience_{uid}.md"
        doc_content = (
            f"# Mission-Critical Infrastructure Runbook\n\n"
            f"This internal document details disaster recovery procedures.\n"
            f"Unique Access Phrase: {unique_token}\n\n"
            f"Cluster Failover Protocol:\n"
            f"1. Divert traffic to standby region.\n"
            f"2. Validate health checks on secondary database replica.\n"
            f"3. Elevate secondary cluster to primary.\n"
        )

        # Step 1: Upload a known document
        print("   [9.1] Uploading known document with unique content...")
        files = {
            "file": (doc_filename, doc_content.encode("utf-8"), "text/markdown"),
        }
        upload_resp = await client.post(
            f"/api/orgs/{org_a_id}/knowledge/documents",
            files=files,
            headers=headers_a,
        )
        assert upload_resp.status_code == 201, f"Document upload failed: {upload_resp.text}"
        doc_data = upload_resp.json()
        doc_id = doc_data["id"]

        # Step 2: Verify indexing
        print("   [9.2] Verifying document indexing and chunking...")
        assert doc_data["filename"] == doc_filename
        assert doc_data["status"] == "indexed"
        assert doc_data["chunk_count"] >= 1
        assert doc_data["file_size"] == len(doc_content.encode("utf-8"))
        print(f"         Indexed document '{doc_filename}' (ID: {doc_id}, chunks: {doc_data['chunk_count']})")

        # Step 3: Search for unique phrase contained in that document
        print(f"   [9.3] Searching for unique phrase '{unique_token}'...")
        search_resp = await client.post(
            f"/api/orgs/{org_a_id}/knowledge/search",
            json={"query": unique_token, "top_k": 5},
            headers=headers_a,
        )
        assert search_resp.status_code == 200, f"Search failed: {search_resp.text}"
        results = search_resp.json()

        # Step 4: Verify at least one relevant result is returned
        print("   [9.4] Verifying search results relevance...")
        assert len(results) >= 1, f"Expected at least 1 result for unique phrase '{unique_token}', got 0"
        matching_chunk = next((r for r in results if unique_token in r["chunk_content"]), None)
        assert matching_chunk is not None, f"Returned chunks did not contain phrase '{unique_token}'"
        print(f"         Found {len(results)} relevant chunk(s) matching '{unique_token}'")

        # Step 5: Verify the result belongs to the correct organization
        print("   [9.5] Verifying result belongs to Org A...")
        assert matching_chunk["org_id"] == org_a_id, f"Expected org_id {org_a_id}, got {matching_chunk.get('org_id')}"
        assert matching_chunk["document_id"] == doc_id
        assert matching_chunk["document_filename"] == doc_filename
        print("         Result verified: belongs to Org A and matches source document")

        # Step 6: Verify another tenant cannot retrieve or access the document
        print("   [9.6] Verifying cross-tenant isolation (Org B cannot access or retrieve Org A doc)...")
        # Bob searches in his own org for Alice's unique token
        b_search = await client.post(
            f"/api/orgs/{org_b_id}/knowledge/search",
            json={"query": unique_token, "top_k": 5},
            headers=headers_b,
        )
        assert b_search.status_code == 200
        assert len(b_search.json()) == 0, f"Cross-tenant leak! Bob found Alice's document: {b_search.json()}"

        # Bob attempts direct access to Org A knowledge API
        b_list = await client.get(f"/api/orgs/{org_a_id}/knowledge/documents", headers=headers_b)
        assert b_list.status_code == 403, f"Expected 403 for Bob accessing Org A documents, got {b_list.status_code}"

        b_delete = await client.delete(f"/api/orgs/{org_a_id}/knowledge/documents/{doc_id}", headers=headers_b)
        assert b_delete.status_code == 403, f"Expected 403 for Bob deleting Org A document, got {b_delete.status_code}"
        print("         Tenant isolation verified: Bob search returned 0 results and direct API calls returned 403 Forbidden")

        # Step 7: Verify document deletion removes it from search results
        print("   [9.7] Verifying document deletion removes it from search results...")
        del_resp = await client.delete(f"/api/orgs/{org_a_id}/knowledge/documents/{doc_id}", headers=headers_a)
        assert del_resp.status_code == 204, f"Delete failed: {del_resp.status_code}"

        # Re-search for the unique phrase in Org A
        post_del_search = await client.post(
            f"/api/orgs/{org_a_id}/knowledge/search",
            json={"query": unique_token, "top_k": 5},
            headers=headers_a,
        )
        assert post_del_search.status_code == 200
        assert len(post_del_search.json()) == 0, (
            f"Expected 0 results after document deletion, but found {len(post_del_search.json())}"
        )

        # Confirm document is no longer in Org A document list
        doc_list_resp = await client.get(f"/api/orgs/{org_a_id}/knowledge/documents", headers=headers_a)
        assert doc_list_resp.status_code == 200
        assert not any(d["id"] == doc_id for d in doc_list_resp.json()), "Deleted document still listed"
        print("         Deletion verified: Document removed from index, search returned 0 results")

    print("\n=================================================================")
    print("  ALL 9 TEST SUITES PASSED! REAL ENTERPRISE BACKEND VERIFIED     ")
    print("=================================================================")


if __name__ == "__main__":
    asyncio.run(run_all_tests())
