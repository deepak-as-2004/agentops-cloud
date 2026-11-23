"""Pydantic schemas for request/response validation."""
from datetime import datetime
from pydantic import BaseModel, Field, EmailStr, field_validator
import re


# ── Auth ──

class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=255)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", v):
            raise ValueError("Invalid email format")
        return v.lower().strip()


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    user: UserResponse
    access_token: str
    token_type: str = "bearer"


# ── Organizations ──

class OrgCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class OrgResponse(BaseModel):
    id: str
    name: str
    slug: str
    description: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class MemberResponse(BaseModel):
    id: str
    user_id: str
    org_id: str
    role: str
    email: str | None = None
    full_name: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class InviteMemberRequest(BaseModel):
    email: str
    role: str = "viewer"

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        if v not in ("owner", "admin", "developer", "viewer"):
            raise ValueError("Invalid role. Must be: owner, admin, developer, viewer")
        return v


class UpdateRoleRequest(BaseModel):
    role: str

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        if v not in ("owner", "admin", "developer", "viewer"):
            raise ValueError("Invalid role")
        return v


# ── Agents ──

class AgentCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    system_prompt: str = "You are a helpful AI assistant."
    model_name: str = "gemini-3.6-flash"
    temperature: float = Field(0.3, ge=0, le=2.0)
    max_tokens: int = Field(4096, ge=1, le=32768)
    max_steps: int = Field(10, ge=1, le=50)
    tools: list[str] | None = None


class AgentUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    system_prompt: str | None = None
    model_name: str | None = None
    temperature: float | None = Field(None, ge=0, le=2.0)
    max_tokens: int | None = Field(None, ge=1, le=32768)
    max_steps: int | None = Field(None, ge=1, le=50)
    tools: list[str] | None = None
    status: str | None = None


class AgentResponse(BaseModel):
    id: str
    org_id: str
    name: str
    description: str | None
    system_prompt: str
    model_name: str
    temperature: float
    max_tokens: int
    max_steps: int
    tools: list[str] | None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AgentVersionResponse(BaseModel):
    id: str
    agent_id: str
    version_number: int
    config_snapshot: dict
    is_deployed: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Executions ──

class ExecuteAgentRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)


class ExecutionResponse(BaseModel):
    id: str
    org_id: str
    agent_id: str
    status: str
    input_message: str
    output_message: str | None
    error_message: str | None
    error_category: str | None = None
    model_name: str
    execution_time_ms: int | None
    token_usage: dict | None
    estimated_cost: float | None
    created_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class ExecutionStepResponse(BaseModel):
    id: str
    step_index: int
    step_type: str
    tool_name: str | None
    tool_input: dict | None
    tool_output: str | None
    llm_output: str | None
    duration_ms: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ExecutionDetailResponse(ExecutionResponse):
    steps: list[ExecutionStepResponse] = []
    agent_name: str | None = None


# ── Tickets ──

class TicketCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    description: str | None = None
    priority: str = "medium"
    assigned_to: str | None = None


class TicketResponse(BaseModel):
    id: str
    org_id: str
    ticket_number: str
    title: str
    description: str | None
    status: str
    priority: str
    assigned_to: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Workflows ──

class WorkflowCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    definition: dict = Field(default_factory=lambda: {"nodes": [], "edges": []})


class WorkflowUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    definition: dict | None = None
    status: str | None = None


class WorkflowResponse(BaseModel):
    id: str
    org_id: str
    name: str
    description: str | None
    definition: dict
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WorkflowRunResponse(BaseModel):
    id: str
    workflow_id: str
    org_id: str
    status: str
    started_at: datetime | None
    completed_at: datetime | None
    result: dict | None
    error_message: str | None

    model_config = {"from_attributes": True}


# ── Knowledge ──

class KnowledgeDocumentResponse(BaseModel):
    id: str
    org_id: str
    filename: str
    content_type: str | None
    file_size: int | None
    chunk_count: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(5, ge=1, le=20)
    mode: str = "hybrid"  # hybrid, semantic, keyword


class KnowledgeSearchResult(BaseModel):
    chunk_content: str
    document_filename: str
    document_id: str
    chunk_index: int
    score: float | None = None
    org_id: str | None = None
    search_mode: str | None = "semantic"


# ── Monitoring ──

class DashboardMetrics(BaseModel):
    agent_count: int = 0
    active_deployments: int = 0
    total_executions: int = 0
    success_rate: float = 0.0
    avg_latency_ms: float = 0.0
    estimated_total_cost: float | None = None
    recent_executions: list[ExecutionResponse] = []
    executions_by_day: list[dict] = []
