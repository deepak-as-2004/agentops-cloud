"""Tests for AgentOps Cloud backend."""
import sys
import os
import uuid
import pytest
import pytest_asyncio
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from httpx import AsyncClient, ASGITransport
from main import app


@pytest_asyncio.fixture
async def client():
    """Create test HTTP client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ── Health Tests ──

@pytest.mark.asyncio
async def test_root(client):
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["project"] == "AgentOps Cloud"
    assert data["status"] == "running"


@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


# ── Auth Tests ──

@pytest.mark.asyncio
async def test_register(client):
    uid = uuid.uuid4().hex[:8]
    email = f"test_{uid}@example.com"
    response = await client.post("/api/auth/register", json={
        "email": email,
        "password": "securepassword123",
        "full_name": f"Test User {uid}",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["user"]["email"] == email
    assert "access_token" in data


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    uid = uuid.uuid4().hex[:8]
    email = f"dupe_{uid}@example.com"
    # First register
    resp1 = await client.post("/api/auth/register", json={
        "email": email,
        "password": "securepassword123",
        "full_name": "Dupe User",
    })
    assert resp1.status_code == 201
    # Second register with same email
    response = await client.post("/api/auth/register", json={
        "email": email,
        "password": "securepassword123",
        "full_name": "Dupe User 2",
    })
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_login(client):
    uid = uuid.uuid4().hex[:8]
    email = f"login_{uid}@example.com"
    # Register first
    await client.post("/api/auth/register", json={
        "email": email,
        "password": "securepassword123",
        "full_name": "Login User",
    })
    # Login
    response = await client.post("/api/auth/login", json={
        "email": email,
        "password": "securepassword123",
    })
    assert response.status_code == 200
    assert "access_token" in response.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    uid = uuid.uuid4().hex[:8]
    email = f"wrong_{uid}@example.com"
    await client.post("/api/auth/register", json={
        "email": email,
        "password": "securepassword123",
        "full_name": "Wrong Pass",
    })
    response = await client.post("/api/auth/login", json={
        "email": email,
        "password": "wrongpassword",
    })
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_me_unauthenticated(client):
    response = await client.get("/api/auth/me")
    assert response.status_code == 401


# ── Tenant Isolation Tests ──

@pytest.mark.asyncio
async def test_tenant_isolation(client):
    """Users from one org cannot access another org's data."""
    uid = uuid.uuid4().hex[:8]
    # Register user A
    resp_a = await client.post("/api/auth/register", json={
        "email": f"usera_{uid}@example.com",
        "password": "password123456",
        "full_name": "User A",
    })
    token_a = resp_a.json()["access_token"]

    # Register user B
    resp_b = await client.post("/api/auth/register", json={
        "email": f"userb_{uid}@example.com",
        "password": "password123456",
        "full_name": "User B",
    })
    token_b = resp_b.json()["access_token"]

    # Get user A's orgs
    me_a = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_a}"})
    org_a_id = me_a.json()["organizations"][0]["id"]

    # Get user B's orgs
    me_b = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_b}"})
    org_b_id = me_b.json()["organizations"][0]["id"]

    # User A creates an agent in their org
    agent_resp = await client.post(
        f"/api/orgs/{org_a_id}/agents",
        json={"name": "Agent A", "description": "User A's agent"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert agent_resp.status_code == 201

    # User B tries to access User A's agents — should fail with 403 Forbidden
    cross_resp = await client.get(
        f"/api/orgs/{org_a_id}/agents",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert cross_resp.status_code == 403


# ── Agent CRUD Tests ──

@pytest.mark.asyncio
async def test_agent_crud(client):
    """Test full agent lifecycle."""
    uid = uuid.uuid4().hex[:8]
    # Register and get org
    resp = await client.post("/api/auth/register", json={
        "email": f"agent_crud_{uid}@example.com",
        "password": "password123456",
        "full_name": "Agent CRUD",
    })
    token = resp.json()["access_token"]
    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    org_id = me.json()["organizations"][0]["id"]

    headers = {"Authorization": f"Bearer {token}"}

    # Create
    create_resp = await client.post(f"/api/orgs/{org_id}/agents", json={
        "name": "Test Agent",
        "description": "A test agent",
        "system_prompt": "You are a test assistant.",
        "model_name": "gemini-3.6-flash",
    }, headers=headers)
    assert create_resp.status_code == 201
    agent_id = create_resp.json()["id"]

    # List
    list_resp = await client.get(f"/api/orgs/{org_id}/agents", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1

    # Get
    get_resp = await client.get(f"/api/orgs/{org_id}/agents/{agent_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Test Agent"

    # Update
    update_resp = await client.put(f"/api/orgs/{org_id}/agents/{agent_id}", json={
        "name": "Updated Agent",
    }, headers=headers)
    assert update_resp.status_code == 200
    assert update_resp.json()["name"] == "Updated Agent"

    # Deploy
    deploy_resp = await client.post(f"/api/orgs/{org_id}/agents/{agent_id}/deploy", headers=headers)
    assert deploy_resp.status_code == 200

    # Create version
    version_resp = await client.post(f"/api/orgs/{org_id}/agents/{agent_id}/versions", headers=headers)
    assert version_resp.status_code == 201

    # Delete (archive)
    del_resp = await client.delete(f"/api/orgs/{org_id}/agents/{agent_id}", headers=headers)
    assert del_resp.status_code == 204


# ── Ticket & Workflow Tests ──

@pytest.mark.asyncio
async def test_tickets_and_workflows(client):
    """Test ticket and workflow creation and retrieval."""
    uid = uuid.uuid4().hex[:8]
    resp = await client.post("/api/auth/register", json={
        "email": f"workflow_{uid}@example.com",
        "password": "password123456",
        "full_name": "Workflow User",
    })
    token = resp.json()["access_token"]
    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    org_id = me.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create ticket
    tkt_resp = await client.post(
        f"/api/orgs/{org_id}/tickets",
        json={"title": "Printer Broken", "priority": "high", "description": "3rd floor printer offline"},
        headers=headers,
    )
    assert tkt_resp.status_code == 201
    assert tkt_resp.json()["ticket_number"] == "TKT-001"

    # List tickets
    list_tkt = await client.get(f"/api/orgs/{org_id}/tickets", headers=headers)
    assert list_tkt.status_code == 200
    assert len(list_tkt.json()) == 1

    # Create workflow
    wf_resp = await client.post(
        f"/api/orgs/{org_id}/workflows",
        json={
            "name": "Auto Triage",
            "description": "Triage tickets",
            "definition": {"nodes": [{"id": "1", "type": "trigger"}], "edges": []},
        },
        headers=headers,
    )
    assert wf_resp.status_code == 201
    wf_id = wf_resp.json()["id"]

    # Run workflow
    run_resp = await client.post(f"/api/orgs/{org_id}/workflows/{wf_id}/run", headers=headers)
    assert run_resp.status_code == 200
    assert run_resp.json()["status"] == "completed"
