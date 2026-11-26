"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { agents as agentsApi, ApiError } from "@/lib/api";

const AVAILABLE_TOOLS = [
  { id: "get_ticket_status", label: "Get Ticket Status", desc: "Look up support ticket by number" },
  { id: "list_tickets", label: "List Tickets", desc: "List support tickets with filters" },
  { id: "create_ticket", label: "Create Ticket", desc: "Create new support tickets" },
  { id: "search_knowledge", label: "Search Knowledge", desc: "Search organization knowledge base" },
];

export default function NewAgentPage() {
  const { currentOrg } = useAuth();
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    name: "", description: "", system_prompt: "You are a helpful AI assistant.",
    model_name: "gemini-3.6-flash", temperature: 0.3, max_tokens: 4096, max_steps: 10,
    tools: ["get_ticket_status", "list_tickets", "create_ticket"] as string[],
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentOrg) return;
    setError(""); setLoading(true);
    try {
      const agent = await agentsApi.create(currentOrg.id, form);
      router.push(`/agents/${agent.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create agent");
    } finally { setLoading(false); }
  };

  const toggleTool = (id: string) => {
    setForm((f) => ({
      ...f,
      tools: f.tools.includes(id) ? f.tools.filter((t) => t !== id) : [...f.tools, id],
    }));
  };

  return (
    <div className="max-w-2xl w-full">
      <h1 className="text-xl sm:text-2xl font-bold text-white mb-6 tracking-tight">Create New Agent</h1>

      <form onSubmit={handleSubmit} className="space-y-5">
        {error && <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400 text-sm">{error}</div>}

        <div className="rounded-xl p-4 sm:p-5 space-y-4" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
          <h2 className="font-semibold text-white">Basic Info</h2>
          <div>
            <label className="block text-sm text-zinc-300 mb-1">Name *</label>
            <input value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} required className="w-full px-3 py-2 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500" placeholder="IT Support Agent" />
          </div>
          <div>
            <label className="block text-sm text-zinc-300 mb-1">Description</label>
            <input value={form.description} onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))} className="w-full px-3 py-2 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500" placeholder="Handles IT support tickets..." />
          </div>
        </div>

        <div className="rounded-xl p-4 sm:p-5 space-y-4" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
          <h2 className="font-semibold text-white">System Instructions</h2>
          <textarea value={form.system_prompt} onChange={(e) => setForm((f) => ({ ...f, system_prompt: e.target.value }))} rows={6} className="w-full px-3 py-2 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500 font-mono" />
        </div>

        <div className="rounded-xl p-4 sm:p-5 space-y-4" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
          <h2 className="font-semibold text-white">Model Configuration</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-zinc-300 mb-1">Model</label>
              <select value={form.model_name} onChange={(e) => setForm((f) => ({ ...f, model_name: e.target.value }))} className="w-full px-3 py-2 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white focus:outline-none focus:ring-1 focus:ring-indigo-500 cursor-pointer">
                <option value="gemini-3.6-flash">Gemini 3.6 Flash (Primary - Recommended)</option>
                <option value="gemini-3.5-flash-lite">Gemini 3.5 Flash-Lite (Fast / Cost Effective)</option>
                <option value="gemini-3.5-flash">Gemini 3.5 Flash (Fallback)</option>
              </select>
            </div>
            <div>
              <label className="block text-sm text-zinc-300 mb-1">Temperature: {form.temperature}</label>
              <input type="range" min="0" max="2" step="0.1" value={form.temperature} onChange={(e) => setForm((f) => ({ ...f, temperature: parseFloat(e.target.value) }))} className="w-full accent-indigo-500 mt-2 cursor-pointer" />
            </div>
            <div>
              <label className="block text-sm text-zinc-300 mb-1">Max Tokens</label>
              <input type="number" value={form.max_tokens} onChange={(e) => setForm((f) => ({ ...f, max_tokens: parseInt(e.target.value) || 4096 }))} className="w-full px-3 py-2 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500" />
            </div>
            <div>
              <label className="block text-sm text-zinc-300 mb-1">Max Steps</label>
              <input type="number" value={form.max_steps} onChange={(e) => setForm((f) => ({ ...f, max_steps: parseInt(e.target.value) || 10 }))} className="w-full px-3 py-2 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500" />
            </div>
          </div>
        </div>

        <div className="rounded-xl p-4 sm:p-5 space-y-3" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
          <h2 className="font-semibold text-white">Tools</h2>
          {AVAILABLE_TOOLS.map((tool) => (
            <label key={tool.id} className="flex items-start sm:items-center gap-3 p-2 rounded-lg hover:bg-zinc-800/50 cursor-pointer">
              <input type="checkbox" checked={form.tools.includes(tool.id)} onChange={() => toggleTool(tool.id)} className="accent-indigo-500 mt-0.5 sm:mt-0" />
              <div>
                <p className="text-sm text-white font-medium">{tool.label}</p>
                <p className="text-xs text-zinc-500">{tool.desc}</p>
              </div>
            </label>
          ))}
        </div>

        <div className="flex flex-col-reverse sm:flex-row gap-2.5 sm:gap-3">
          <button type="button" onClick={() => router.back()} className="px-6 py-2.5 rounded-lg text-sm font-medium text-zinc-400 hover:text-white text-center w-full sm:w-auto" style={{ background: "var(--secondary)" }}>
            Cancel
          </button>
          <button type="submit" disabled={loading} className="px-6 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors disabled:opacity-50 text-center w-full sm:w-auto">
            {loading ? "Creating..." : "Create Agent"}
          </button>
        </div>
      </form>
    </div>
  );
}
