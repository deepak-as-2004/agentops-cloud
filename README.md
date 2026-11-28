# AgentOps Cloud — Enterprise AI Agent Deployment Platform

[![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-16.4-black?logo=next.js)](https://nextjs.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.2-blue?logo=langchain)](https://github.com/langchain-ai/langgraph)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17_%2B_pgvector-336791?logo=postgresql)](https://github.com/pgvector/pgvector)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker)](https://docker.com)

**AgentOps Cloud** is an enterprise-grade AI agent deployment platform engineered for Forward Deployed Engineers (FDE) and enterprise AI teams. It enables organizations to create, configure, version, deploy, and monitor autonomous AI agents connected to real business databases, APIs, and retrieval-augmented generation (RAG) knowledge stores.

---

## 🌟 Key Features

- **Multi-Tenant Organization Isolation**: Built-in tenant isolation with strict server-side RBAC (`Owner`, `Admin`, `Developer`, `Viewer`). Data from one workspace is cryptographically and logically inaccessible to other organizations.
- **Config-Driven AI Agent Engine**: Create agents on demand with custom system prompts, temperature controls, execution limits, and tool permissions stored in PostgreSQL.
- **Stateful LangGraph Orchestration**: ReAct agent loop powered by Google Gemini (`gemini-3.8-flash`) with step tracing, tool call auditing, recursion limits, and timeouts.
- **Persistent Enterprise Tools**:
  - `get_ticket_status`: Live PostgreSQL query for IT support tickets.
  - `list_tickets`: Filterable ticket lookup.
  - `create_ticket`: Automated ticket issuance with validation.
  - `search_knowledge`: Semantic RAG search against organization documents.
- **Interactive Agent Playground**: Real-time chat interface showing model outputs, expandable tool invocation traces, latency breakdown, and token usage.
- **Visual Workflow Automation**: Define and run multi-step directed acyclic graphs (DAGs) linking triggers, AI classifier agents, conditionals, and audit trails.
- **RAG Knowledge Base**: Upload `.txt`, `.md`, `.csv`, and `.json` documents with automated chunking and tenant-scoped similarity search.
- **Observability & Audit Trail**: Real-time dashboard calculating active deployments, success rates, latency distribution, estimated model costs, and granular audit logs.

---

## 🏗 System Architecture

```text
                    USERS / BROWSERS
                           |
                           v
               NEXT.JS 16 FRONTEND (:3000)
             (App Router, Tailwind, shadcn)
                           |
                           v
               FASTAPI BACKEND (:8000)
    +----------------------+----------------------+
    |                      |                      |
    v                      v                      v
 AUTH / RBAC           AGENT API            WORKFLOW API
    |                      |                      |
    +----------------------+----------------------+
                           |
                           v
                   AGENT EXECUTOR
             (LangGraph ReAct Pattern)
            /              |              \
           v               v               v
    GEMINI API        TOOL LAYER       MEMORY / RAG
  (3.8-flash)     (Persistent DB)    (pgvector chunks)
           \               |               /
            +--------------+--------------+
                           |
                           v
                 POSTGRESQL 17 + pgvector
                    REDIS 7 JOB QUEUE
```

---

## 🚀 Quickstart & Local Setup

### Prerequisites
- Docker & Docker Compose
- Python 3.12+ (managed by `uv`)
- Node.js 24+

### 1. Start Infrastructure (PostgreSQL & Redis)
```powershell
docker compose up -d postgres redis
```
*PostgreSQL runs with pgvector on port `5433` (mapped to avoid conflicts) and Redis on `6379`.*

### 2. Seed Database & Demo Data
```powershell
cd backend
uv run python seed.py
```
This initializes the schema and creates default demo workspaces, agents, tickets, and knowledge bases.

### 3. Run Backend API
```powershell
cd backend
uv run uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
Interactive Swagger API documentation is available at `http://localhost:8000/docs`.

### 4. Run Frontend
```powershell
cd frontend
npm run dev
```
Open your browser at `http://localhost:3000`.

---

## 🔑 Demo Credentials

| Role | Email | Password | Organization |
| :--- | :--- | :--- | :--- |
| **Demo Owner** | `demo@agentops.dev` | `agentops123` | Acme Corp |
| **Test Tenant** | `alice@other.com` | `password123` | Other Inc |

---

## 🧪 Verification & Automated Tests

AgentOps Cloud includes an automated test suite verifying health endpoints, registration, JWT session management, RBAC, tenant isolation, and agent lifecycles:

```powershell
cd backend
uv run python tests/run_tests.py
```

### Test Suite Output
```text
--- Starting AgentOps Cloud Automated Test Suite ---
[1/7] Testing Root and Health endpoints...
   -> PASS: Root and Health verified
[2/7] Testing User Registration & Organization creation...
   -> PASS: User registered successfully
[3/7] Testing Duplicate Email rejection (409 Conflict)...
   -> PASS: Duplicate email rejected cleanly
[4/7] Testing Login & Profile retrieval...
   -> PASS: Login verified, workspace resolved
[5/7] Testing Multi-Tenant Data Isolation...
   -> PASS: Tenant isolation verified (cross-tenant access rejected with 403 Forbidden)
[6/7] Testing Agent Lifecycle, Versioning & Deployment...
   -> PASS: Agent created, updated, versioned, and deployed
[7/7] Testing Enterprise Tickets and Workflow Execution...
   -> PASS: Ticket created in persistent database
   -> PASS: Workflow executed successfully
=======================================================
ALL TESTS PASSED! FULL ENTERPRISE BACKEND IS FUNCTIONAL
=======================================================
```

---

## 📋 Required Demonstration Scenarios

### Scenario A — Enterprise Onboarding
1. Navigate to `/register` and create an account.
2. An isolated workspace is automatically provisioned with the creator as `Owner`.
3. Go to `/agents/new` to create a new agent, specify system instructions and tool assignments.
4. Click **Deploy** to activate the agent for execution.

### Scenario B — IT Support Automation
1. Go to `/agents` and select **IT Support Agent**.
2. Open the **Playground** (`/agents/{id}/playground`).
3. Send: `What is the status of ticket TKT-001?`
4. The agent executes `get_ticket_status`, queries the database, and returns real record details (`VPN not connecting - Assigned to IT Support`).
5. Inspect the expandable **Tool Execution** panel to review the exact tool input and output.
6. Check `/monitoring` to see the recorded execution latency, tokens, and audit record.

### Scenario C — Knowledge Assistant
1. Navigate to `/knowledge`.
2. Review indexed documents or upload a new policy document.
3. Test semantic search with queries such as `VPN policy` or `incident response`.
4. Ask the **Knowledge Base Assistant** in Playground for citations from indexed files.

### Scenario D — Multi-Tenant Security
1. Log in as `demo@agentops.dev` (Acme Corp).
2. Note the agent IDs and tickets created under Acme Corp.
3. Log out and log in as `alice@other.com` (Other Inc).
4. Verify that Other Inc cannot view, edit, or execute Acme Corp's agents, tickets, or knowledge base. All cross-tenant requests return `403 Forbidden`.

### Scenario E — Failure & Timeout Handling
1. Network timeouts and downstream API errors are intercepted gracefully.
2. Executions exceeding safety limits are logged with `status: failed` and detailed diagnostics in `/monitoring`.
3. The platform remains completely responsive without unhandled backend crashes.

---

## ☁️ AWS Production Deployment

Full Terraform configuration is included in `infrastructure/terraform/`:
- **Amazon ECS Fargate**: Auto-scaling container tasks for frontend and backend.
- **Amazon RDS for PostgreSQL 17**: Multi-AZ with `pgvector` enabled.
- **Amazon ElastiCache Redis**: High-throughput distributed cache and job queue.
- **Application Load Balancer (ALB)**: Path-based routing (`/api/*` to backend, `/*` to frontend).
- **AWS WAF**: Edge rate limiting, DDoS mitigation, and OWASP Top 10 protection.

See [`infrastructure/aws-architecture.md`](infrastructure/aws-architecture.md) for full deployment instructions and cost analysis.





## Off Campus Verification

Off Campus Code: 2YHHHY
