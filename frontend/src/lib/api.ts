// API client for AgentOps Cloud backend (defaults to Next.js rewrites proxy if empty)
const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");

interface FetchOptions extends RequestInit {
  json?: unknown;
}

class ApiError extends Error {
  status: number;
  data: unknown;
  constructor(message: string, status: number, data?: unknown) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

async function apiFetch<T = unknown>(path: string, options: FetchOptions = {}): Promise<T> {
  const { json, ...fetchOptions } = options;
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };

  if (json) {
    headers["Content-Type"] = "application/json";
    fetchOptions.body = JSON.stringify(json);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...fetchOptions,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let data: unknown;
    try { data = await res.json(); } catch { data = null; }
    const msg = (data as { detail?: string })?.detail || res.statusText;
    throw new ApiError(typeof msg === "string" ? msg : JSON.stringify(msg), res.status, data);
  }

  if (res.status === 204) return undefined as T;
  return res.json();
}

// ── Auth ──
export const auth = {
  register: (data: { email: string; password: string; full_name: string }) =>
    apiFetch("/api/auth/register", { method: "POST", json: data }),
  login: (data: { email: string; password: string }) =>
    apiFetch("/api/auth/login", { method: "POST", json: data }),
  logout: () => apiFetch("/api/auth/logout", { method: "POST" }),
  me: () => apiFetch<{ user: User; organizations: Org[] }>("/api/auth/me"),
};

// ── Orgs ──
export const orgs = {
  list: () => apiFetch<Org[]>("/api/orgs"),
  get: (id: string) => apiFetch<Org>(`/api/orgs/${id}`),
  create: (data: { name: string; description?: string }) =>
    apiFetch<Org>("/api/orgs", { method: "POST", json: data }),
  members: (orgId: string) => apiFetch<Member[]>(`/api/orgs/${orgId}/members`),
  invite: (orgId: string, data: { email: string; role: string }) =>
    apiFetch(`/api/orgs/${orgId}/members`, { method: "POST", json: data }),
  removeMember: (orgId: string, userId: string) =>
    apiFetch(`/api/orgs/${orgId}/members/${userId}`, { method: "DELETE" }),
};

// ── Agents ──
export const agents = {
  list: (orgId: string) => apiFetch<Agent[]>(`/api/orgs/${orgId}/agents`),
  get: (orgId: string, id: string) => apiFetch<Agent>(`/api/orgs/${orgId}/agents/${id}`),
  create: (orgId: string, data: Partial<Agent>) =>
    apiFetch<Agent>(`/api/orgs/${orgId}/agents`, { method: "POST", json: data }),
  update: (orgId: string, id: string, data: Partial<Agent>) =>
    apiFetch<Agent>(`/api/orgs/${orgId}/agents/${id}`, { method: "PUT", json: data }),
  delete: (orgId: string, id: string) =>
    apiFetch(`/api/orgs/${orgId}/agents/${id}`, { method: "DELETE" }),
  deploy: (orgId: string, id: string) =>
    apiFetch(`/api/orgs/${orgId}/agents/${id}/deploy`, { method: "POST" }),
  pause: (orgId: string, id: string) =>
    apiFetch(`/api/orgs/${orgId}/agents/${id}/pause`, { method: "POST" }),
  execute: (orgId: string, id: string, message: string) =>
    apiFetch<Execution>(`/api/orgs/${orgId}/agents/${id}/execute`, { method: "POST", json: { message } }),
  versions: (orgId: string, id: string) =>
    apiFetch<AgentVersion[]>(`/api/orgs/${orgId}/agents/${id}/versions`),
  createVersion: (orgId: string, id: string) =>
    apiFetch(`/api/orgs/${orgId}/agents/${id}/versions`, { method: "POST" }),
};

// ── Executions ──
export const executions = {
  list: (orgId: string, params?: { agent_id?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params?.agent_id) qs.set("agent_id", params.agent_id);
    if (params?.limit) qs.set("limit", String(params.limit));
    return apiFetch<Execution[]>(`/api/orgs/${orgId}/executions?${qs}`);
  },
  get: (orgId: string, id: string) =>
    apiFetch<ExecutionDetail>(`/api/orgs/${orgId}/executions/${id}`),
};

