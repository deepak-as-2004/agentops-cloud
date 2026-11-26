"use client";
import { useAuth } from "@/lib/auth";
import { useQuery } from "@tanstack/react-query";
import { agents as agentsApi } from "@/lib/api";
import Link from "next/link";

function AgentStatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    active: "bg-green-500/10 text-green-400 border-green-500/20",
    draft: "bg-zinc-700/30 text-zinc-400 border-zinc-600",
    paused: "bg-yellow-500/10 text-yellow-400 border-yellow-500/20",
  };
  return (
    <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${styles[status] || "bg-zinc-800 text-zinc-400 border-zinc-700"}`}>
      {status}
    </span>
  );
}

export default function AgentsPage() {
  const { currentOrg } = useAuth();
  const { data: agentList, isLoading } = useQuery({
    queryKey: ["agents", currentOrg?.id],
    queryFn: () => agentsApi.list(currentOrg!.id),
    enabled: !!currentOrg,
  });

  return (
    <div>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">Agents</h1>
          <p className="text-zinc-400 text-xs sm:text-sm mt-1">Manage your AI agents</p>
        </div>
        <Link
          href="/agents/new"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors text-center w-full sm:w-auto"
        >
          + Create Agent
        </Link>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="rounded-xl p-5 animate-pulse" style={{ background: "var(--card)" }}>
              <div className="h-5 bg-zinc-800 rounded w-3/4 mb-3" />
              <div className="h-4 bg-zinc-800 rounded w-full mb-2" />
              <div className="h-4 bg-zinc-800 rounded w-1/2" />
            </div>
          ))}
        </div>
      ) : !agentList?.length ? (
        <div className="text-center py-16 rounded-xl" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
          <svg className="w-12 h-12 mx-auto mb-4 text-zinc-600" fill="none" viewBox="0 0 24 24" strokeWidth={1} stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" d="M9.75 3.104v5.714a2.25 2.25 0 01-.659 1.591L5 14.5M9.75 3.104c-.251.023-.501.05-.75.082m.75-.082a24.301 24.301 0 014.5 0m0 0v5.714c0 .597.237 1.17.659 1.591L19 14.5M14.25 3.104c.251.023.501.05.75.082M19 14.5l-2.47 2.47a2.25 2.25 0 01-1.591.659H9.061a2.25 2.25 0 01-1.591-.659L5 14.5m14 0V17a2 2 0 01-2 2H7a2 2 0 01-2-2v-2.5" />
          </svg>
          <h3 className="text-lg font-medium text-white mb-1">No agents yet</h3>
          <p className="text-zinc-500 text-xs sm:text-sm mb-4">Create your first AI agent to get started.</p>
          <Link href="/agents/new" className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium">
            Create Agent
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {agentList.map((agent) => (
            <Link
              key={agent.id}
              href={`/agents/${agent.id}`}
              className="rounded-xl p-5 hover:border-indigo-500/50 transition-colors"
              style={{ background: "var(--card)", border: "1px solid var(--border)" }}
            >
              <div className="flex items-start justify-between mb-3 gap-2">
                <h3 className="font-semibold text-white truncate">{agent.name}</h3>
                <AgentStatusBadge status={agent.status} />
              </div>
              <p className="text-sm text-zinc-400 mb-3 line-clamp-2">{agent.description || "No description"}</p>
              <div className="flex flex-wrap items-center gap-3 text-xs text-zinc-500">
                <span className="flex items-center gap-1">
                  <svg className="w-3 h-3 shrink-0" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" /></svg>
                  {agent.model_name}
                </span>
                <span>T: {agent.temperature}</span>
                {agent.tools?.length ? <span>{agent.tools.length} tools</span> : null}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
