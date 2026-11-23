"""Seed the database with demo data."""
import asyncio
import sys
import os
import selectors

# Windows: psycopg async requires SelectorEventLoop
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, os.path.dirname(__file__))

from app.database import AsyncSessionLocal, engine, Base
from app.models import (
    User, Organization, Membership, Agent, AgentVersion, Ticket,
    Workflow, KnowledgeDocument, KnowledgeChunk,
    OrgRole, AgentStatus, WorkflowStatus, DocumentStatus,
)
from app.services.auth_service import hash_password
from app.services.embedding_service import generate_embeddings
import sqlalchemy


async def seed():
    async with engine.begin() as conn:
        await conn.execute(sqlalchemy.text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        # Check if already seeded
        result = await db.execute(sqlalchemy.select(User).limit(1))
        if result.scalar_one_or_none():
            print("Database already seeded. Skipping.")
            return

        # ── Demo User ──
        user = User(
            email="demo@agentops.dev",
            full_name="Demo User",
            hashed_password=hash_password("agentops123"),
        )
        db.add(user)
        await db.flush()
        print(f"Created user: demo@agentops.dev (password: agentops123)")

        # ── Demo Organization ──
        org = Organization(
            name="Acme Corp",
            slug="acme-corp",
            description="Demo enterprise workspace for AgentOps Cloud",
        )
        db.add(org)
        await db.flush()

        membership = Membership(
            user_id=user.id,
            org_id=org.id,
            role=OrgRole.OWNER,
        )
        db.add(membership)

        # ── Second user for multi-tenant testing ──
        user2 = User(
            email="alice@other.com",
            full_name="Alice Other",
            hashed_password=hash_password("password123"),
        )
        db.add(user2)
        await db.flush()

        org2 = Organization(
            name="Other Inc",
            slug="other-inc",
            description="Second organization for tenant isolation testing",
        )
        db.add(org2)
        await db.flush()

        membership2 = Membership(
            user_id=user2.id,
            org_id=org2.id,
            role=OrgRole.OWNER,
        )
        db.add(membership2)

        # ── Agents ──
        agent1 = Agent(
            org_id=org.id,
            name="IT Support Agent",
            description="Handles IT support tickets, looks up issues, and provides troubleshooting guidance.",
            system_prompt="""You are an IT Support Agent for Acme Corp.

Your responsibilities:
- Look up support ticket status using the get_ticket_status tool
- List open tickets using the list_tickets tool
- Create new tickets using the create_ticket tool
- Provide clear, helpful IT support responses
- Never invent ticket information — always use the tools
- If you don't know something, say so honestly""",
            model_name="gemini-3.6-flash",
            temperature=0.3,
            max_tokens=4096,
            max_steps=10,
            tools=["get_ticket_status", "list_tickets", "create_ticket"],
            status=AgentStatus.ACTIVE,
        )
        db.add(agent1)

        agent2 = Agent(
            org_id=org.id,
            name="Knowledge Base Assistant",
            description="Searches organization documents and answers questions using retrieved context.",
            system_prompt="""You are a Knowledge Base Assistant for Acme Corp.

Your responsibilities:
- Search the knowledge base for relevant information using the search_knowledge tool
- Answer questions based on retrieved documents
- Always cite your sources
- If no relevant information is found, say so clearly
- Never make up information not in the knowledge base""",
            model_name="gemini-3.6-flash",
            temperature=0.2,
            max_tokens=4096,
            max_steps=8,
            tools=["search_knowledge"],
            status=AgentStatus.ACTIVE,
        )
        db.add(agent2)

        agent3 = Agent(
            org_id=org.id,
            name="Sales Ops Agent",
            description="Assists with sales operations, CRM queries, and pipeline management.",
            system_prompt="You are a Sales Operations assistant. Help with pipeline analysis and sales metrics.",
            model_name="gemini-3.6-flash",
            temperature=0.3,
            status=AgentStatus.DRAFT,
        )
        db.add(agent3)

        # Agent for second org (isolation test)
        agent_other = Agent(
            org_id=org2.id,
            name="Other Corp Agent",
            description="Agent belonging to Other Inc — should not be visible to Acme Corp.",
            system_prompt="You are an assistant for Other Inc.",
            model_name="gemini-3.6-flash",
            status=AgentStatus.ACTIVE,
        )
        db.add(agent_other)

        # ── Tickets ──
        tickets = [
            Ticket(org_id=org.id, ticket_number="TKT-001", title="VPN not connecting", description="Unable to connect to company VPN from remote office. Error: Connection timeout.", status="open", priority="high", assigned_to="IT Support"),
            Ticket(org_id=org.id, ticket_number="TKT-002", title="Email sync issue", description="Outlook not syncing emails since yesterday morning.", status="in_progress", priority="medium", assigned_to="Email Team"),
            Ticket(org_id=org.id, ticket_number="TKT-003", title="New laptop setup", description="Need new laptop configured for new hire starting Monday.", status="open", priority="medium", assigned_to="IT Support"),
            Ticket(org_id=org.id, ticket_number="TKT-004", title="Database performance degradation", description="Production DB queries running 3x slower than normal.", status="in_progress", priority="critical", assigned_to="Database Team"),
            Ticket(org_id=org.id, ticket_number="TKT-005", title="Password reset request", description="User locked out of account after 5 failed attempts.", status="resolved", priority="low", assigned_to="Help Desk"),
            # Ticket for other org
            Ticket(org_id=org2.id, ticket_number="TKT-001", title="Other Corp internal ticket", status="open", priority="low"),
        ]
        for t in tickets:
            db.add(t)

        # ── Knowledge Documents ──
        doc = KnowledgeDocument(
            org_id=org.id,
            filename="it-policies.md",
            content_type="text/markdown",
            file_size=2048,
            content="""# IT Security Policies

## Password Policy
- Minimum 12 characters
- Must include uppercase, lowercase, numbers, and special characters
- Passwords expire every 90 days
- Cannot reuse last 10 passwords

## VPN Policy
- All remote work requires VPN connection
- VPN credentials are tied to Active Directory
- Contact IT Support if VPN connection fails
- VPN disconnects after 8 hours of inactivity

## Device Policy
- All company devices must have endpoint protection
- Personal devices require MDM enrollment
- Lost devices must be reported within 24 hours
- Full disk encryption is mandatory

## Incident Response
- Security incidents must be reported to security@acme.com
- Critical incidents trigger the on-call rotation
- Incident severity levels: P1 (Critical), P2 (High), P3 (Medium), P4 (Low)
""",
            chunk_count=4,
            status=DocumentStatus.INDEXED,
        )
        db.add(doc)
        await db.flush()

        # Create chunks
        chunks_text = [
            "Password Policy: Minimum 12 characters. Must include uppercase, lowercase, numbers, and special characters. Passwords expire every 90 days. Cannot reuse last 10 passwords.",
            "VPN Policy: All remote work requires VPN connection. VPN credentials are tied to Active Directory. Contact IT Support if VPN connection fails. VPN disconnects after 8 hours of inactivity.",
            "Device Policy: All company devices must have endpoint protection. Personal devices require MDM enrollment. Lost devices must be reported within 24 hours. Full disk encryption is mandatory.",
            "Incident Response: Security incidents must be reported to security@acme.com. Critical incidents trigger the on-call rotation. Incident severity levels: P1 (Critical), P2 (High), P3 (Medium), P4 (Low).",
        ]
        try:
            seed_embeddings = await generate_embeddings(chunks_text)
        except Exception:
            seed_embeddings = [None] * len(chunks_text)

        for idx, text in enumerate(chunks_text):
            chunk = KnowledgeChunk(
                document_id=doc.id,
                org_id=org.id,
                content=text,
                embedding=seed_embeddings[idx] if idx < len(seed_embeddings) else None,
                chunk_index=idx,
                metadata_={"filename": "it-policies.md"},
            )
            db.add(chunk)

        # ── Workflow ──
        workflow = Workflow(
            org_id=org.id,
            name="Support Ticket Triage",
            description="Automatically classify and route incoming support tickets.",
            definition={
                "nodes": [
                    {"id": "trigger", "type": "trigger", "label": "New Ticket", "position": {"x": 250, "y": 0}},
                    {"id": "fetch", "type": "tool", "label": "Fetch Ticket", "position": {"x": 250, "y": 100}, "config": {"tool": "get_ticket_status"}},
                    {"id": "classify", "type": "agent", "label": "AI Classifier", "position": {"x": 250, "y": 200}, "config": {"agent": "IT Support Agent"}},
                    {"id": "decision", "type": "condition", "label": "Priority Check", "position": {"x": 250, "y": 300}},
                    {"id": "normal", "type": "output", "label": "Queue: Normal", "position": {"x": 100, "y": 400}},
                    {"id": "escalate", "type": "approval", "label": "Escalation Approval", "position": {"x": 400, "y": 400}},
                    {"id": "audit", "type": "output", "label": "Audit Log", "position": {"x": 250, "y": 500}},
                ],
                "edges": [
                    {"source": "trigger", "target": "fetch"},
                    {"source": "fetch", "target": "classify"},
                    {"source": "classify", "target": "decision"},
                    {"source": "decision", "target": "normal", "label": "Normal"},
                    {"source": "decision", "target": "escalate", "label": "High/Critical"},
                    {"source": "normal", "target": "audit"},
                    {"source": "escalate", "target": "audit"},
                ],
            },
            status=WorkflowStatus.ACTIVE,
        )
        db.add(workflow)

        await db.commit()
        print("Seed data created successfully!")
        print(f"  Organization: Acme Corp (slug: acme-corp)")
        print(f"  Login: demo@agentops.dev / agentops123")
        print(f"  Agents: IT Support Agent, Knowledge Base Assistant, Sales Ops Agent")
        print(f"  Tickets: TKT-001 through TKT-005")
        print(f"  Knowledge: it-policies.md (4 chunks)")
        print(f"  Workflow: Support Ticket Triage")


if __name__ == "__main__":
    asyncio.run(seed())