// ── Workflows ──
export const workflows = {
  list: (orgId: string) => apiFetch<Workflow[]>(`/api/orgs/${orgId}/workflows`),
  get: (orgId: string, id: string) => apiFetch<Workflow>(`/api/orgs/${orgId}/workflows/${id}`),
  create: (orgId: string, data: { name: string; description?: string; definition?: object }) =>
    apiFetch<Workflow>(`/api/orgs/${orgId}/workflows`, { method: "POST", json: data }),
  update: (orgId: string, id: string, data: Partial<Workflow>) =>
    apiFetch<Workflow>(`/api/orgs/${orgId}/workflows/${id}`, { method: "PUT", json: data }),
  delete: (orgId: string, id: string) =>
    apiFetch(`/api/orgs/${orgId}/workflows/${id}`, { method: "DELETE" }),
  run: (orgId: string, id: string) =>
    apiFetch(`/api/orgs/${orgId}/workflows/${id}/run`, { method: "POST" }),
};

// ── Knowledge ──
export const knowledge = {
  list: (orgId: string) => apiFetch<KnowledgeDoc[]>(`/api/orgs/${orgId}/knowledge/documents`),
  upload: async (orgId: string, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiFetch<KnowledgeDoc>(`/api/orgs/${orgId}/knowledge/documents`, {
      method: "POST",
      body: formData,
    });
  },
  delete: (orgId: string, id: string) =>
    apiFetch(`/api/orgs/${orgId}/knowledge/documents/${id}`, { method: "DELETE" }),
  search: (orgId: string, query: string, topK = 5) =>
    apiFetch<SearchResult[]>(`/api/orgs/${orgId}/knowledge/search`, {
      method: "POST",
      json: { query, top_k: topK },
    }),
};

// ── Monitoring ──
export const monitoring = {
  dashboard: (orgId: string) => apiFetch<DashboardMetrics>(`/api/orgs/${orgId}/monitoring/dashboard`),
};

// ── Tickets ──
export const tickets = {
  list: (orgId: string) => apiFetch<Ticket[]>(`/api/orgs/${orgId}/tickets`),
  create: (orgId: string, data: { title: string; description?: string; priority?: string }) =>
    apiFetch<Ticket>(`/api/orgs/${orgId}/tickets`, { method: "POST", json: data }),
};

// ── Types ──
export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface Org {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  created_at: string;
  role?: string;
}

export interface Member {
  id: string;
  user_id: string;
  org_id: string;
  role: string;
  email: string;
  full_name: string;
  created_at: string;
}

export interface Agent {
  id: string;
  org_id: string;
  name: string;
  description: string | null;
  system_prompt: string;
  model_name: string;
  temperature: number;
  max_tokens: number;
  max_steps: number;
  tools: string[] | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface AgentVersion {
  id: string;
  agent_id: string;
  version_number: number;
  config_snapshot: Record<string, unknown>;
  is_deployed: boolean;
  created_at: string;
}

export interface Execution {
  id: string;
  org_id: string;
  agent_id: string;
  status: string;
  input_message: string;
  output_message: string | null;
  error_message: string | null;
  error_category?: string | null;
  model_name: string;
  execution_time_ms: number | null;
  token_usage: { input_tokens: number; output_tokens: number; total_tokens?: number } | null;
  estimated_cost: number | null;
  created_at: string;
  completed_at: string | null;
}

export interface ExecutionStep {
  id: string;
  step_index: number;
  step_type: string;
  tool_name: string | null;
  tool_input: Record<string, unknown> | null;
  tool_output: string | null;
  llm_output: string | null;
  duration_ms: number | null;
  created_at: string;
}

export interface ExecutionDetail extends Execution {
  steps: ExecutionStep[];
  agent_name: string | null;
}

export interface Workflow {
  id: string;
  org_id: string;
  name: string;
  description: string | null;
  definition: { nodes: WorkflowNode[]; edges: WorkflowEdge[] };
  status: string;
  created_at: string;
  updated_at: string;
}

export interface WorkflowNode {
  id: string;
  type: string;
  label: string;
  position: { x: number; y: number };
  config?: Record<string, unknown>;
}

export interface WorkflowEdge {
  source: string;
  target: string;
  label?: string;
}

export interface KnowledgeDoc {
  id: string;
  org_id: string;
  filename: string;
  content_type: string | null;
  file_size: number | null;
  chunk_count: number;
  status: string;
  created_at: string;
}

export interface SearchResult {
  chunk_content: string;
  document_filename: string;
  document_id: string;
  chunk_index: number;
  score: number | null;
  org_id?: string;
}

export interface DashboardMetrics {
  agent_count: number;
  active_deployments: number;
  total_executions: number;
  success_rate: number;
  avg_latency_ms: number;
  estimated_total_cost: number | null;
  recent_executions: Execution[];
  executions_by_day: { date: string; count: number }[];
}

export interface Ticket {
  id: string;
  org_id: string;
  ticket_number: string;
  title: string;
  description: string | null;
  status: string;
  priority: string;
  assigned_to: string | null;
  created_at: string;
}

export { ApiError };
