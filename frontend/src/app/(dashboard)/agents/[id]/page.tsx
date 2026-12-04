"use client";
import { useAuth } from "@/lib/auth";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { agents as agentsApi } from "@/lib/api";
import { useParams } from "next/navigation";
import Link from "next/link";
import { useState } from "react";

export default function AgentDetailPage() {
  const { currentOrg } = useAuth();
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [tab, setTab] = useState<"overview" | "versions">("overview");

  const { data: agent, isLoading } = useQuery({
    queryKey: ["agent", currentOrg?.id, id],
    queryFn: () => agentsApi.get(currentOrg!.id, id),
    enabled: !!currentOrg && !!id,
  });

  const { data: versions } = useQuery({
    queryKey: ["agent-versions", currentOrg?.id, id],
    queryFn: () => agentsApi.versions(currentOrg!.id, id),
    enabled: !!currentOrg && !!id && tab === "versions",
  });

  const deployMut = useMutation({
    mutationFn: () => agentsApi.deploy(currentOrg!.id, id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["agent", currentOrg?.id, id] }),
  });

  const pauseMut = useMutation({
    mutationFn: () => agentsApi.pause(currentOrg!.id, id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["agent", currentOrg?.id, id] }),
  });

  const versionMut = useMutation({
    mutationFn: () => agentsApi.createVersion(currentOrg!.id, id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["agent-versions", currentOrg?.id, id] }),
  });

  if (isLoading) return <div className="flex justify-center py-16"><div className="w-8 h-8 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" /></div>;
  if (!agent) return <div className="text-center py-16 text-zinc-400">Agent not found</div>;

  const statusColor: Record<string, string> = { active: "text-green-400", draft: "text-zinc-400", paused: "text-yellow-400" };

  return (
    <div>
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">{agent.name}</h1>
            <span className={`text-sm font-medium ${statusColor[agent.status] || "text-zinc-400"}`}>● {agent.status}</span>
          </div>
          <p className="text-zinc-400 text-xs sm:text-sm">{agent.description || "No description"}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
          <Link href={`/agents/${id}/playground`} className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors text-center flex-1 sm:flex-none">
            ▶ Playground
          </Link>
          {agent.status !== "active" ? (
            <button onClick={() => deployMut.mutate()} className="px-4 py-2 rounded-lg bg-green-600 hover:bg-green-500 text-white text-sm font-medium transition-colors flex-1 sm:flex-none cursor-pointer">Deploy</button>
          ) : (
            <button onClick={() => pauseMut.mutate()} className="px-4 py-2 rounded-lg bg-yellow-600 hover:bg-yellow-500 text-white text-sm font-medium transition-colors flex-1 sm:flex-none cursor-pointer">Pause</button>
          )}
          <Link href={`/agents/${id}/edit`} className="px-4 py-2 rounded-lg text-sm font-medium text-zinc-300 hover:text-white text-center flex-1 sm:flex-none" style={{ background: "var(--secondary)" }}>Edit</Link>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 mb-6 border-b overflow-x-auto" style={{ borderColor: "var(--border)" }}>
        {(["overview", "versions"] as const).map((t) => (
          <button key={t} onClick={() => setTab(t)} className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors cursor-pointer shrink-0 ${tab === t ? "border-indigo-500 text-white" : "border-transparent text-zinc-400 hover:text-white"}`}>
            {t.charAt(0).toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      {tab === "overview" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl p-4 sm:p-5" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
            <h3 className="font-semibold text-white mb-3">Configuration</h3>
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between"><dt className="text-zinc-400">Model</dt><dd className="text-white font-mono text-xs">{agent.model_name}</dd></div>
              <div className="flex justify-between"><dt className="text-zinc-400">Temperature</dt><dd className="text-white">{agent.temperature}</dd></div>
              <div className="flex justify-between"><dt className="text-zinc-400">Max Tokens</dt><dd className="text-white">{agent.max_tokens}</dd></div>
              <div className="flex justify-between"><dt className="text-zinc-400">Max Steps</dt><dd className="text-white">{agent.max_steps}</dd></div>
            </dl>
          </div>
          <div className="rounded-xl p-4 sm:p-5" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
            <h3 className="font-semibold text-white mb-3">Tools</h3>
            {agent.tools?.length ? (
              <div className="space-y-2">
                {agent.tools.map((t) => (
                  <div key={t} className="flex items-center gap-2 text-sm">
                    <span className="w-2 h-2 rounded-full bg-indigo-500" />
                    <span className="text-zinc-300">{t}</span>
                  </div>
                ))}
              </div>
            ) : <p className="text-zinc-500 text-sm">No tools assigned</p>}
          </div>
          <div className="md:col-span-2 rounded-xl p-4 sm:p-5" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
            <h3 className="font-semibold text-white mb-3">System Instructions</h3>
            <pre className="text-xs sm:text-sm text-zinc-300 whitespace-pre-wrap font-mono bg-zinc-900 p-3 sm:p-4 rounded-lg overflow-x-auto">{agent.system_prompt}</pre>
          </div>
        </div>
      )}

      {tab === "versions" && (
        <div>
          <div className="flex justify-end mb-4">
            <button onClick={() => versionMut.mutate()} className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium cursor-pointer w-full sm:w-auto">Create Version</button>
          </div>
          {!versions?.length ? (
            <div className="text-center py-8 text-zinc-500 text-xs sm:text-sm">No versions yet. Create one to snapshot the current configuration.</div>
          ) : (
            <div className="space-y-3">
              {versions.map((v) => (
                <div key={v.id} className="rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
                  <div>
                    <span className="text-white font-medium">v{v.version_number}</span>
                    <span className="ml-3 text-xs sm:text-sm text-zinc-400">{new Date(v.created_at).toLocaleString()}</span>
                  </div>
                  {v.is_deployed && <span className="px-2 py-0.5 rounded-full text-xs bg-green-500/10 text-green-400 border border-green-500/20 self-start sm:self-auto">deployed</span>}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
