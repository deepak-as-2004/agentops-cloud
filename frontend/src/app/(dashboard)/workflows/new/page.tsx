"use client";
import { useAuth } from "@/lib/auth";
import { workflows as wfApi, ApiError } from "@/lib/api";
import { useState } from "react";
import { useRouter } from "next/navigation";

export default function NewWorkflowPage() {
  const { currentOrg } = useAuth();
  const router = useRouter();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentOrg) return;
    setLoading(true); setError("");
    try {
      const wf = await wfApi.create(currentOrg.id, {
        name, description,
        definition: {
          nodes: [
            { id: "trigger", type: "trigger", label: "Trigger", position: { x: 250, y: 0 } },
            { id: "agent", type: "agent", label: "AI Agent", position: { x: 250, y: 120 } },
            { id: "output", type: "output", label: "Output", position: { x: 250, y: 240 } },
          ],
          edges: [
            { source: "trigger", target: "agent" },
            { source: "agent", target: "output" },
          ],
        },
      });
      router.push(`/workflows/${wf.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create workflow");
    } finally { setLoading(false); }
  };

  return (
    <div className="max-w-lg">
      <h1 className="text-2xl font-bold text-white mb-6">Create Workflow</h1>
      <form onSubmit={handleSubmit} className="space-y-5">
        {error && <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400 text-sm">{error}</div>}
        <div className="rounded-xl p-5 space-y-4" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
          <div><label className="block text-sm text-zinc-300 mb-1">Name *</label><input value={name} onChange={(e) => setName(e.target.value)} required className="w-full px-3 py-2 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500" placeholder="Support Ticket Triage" /></div>
          <div><label className="block text-sm text-zinc-300 mb-1">Description</label><textarea value={description} onChange={(e) => setDescription(e.target.value)} rows={3} className="w-full px-3 py-2 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500" placeholder="Describe the workflow..." /></div>
        </div>
        <div className="flex flex-col-reverse sm:flex-row gap-3">
          <button type="button" onClick={() => router.back()} className="w-full sm:w-auto px-6 py-2.5 rounded-lg text-sm font-medium text-zinc-400" style={{ background: "var(--secondary)" }}>Cancel</button>
          <button type="submit" disabled={loading} className="w-full sm:w-auto px-6 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium disabled:opacity-50">{loading ? "Creating..." : "Create Workflow"}</button>
        </div>
      </form>
    </div>
  );
}
