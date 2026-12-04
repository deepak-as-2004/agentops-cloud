"use client";
import { useAuth } from "@/lib/auth";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { workflows as wfApi } from "@/lib/api";
import { useParams } from "next/navigation";

const NODE_COLORS: Record<string, string> = {
  trigger: "bg-blue-500/20 border-blue-500/40 text-blue-300",
  agent: "bg-indigo-500/20 border-indigo-500/40 text-indigo-300",
  tool: "bg-green-500/20 border-green-500/40 text-green-300",
  condition: "bg-yellow-500/20 border-yellow-500/40 text-yellow-300",
  approval: "bg-orange-500/20 border-orange-500/40 text-orange-300",
  output: "bg-zinc-500/20 border-zinc-500/40 text-zinc-300",
};

export default function WorkflowDetailPage() {
  const { currentOrg } = useAuth();
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();

  const { data: workflow, isLoading } = useQuery({
    queryKey: ["workflow", currentOrg?.id, id],
    queryFn: () => wfApi.get(currentOrg!.id, id),
    enabled: !!currentOrg && !!id,
  });

  const runMut = useMutation({
    mutationFn: () => wfApi.run(currentOrg!.id, id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["workflow"] }); },
  });

  if (isLoading) return <div className="flex justify-center py-16"><div className="w-8 h-8 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" /></div>;
  if (!workflow) return <div className="text-center py-16 text-zinc-400">Workflow not found</div>;

  const nodes = workflow.definition?.nodes || [];

  return (
    <div>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">{workflow.name}</h1>
          <p className="text-zinc-400 text-xs sm:text-sm mt-1">{workflow.description || "No description"}</p>
        </div>
        <button
          onClick={() => runMut.mutate()}
          disabled={runMut.isPending}
          className="px-4 py-2 rounded-lg bg-green-600 hover:bg-green-500 text-white text-sm font-medium disabled:opacity-50 transition-colors cursor-pointer w-full sm:w-auto"
        >
          {runMut.isPending ? "Running..." : "▶ Run Workflow"}
        </button>
      </div>

      {runMut.isSuccess && (
        <div className="mb-4 p-3 rounded-lg bg-green-500/10 border border-green-500/20 text-green-400 text-sm">
          Workflow executed successfully!
        </div>
      )}

      {/* Visual workflow container with contained horizontal scrolling */}
      <div className="rounded-xl p-4 sm:p-8 overflow-x-auto" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
        <h2 className="font-semibold text-white mb-6">Workflow Graph</h2>
        <div className="flex flex-col items-center gap-2 min-w-[240px]">
          {nodes.map((node, i) => (
            <div key={node.id}>
              <div className={`px-6 py-3 rounded-xl border text-center min-w-[200px] ${NODE_COLORS[node.type] || NODE_COLORS.output}`}>
                <div className="text-xs opacity-60 mb-1">{node.type}</div>
                <div className="font-medium">{node.label}</div>
              </div>
              {i < nodes.length - 1 && (
                <div className="flex justify-center py-1">
                  <svg className="w-4 h-6 text-zinc-600" viewBox="0 0 16 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M8 0v20M4 16l4 4 4-4" />
                  </svg>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
